"""Движок входа: ворота (fail-fast) → BUY с причиной и уверенностью.

Чистая логика, без БД/сети — полностью тестируется.
Порядок ворот (из research): safety PASS → risk → ликвидность → возраст → холдеры.
Любое непрохождение → passed=False с причиной отказа.

ВАЖНО: сигнал — это «прошёл фильтры скрининга», а не «вырастет». Не инвест-рекомендация.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..config import Settings
from . import calibration, indicators
from .calibration import Weights
from .hard_rules import HardRuleConfig, HardRuleInput, check_hard_rules
from .momentum_features import volume_spike_bonus, volume_spike_ratio


@dataclass
class SignalInput:
    chain: str
    address: str
    liquidity_usd: float | None = None
    age_minutes: float | None = None
    holder_count: int | None = None
    verdict: str | None = None
    risk_score: int | None = None
    # Smart-money: число заметных ранних кошельков, купивших токен (0 = нет/не считано).
    smart_wallets: int | None = None
    # T10/item 4: токен замечен в trending-ленте GeckoTerminal (реальная активность).
    is_trending: bool | None = None
    # Моментум (DexScreener) — вход только в растущие.
    price_change_m5: float | None = None
    price_change_h1: float | None = None
    vol_h1: float | None = None
    vol_h6: float | None = None
    buys_m5: int | None = None
    sells_m5: int | None = None
    # Ряды свечей для индикаторов (T1). Приходят из OHLCV-источника; None = нет данных.
    closes: list[float] | None = None
    highs: list[float] | None = None
    lows: list[float] | None = None
    # Предыдущий срез объёма h1 — для проверки «объём растёт».
    vol_h1_prev: float | None = None


@dataclass
class SignalDecision:
    passed: bool
    confidence: float = 0.0
    reasons: list[str] = field(default_factory=list)
    rejected: str | None = None


def hard_config_from_settings(s: Settings) -> HardRuleConfig:
    return HardRuleConfig(
        min_volume_usd=s.hr_min_volume_usd,
        require_verified=s.hr_require_verified,
        sell_buy_max=s.hr_sell_buy_max,
        dev_max_pct=s.hr_dev_max_pct,
        max_consec_losses=s.hr_max_consec_losses,
    )


def evaluate_entry(
    inp: SignalInput, s: Settings, *,
    weights: Weights | None = None,
    hr: HardRuleInput | None = None,
) -> SignalDecision:
    reasons: list[str] = []

    # NOTE (Coinglass макро-режим): опциональный мягкий вход доступен в
    # app.coinglass.regime.market_regime_ok(settings) → True/False/None. Сейчас НЕ
    # подключён к входу намеренно (выкл по умолчанию, не жёсткий гейт). Если захотим
    # учитывать режим рынка, его следует добавить как ВКЛАД в уверенность, а не как
    # блокирующее ворото здесь.

    # 0. Hard-rules R1–R5 (T4): fail-fast, rule_id в причине отказа (для алертов).
    if s.hard_rules_enabled and hr is not None:
        hres = check_hard_rules(hr, hard_config_from_settings(s))
        if hres.blocked:
            return SignalDecision(False, rejected=f"[{hres.rule_id}] {hres.reason}")

    # 1. Safety-вердикт
    if s.signal_require_pass:
        if inp.verdict is None:
            return SignalDecision(False, rejected="нет safety-отчёта")
        if inp.verdict != "PASS":
            return SignalDecision(False, rejected=f"safety-вердикт {inp.verdict}")
        risk_note = f" (risk {inp.risk_score})" if inp.risk_score is not None else ""
        reasons.append("safety PASS" + risk_note)

    # 2. Порог риска
    if inp.risk_score is not None and inp.risk_score > s.signal_max_risk:
        return SignalDecision(False, rejected=f"risk_score {inp.risk_score} > {s.signal_max_risk}")

    # 3. Ликвидность (обязательна и известна)
    if inp.liquidity_usd is None:
        return SignalDecision(False, rejected="нет данных о ликвидности")
    liq, lmin = inp.liquidity_usd, s.signal_min_liquidity_usd
    if liq < lmin:
        return SignalDecision(False, rejected=f"ликвидность ${liq:,.0f} < ${lmin:,.0f}")
    reasons.append(f"ликвидность ${liq:,.0f} ≥ ${lmin:,.0f}")

    # 4. Возраст (если известен)
    if inp.age_minutes is not None:
        if inp.age_minutes < s.signal_min_age_minutes:
            return SignalDecision(False, rejected=f"слишком молодой: {inp.age_minutes:.0f} мин")
        if inp.age_minutes > s.signal_max_age_minutes:
            return SignalDecision(False, rejected=f"слишком старый: {inp.age_minutes:.0f} мин")
        reasons.append(f"возраст {inp.age_minutes:.0f} мин в окне "
                       f"{s.signal_min_age_minutes}–{s.signal_max_age_minutes}")

    # 5. Холдеры (если задан порог)
    if s.signal_min_holders > 0:
        if inp.holder_count is None:
            return SignalDecision(False, rejected="нет данных о холдерах")
        if inp.holder_count < s.signal_min_holders:
            return SignalDecision(
                False, rejected=f"холдеров {inp.holder_count} < {s.signal_min_holders}"
            )
        reasons.append(f"холдеров {inp.holder_count}")
    elif inp.holder_count is not None:
        reasons.append(f"холдеров {inp.holder_count}")

    # 6. Моментум — входим ТОЛЬКО в растущие (DexScreener priceChange + давление покупок)
    if s.momentum_enabled:
        has_mom = inp.price_change_m5 is not None and inp.price_change_h1 is not None
        if not has_mom:
            if s.momentum_require_data:
                return SignalDecision(False, rejected="нет данных моментума")
        else:
            if inp.price_change_m5 <= s.momentum_min_change_m5:
                return SignalDecision(
                    False,
                    rejected=f"m5 {inp.price_change_m5:+.1f}% ≤ {s.momentum_min_change_m5:+.1f}%",
                )
            if inp.price_change_h1 <= s.momentum_min_change_h1:
                return SignalDecision(
                    False,
                    rejected=f"h1 {inp.price_change_h1:+.1f}% ≤ {s.momentum_min_change_h1:+.1f}%",
                )
            if (
                inp.buys_m5 is not None and inp.sells_m5 is not None
                and (inp.buys_m5 + inp.sells_m5) >= 5
            ):
                ratio = inp.buys_m5 / max(1, inp.sells_m5)
                if ratio < s.momentum_min_buy_sell:
                    return SignalDecision(
                        False, rejected=f"buys/sells {ratio:.2f} < {s.momentum_min_buy_sell:.2f}"
                    )
            reasons.append(
                f"моментум m5 {inp.price_change_m5:+.1f}%, h1 {inp.price_change_h1:+.1f}%"
            )

    # 6a. Ignition — входим ТОЛЬКО в токены, которые ускоряются ПРЯМО СЕЙЧАС.
    # Анти dead-flat: свежий рост m5 + реальные покупатели за 5 мин + перевес
    # покупок + ускорение объёма (vol_h1 vs 6ч-база) + НЕ перегрет h1.
    if s.ignition_enabled:
        m5 = inp.price_change_m5
        buys, sells = inp.buys_m5, inp.sells_m5
        have = m5 is not None and buys is not None and sells is not None
        if not have:
            if s.ignition_require_data:
                return SignalDecision(False, rejected="ignition: нет данных")
        else:
            tx = buys + sells
            if m5 < s.ignition_min_m5:
                return SignalDecision(
                    False, rejected=f"ignition: m5 {m5:+.1f}% < {s.ignition_min_m5:+.1f}%")
            if buys < s.ignition_min_buys_m5:
                return SignalDecision(
                    False, rejected=f"ignition: покупок m5 {buys} < {s.ignition_min_buys_m5}")
            frac = buys / max(1, tx)
            if frac < s.ignition_min_buy_fraction:
                return SignalDecision(
                    False,
                    rejected=f"ignition: доля покупок {frac:.0%} < {s.ignition_min_buy_fraction:.0%}")
            if inp.price_change_h1 is not None and inp.price_change_h1 > s.ignition_max_h1:
                return SignalDecision(
                    False,
                    rejected=f"ignition: перегрет h1 {inp.price_change_h1:+.0f}% > {s.ignition_max_h1:+.0f}%")
            if inp.vol_h1 is not None and inp.vol_h6 is not None and inp.vol_h6 > 0:
                base = inp.vol_h6 / 6.0
                if base > 0 and inp.vol_h1 < s.ignition_vol_mult * base:
                    return SignalDecision(
                        False,
                        rejected=f"ignition: объём не ускоряется (h1 ${inp.vol_h1:,.0f} < "
                                 f"{s.ignition_vol_mult:.1f}×база)")
            reasons.append(f"ignition m5 {m5:+.1f}%, покупки {buys}/{tx}, объём↑")

    # 6b. Всплеск объёма — необязательные ворота (по умолчанию ВЫКЛ).
    # Требуем аномального скачка объёма только когда базу есть из чего построить;
    # при отсутствии данных вход не отсекаем (ранний токен может не иметь истории).
    if s.vol_spike_enabled and s.signal_vol_spike_min > 0:
        vs = volume_spike_ratio(inp.vol_h1, inp.vol_h6, inp.vol_h1_prev)
        if vs is not None:
            if vs < s.signal_vol_spike_min:
                return SignalDecision(
                    False, rejected=f"всплеск объёма {vs:.1f}× < {s.signal_vol_spike_min:.1f}×"
                )
            reasons.append(f"всплеск объёма {vs:.1f}×")

    # 6c. Smart-money — необязательные ворота (по умолчанию ВЫКЛ). Требуем участия
    # заметных ранних кошельков (повторяющихся ранних покупателей PASS-токенов).
    # Не блокирует при 0, если гейт выключен — тогда это только бонус к уверенности.
    if s.signal_require_smart_money and s.signal_min_smart_wallets > 0:
        sw = inp.smart_wallets or 0
        if sw < s.signal_min_smart_wallets:
            return SignalDecision(
                False, rejected=f"smart-money {sw} < {s.signal_min_smart_wallets}"
            )
        reasons.append(f"smart-money {sw} кошельк.")
    elif s.signal_soft_smart_enabled:
        # Мягкое условие (не жёсткий гейт): берём вход, только если есть smart-money
        # ИЛИ свежий сильный моментум m5. Иначе это "доехавший"/слабый памп — пропускаем.
        sw = inp.smart_wallets or 0
        has_smart = sw >= s.signal_soft_min_smart_wallets
        m5 = inp.price_change_m5
        strong_mom = m5 is not None and m5 >= s.signal_soft_strong_m5
        if not (has_smart or strong_mom):
            return SignalDecision(
                False,
                rejected=(
                    f"нет smart-money ({sw}) и слабый m5 "
                    f"({(m5 if m5 is not None else 0.0):+.1f}% < {s.signal_soft_strong_m5:+.1f}%)"
                ),
            )
        if has_smart:
            reasons.append(f"smart-money {sw} кошельк.")
        else:
            reasons.append(f"сильный моментум m5 {m5:+.1f}%")

    # 6d. Трендовость (item 4) — мягкий гейт, по умолчанию ВЫКЛ. Не входим в
    # НЕ-трендовый токен, если у него нет smart-money и нет сильного m5. Прямо бьёт
    # по застою −1%: мёртвый плоский мусор не попадает в trending GeckoTerminal.
    if s.signal_soft_trending_enabled:
        trending = bool(inp.is_trending)
        sw = inp.smart_wallets or 0
        has_smart = sw >= s.signal_soft_min_smart_wallets
        m5 = inp.price_change_m5
        strong_mom = m5 is not None and m5 >= s.signal_soft_strong_m5
        if not (trending or has_smart or strong_mom):
            return SignalDecision(
                False,
                rejected=(
                    "не в trending и нет подтверждения "
                    f"(smart {sw}, m5 {(m5 if m5 is not None else 0.0):+.1f}%)"
                ),
            )
        if trending:
            reasons.append("в trending GeckoTerminal")

    # 7. Технические индикаторы (T1) — ROC/объём/давление/Aroon/ATR, гейт AND.
    if s.indicators_enabled:
        rejected = _indicator_checks(inp, s, reasons)
        if rejected is not None:
            return rejected

    return SignalDecision(True, confidence=_confidence(inp, s, weights), reasons=reasons)


def _indicator_checks(
    inp: SignalInput, s: Settings, reasons: list[str]
) -> SignalDecision | None:
    """Гейт индикаторов (T1). Каждая проверка применяется при наличии данных;
    при отсутствии — отказ, если indicators_require_data, иначе пропуск.
    Возвращает отклоняющее решение или None (прошёл).
    """
    require = s.indicators_require_data

    def _no_data(what: str) -> SignalDecision | None:
        if require:
            return SignalDecision(False, rejected=f"нет данных индикатора: {what}")
        return None

    # ROC по закрытиям.
    if inp.closes is not None and len(inp.closes) >= s.indicator_roc_period + 1:
        val = indicators.roc(inp.closes, s.indicator_roc_period)
        if val < s.indicator_roc_min:
            return SignalDecision(
                False, rejected=f"ROC {val:+.2f}% < {s.indicator_roc_min:+.2f}%")
        reasons.append(f"ROC {val:+.2f}%")
    else:
        r = _no_data("ряд цен (ROC)")
        if r is not None:
            return r

    # Объём h1 растёт.
    if s.indicator_require_vol_rising:
        if inp.vol_h1 is not None and inp.vol_h1_prev is not None:
            if inp.vol_h1 <= inp.vol_h1_prev:
                return SignalDecision(
                    False,
                    rejected=f"объём h1 не растёт (${inp.vol_h1:,.0f} ≤ "
                             f"${inp.vol_h1_prev:,.0f})")
            reasons.append("объём h1 растёт")
        else:
            r = _no_data("срезы объёма h1")
            if r is not None:
                return r

    # Давление покупок (при достаточном числе сделок).
    if inp.buys_m5 is not None and inp.sells_m5 is not None:
        if (inp.buys_m5 + inp.sells_m5) >= 5:
            ratio = inp.buys_m5 / max(1, inp.sells_m5)
            if ratio < s.indicator_buy_sell_min:
                return SignalDecision(
                    False, rejected=f"buys/sells {ratio:.2f} < {s.indicator_buy_sell_min:.2f}")
            reasons.append(f"buys/sells {ratio:.2f}")
    else:
        r = _no_data("txns m5 buys/sells")
        if r is not None:
            return r

    # Aroon-осциллятор (сила/направление тренда).
    if (inp.highs is not None and inp.lows is not None
            and len(inp.highs) >= s.indicator_aroon_period + 1):
        osc = indicators.aroon_osc(inp.highs, inp.lows, s.indicator_aroon_period)
        if osc < s.indicator_aroon_osc_min:
            return SignalDecision(
                False, rejected=f"aroon_osc {osc:+.0f} < {s.indicator_aroon_osc_min:+.0f}")
        reasons.append(f"aroon_osc {osc:+.0f}")
    else:
        r = _no_data("ряды high/low (Aroon)")
        if r is not None:
            return r

    # ATR-коридор: движение должно перекрывать издержки.
    if (inp.highs is not None and inp.lows is not None and inp.closes is not None
            and len(inp.closes) >= s.indicator_atr_period + 1 and inp.closes[-1] > 0):
        a = indicators.atr(inp.highs, inp.lows, inp.closes, s.indicator_atr_period)
        atr_pct = a / inp.closes[-1] * 100.0
        if atr_pct < s.indicator_cost_floor_pct:
            return SignalDecision(
                False,
                rejected=f"ATR {atr_pct:.2f}% < издержки {s.indicator_cost_floor_pct:.2f}%")
        reasons.append(f"ATR {atr_pct:.2f}%")
    else:
        r = _no_data("ряды свечей (ATR)")
        if r is not None:
            return r

    return None


def _confidence(
    inp: SignalInput, s: Settings, weights: Weights | None = None
) -> float:
    # T3: обученные веса (при включённой калибровке и наличии весов) вместо эвристики.
    if s.calibration_enabled and weights is not None:
        feats = calibration.extract_features(
            roc_m5=inp.price_change_m5, roc_h1=inp.price_change_h1,
            buys_m5=inp.buys_m5, sells_m5=inp.sells_m5,
            liquidity_usd=inp.liquidity_usd, risk_score=inp.risk_score,
            vol_h1=inp.vol_h1,
        )
        return round(calibration.predict_proba(feats, weights), 3)
    return _heuristic_confidence(inp, s)


def _heuristic_confidence(inp: SignalInput, s: Settings) -> float:
    """Уверенность входа [0..1]: статическая база + рыночная динамика.

    ВАЖНО: динамическая часть (моментум/давление покупок/оборот) повышает
    ОЖИДАЕМУЮ ЦЕННОСТЬ и качество РАНЖИРОВАНИЯ уже прошедших ворота входов —
    это НЕ гарантия прибыли (большинство новых токенов идут в ноль).
    """
    c = 0.5
    # Низкий риск → выше уверенность.
    if inp.risk_score is not None and s.signal_max_risk > 0:
        c += 0.25 * max(0.0, (s.signal_max_risk - inp.risk_score) / s.signal_max_risk)
    # Запас по ликвидности.
    if inp.liquidity_usd is not None and s.signal_min_liquidity_usd > 0:
        c += 0.15 * min(1.0, inp.liquidity_usd / (s.signal_min_liquidity_usd * 4))
    # Достаточно холдеров.
    if inp.holder_count is not None and inp.holder_count >= 100:
        c += 0.10
    # Smart-money: участие заметных ранних кошельков повышает уверенность (бонус,
    # не гарантия — это поведенческий прокси, не расчёт прибыли).
    if inp.smart_wallets and s.signal_conf_smart_scale > 0:
        c += s.signal_conf_w_smart * min(
            1.0, inp.smart_wallets / s.signal_conf_smart_scale
        )
    # Трендовость (item 4): токен в trending-ленте GeckoTerminal → бонус к уверенности.
    # Честный поведенческий прокси реальной активности, не гарантия прибыли.
    if inp.is_trending and s.signal_conf_w_trending > 0:
        c += s.signal_conf_w_trending
    # Рыночная динамика: рост m5/h1, давление покупок, оборот к ликвидности.
    c += _momentum_confidence(inp, s)
    return round(min(1.0, max(0.0, c)), 3)


def _momentum_confidence(inp: SignalInput, s: Settings) -> float:
    """Неотрицательный вклад рыночной динамики в уверенность.

    Считается по НАЛИЧИЮ данных моментума, независимо от гейта momentum_enabled:
    гейты решают, входить ли вообще, а этот вклад ранжирует прошедшие входы по
    силе краткосрочного роста и перевеса покупок. Все веса — из Settings.
    """
    bonus = 0.0
    # Краткосрочный рост m5/h1: больше рост → больше вклад (падение = 0).
    if inp.price_change_m5 is not None and s.signal_conf_mom_m5_scale > 0:
        bonus += s.signal_conf_w_mom_m5 * min(
            1.0, max(0.0, inp.price_change_m5 / s.signal_conf_mom_m5_scale)
        )
    if inp.price_change_h1 is not None and s.signal_conf_mom_h1_scale > 0:
        bonus += s.signal_conf_w_mom_h1 * min(
            1.0, max(0.0, inp.price_change_h1 / s.signal_conf_mom_h1_scale)
        )
    # Давление покупок: buys/sells выше опорного (~1.3) → плавно растущий вклад.
    if (
        inp.buys_m5 is not None and inp.sells_m5 is not None
        and (inp.buys_m5 + inp.sells_m5) > 0 and s.signal_conf_buy_sell_ref > 0
    ):
        ratio = inp.buys_m5 / max(1, inp.sells_m5)
        ref = s.signal_conf_buy_sell_ref
        if ratio > ref:
            # Максимум вклада при ratio ≥ 2×ref.
            bonus += s.signal_conf_w_buy_pressure * min(1.0, (ratio - ref) / ref)
    # Здоровый оборот: vol_h1 относительно ликвидности → выше вклад.
    if (
        inp.vol_h1 is not None and inp.liquidity_usd is not None
        and inp.liquidity_usd > 0 and s.signal_conf_vol_liq_ref > 0
    ):
        turnover = inp.vol_h1 / inp.liquidity_usd
        bonus += s.signal_conf_w_volume * min(1.0, turnover / s.signal_conf_vol_liq_ref)
    # Всплеск объёма относительно предыдущих часов (по умолчанию ВЫКЛ флагом).
    # Отличается от оборота выше: ловит аномальный скачок активности как градиент.
    if s.vol_spike_enabled and s.signal_conf_w_vol_spike > 0:
        vs = volume_spike_ratio(inp.vol_h1, inp.vol_h6, inp.vol_h1_prev)
        bonus += volume_spike_bonus(
            vs, ref=s.signal_conf_vol_spike_ref, weight=s.signal_conf_w_vol_spike
        )
    return bonus
