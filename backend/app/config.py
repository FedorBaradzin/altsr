"""Конфигурация приложения (Pydantic v2 settings).

Все ключи и параметры берутся из окружения/.env. В коде секретов нет.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Инфраструктура ---
    # Для прода: postgresql+asyncpg://user:pass@postgres:5432/altsr
    # Для тестов по умолчанию используется in-memory sqlite.
    database_url: str = Field(
        default="postgresql+asyncpg://altsr:altsr@localhost:5432/altsr",
        alias="DATABASE_URL",
    )
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    # --- Discovery: источники ---
    # Какие сети тянуть из GeckoTerminal new_pools (EVM-подобные + solana).
    gecko_networks: str = Field(default="eth,base,bsc,solana", alias="GECKO_NETWORKS")
    # ТОП-пулы по 24ч-объёму как ОСНОВНОЙ торговый универсум (устоявшиеся ликвидные
    # монеты). Дискавери тянет их наравне с new/trending; отбор кандидатов их приоритезит.
    gecko_top_enabled: bool = Field(default=True, alias="GECKO_TOP_ENABLED")
    gecko_top_pages: int = Field(default=1, alias="GECKO_TOP_PAGES")
    # При отборе кандидатов сигналов ставить топ/трендовые источники ВПЕРЁД, чтобы их
    # не топил поток свежих пулов (иначе они не попадают в batch и не торгуются).
    autotrade_prefer_quality_sources: bool = Field(
        default=True, alias="AUTOTRADE_PREFER_QUALITY_SOURCES"
    )
    gecko_base_url: str = Field(
        default="https://api.geckoterminal.com/api/v2", alias="GECKO_BASE_URL"
    )
    # Платный ключ CoinGecko (onchain-DEX = бывший GeckoTerminal API влит в CoinGecko).
    # Когда задан — onchain-вызовы идут на pro-api.coingecko.com с заголовком
    # x-cg-pro-api-key (снимает keyless-лимит ~10/мин, открывает trades/holders/megafilter).
    # ТОЛЬКО из серверного env, в репозиторий НИКОГДА.
    coingecko_api_key: str = Field(default="", alias="COINGECKO_API_KEY")
    dexscreener_base_url: str = Field(
        default="https://api.dexscreener.com", alias="DEXSCREENER_BASE_URL"
    )
    rugcheck_base_url: str = Field(
        default="https://api.rugcheck.xyz/v1", alias="RUGCHECK_BASE_URL"
    )
    rugcheck_enabled: bool = Field(default=False, alias="RUGCHECK_ENABLED")
    # GeckoTerminal token-info как доп. safety-сигнал (репутация площадки, та же,
    # по которой GeckoTerminal рисует плашку «Отмечен как скам-токен»). gt_score —
    # 0..100, выше = надёжнее; низкий балл → soft-риск (REVIEW, не BLOCK), чтобы не
    # полагаться только на GoPlus. «Нет данных» не влияет на вердикт.
    gecko_safety_enabled: bool = Field(default=True, alias="GECKO_SAFETY_ENABLED")
    gecko_safety_min_score: float = Field(
        default=35.0, alias="GECKO_SAFETY_MIN_SCORE"
    )
    # Моментум-движок (DexScreener): входим только в растущие токены.
    momentum_enabled: bool = Field(default=True, alias="MOMENTUM_ENABLED")
    momentum_require_data: bool = Field(default=True, alias="MOMENTUM_REQUIRE_DATA")
    momentum_min_change_m5: float = Field(default=0.0, alias="MOMENTUM_MIN_CHANGE_M5")
    momentum_min_change_h1: float = Field(default=0.0, alias="MOMENTUM_MIN_CHANGE_H1")
    momentum_min_buy_sell: float = Field(default=1.2, alias="MOMENTUM_MIN_BUY_SELL")

    # --- Технические индикаторы (T1, рычаги ①③) ---
    # Гейт входа по индикаторам. Консервативно выключен: включается, когда есть
    # ряды цен/свечей (приходят из OHLCV-источника, T10). Пороги — примеры, не рекомендация.
    indicators_enabled: bool = Field(default=False, alias="INDICATORS_ENABLED")
    # Нет данных для индикатора → блокировать (True) или пропускать его проверку (False).
    indicators_require_data: bool = Field(default=False, alias="INDICATORS_REQUIRE_DATA")
    indicator_roc_period: int = Field(default=1, alias="INDICATOR_ROC_PERIOD")
    indicator_roc_min: float = Field(default=0.0, alias="INDICATOR_ROC_MIN")
    indicator_buy_sell_min: float = Field(default=1.3, alias="INDICATOR_BUY_SELL_MIN")
    indicator_aroon_period: int = Field(default=14, alias="INDICATOR_AROON_PERIOD")
    indicator_aroon_osc_min: float = Field(default=0.0, alias="INDICATOR_AROON_OSC_MIN")
    indicator_atr_period: int = Field(default=14, alias="INDICATOR_ATR_PERIOD")
    # Движение (ATR, % от цены) должно перекрывать издержки fee+spread+slippage.
    indicator_cost_floor_pct: float = Field(default=2.0, alias="INDICATOR_COST_FLOOR_PCT")
    indicator_require_vol_rising: bool = Field(
        default=True, alias="INDICATOR_REQUIRE_VOL_RISING"
    )

    # --- Safety / анти-скам (Фаза 1) ---
    goplus_base_url: str = Field(
        default="https://api.gopluslabs.io/api/v1", alias="GOPLUS_BASE_URL"
    )
    honeypot_base_url: str = Field(
        default="https://api.honeypot.is/v2", alias="HONEYPOT_BASE_URL"
    )
    # Solana: не ставить PASS, пока LP-lock не подтверждён залоченным. Закрывает дыру,
    # когда GoPlus(solana) даёт только authority, а honeypot.is (EVM) и RugCheck недоступны.
    # Меньше скама ценой меньшего числа Solana-сигналов. По умолчанию включено (баланс).
    safety_solana_require_lp_lock: bool = Field(
        default=True, alias="SAFETY_SOLANA_REQUIRE_LP_LOCK"
    )
    # Сколько токенов скринить за один тик screener-воркера.
    screen_batch_size: int = Field(default=20, alias="SCREEN_BATCH_SIZE")
    screen_interval_seconds: int = Field(default=15, alias="SCREEN_INTERVAL_SECONDS")
    # Сколько REVIEW-токенов дополнительно ПЕРЕ-скринить за тик (поднять «мало данных»
    # до настоящего вердикта; 0 = выключить пере-скрининг).
    screen_rescreen_per_cycle: int = Field(default=6, alias="SCREEN_RESCREEN_PER_CYCLE")

    # --- Cross-source (T10) ---
    # Кросс-проверка сигналов между независимыми источниками для роста доверия.
    # Консервативно выключено: при включении расхождение двух safety-провайдеров
    # поднимает PASS → REVIEW, а подтверждение тренда по OHLCV — независимый сигнал.
    # Флаг rugcheck_enabled (второй safety-провайдер для Solana) объявлен выше, в
    # блоке discovery, и по умолчанию тоже False (их /report отдаёт HTTP 400).
    cross_source_enabled: bool = Field(default=False, alias="CROSS_SOURCE_ENABLED")
    # Штраф уверенности (доля 0..1), который снимается при расхождении источников.
    cross_source_confidence_penalty: float = Field(
        default=0.25, alias="CROSS_SOURCE_CONFIDENCE_PENALTY"
    )

    # --- Signal engine (Фаза 2) ---
    signal_min_liquidity_usd: float = Field(default=25000.0, alias="SIGNAL_MIN_LIQUIDITY_USD")
    signal_min_age_minutes: int = Field(default=30, alias="SIGNAL_MIN_AGE_MINUTES")
    signal_max_age_minutes: int = Field(default=1440, alias="SIGNAL_MAX_AGE_MINUTES")
    signal_min_holders: int = Field(default=0, alias="SIGNAL_MIN_HOLDERS")
    signal_require_pass: bool = Field(default=True, alias="SIGNAL_REQUIRE_PASS")
    signal_max_risk: int = Field(default=15, alias="SIGNAL_MAX_RISK")
    # --- Ранний вход по реальным сделкам (Gecko trades, платный onchain-ключ) ---
    # Подтверждаем buy-pressure (перевес покупок) + рост уникальных покупателей
    # ТОЛЬКО на кандидатах, уже прошедших дешёвые гейты — экономно по квоте API.
    signal_gecko_trades_enabled: bool = Field(default=False, alias="SIGNAL_GECKO_TRADES_ENABLED")
    signal_gecko_trades_window_min: int = Field(default=60, alias="SIGNAL_GECKO_TRADES_WINDOW_MIN")
    # Защита квоты API: максимум подтверждений сделками за один тик.
    signal_gecko_trades_max_per_tick: int = Field(default=20, alias="SIGNAL_GECKO_TRADES_MAX_PER_TICK")
    # Порог перевеса покупок: net (buys−sells)/(buys+sells) ∈ [−1,1]. 0.10 = +10% перевес.
    signal_min_buy_pressure: float = Field(default=0.10, alias="SIGNAL_MIN_BUY_PRESSURE")
    # Минимум уникальных покупателей в окне (рост покупателей).
    signal_min_trade_buyers: int = Field(default=4, alias="SIGNAL_MIN_TRADE_BUYERS")
    # Вклад сильного buy-pressure в уверенность.
    signal_conf_w_trade_bp: float = Field(default=0.12, alias="SIGNAL_CONF_W_TRADE_BP")
    # Вклад растущей ликвидности (current > first_liquidity) в уверенность.
    signal_conf_w_liq_growth: float = Field(default=0.08, alias="SIGNAL_CONF_W_LIQ_GROWTH")

    # --- Анти-раг гейт (GoPlus token-security) перед эмиссией сигнала ---
    # Блокирует honeypot / cannot-sell / высокий sell/buy-tax на EVM (BSC и др.) —
    # это ~80% наших paper-убытков. Solana не покрыта (fail-open). Ошибка API → fail-open.
    rug_gate_enabled: bool = Field(default=False, alias="RUG_GATE_ENABLED")
    rug_max_sell_tax: float = Field(default=0.10, alias="RUG_MAX_SELL_TAX")
    rug_max_buy_tax: float = Field(default=0.10, alias="RUG_MAX_BUY_TAX")
    # Мин. доля залоченной/сожжённой ликвидности (0..1). 0 = выкл. 0.5 = требуем ≥50%.
    # Ловит "мягкие" раги: чистый контракт, но LP в одном незалоченном кошельке → слив.
    rug_min_lp_locked: float = Field(default=0.0, alias="RUG_MIN_LP_LOCKED")
    # Fail-closed: для EVM-токенов, где GoPlus НЕ отдал данные LP (частый случай у
    # только что созданных токенов — данные с задержкой), блокируем вход. Именно так
    # раги проскакивали: нет данных → fail-open → −100%. Solana (не EVM) не затронута.
    rug_require_lp_data: bool = Field(default=False, alias="RUG_REQUIRE_LP_DATA")

    # --- Ignition-гейт: входим ТОЛЬКО в токены, которые ускоряются ПРЯМО СЕЙЧАС ---
    # Бьёт по dead-flat (95% входов не растут): требуем свежий рост m5 + реальных
    # покупателей за 5 мин + перевес покупок + ускорение объёма + НЕ перегрет h1.
    # Проверяется только где есть данные; при отсутствии — по ignition_require_data.
    ignition_enabled: bool = Field(default=False, alias="IGNITION_ENABLED")
    ignition_min_m5: float = Field(default=2.5, alias="IGNITION_MIN_M5")  # % за 5 мин
    ignition_min_buys_m5: int = Field(default=5, alias="IGNITION_MIN_BUYS_M5")
    ignition_min_buy_fraction: float = Field(default=0.58, alias="IGNITION_MIN_BUY_FRACTION")
    ignition_vol_mult: float = Field(default=1.3, alias="IGNITION_VOL_MULT")  # vol_h1 vs vol_h6/6
    ignition_max_h1: float = Field(default=150.0, alias="IGNITION_MAX_H1")  # % — анти-перегрев
    ignition_require_data: bool = Field(default=False, alias="IGNITION_REQUIRE_DATA")
    rug_cache_ttl_seconds: float = Field(default=1800.0, alias="RUG_CACHE_TTL_SECONDS")
    rug_max_per_tick: int = Field(default=20, alias="RUG_MAX_PER_TICK")

    # Smart-money на входе: опциональный гейт (выкл) + вклад в уверенность.
    signal_require_smart_money: bool = Field(default=False, alias="SIGNAL_REQUIRE_SMART_MONEY")
    signal_min_smart_wallets: int = Field(default=2, alias="SIGNAL_MIN_SMART_WALLETS")
    signal_conf_w_smart: float = Field(default=0.15, alias="SIGNAL_CONF_W_SMART")
    signal_conf_smart_scale: float = Field(default=3.0, alias="SIGNAL_CONF_SMART_SCALE")
    # Мягкое условие входа (НЕ жёсткий гейт): среди прошедших моментум берём только
    # те, где ЕСТЬ smart-money ИЛИ реально свежий сильный рост m5. Отсекает "доехавшие"
    # пампы (чуть плюсовой h1, но плоский m5, без smart-денег). Полностью env-настраиваемо;
    # выключается SIGNAL_SOFT_SMART_ENABLED=false. Активно только когда жёсткий гейт выключен.
    signal_soft_smart_enabled: bool = Field(default=False, alias="SIGNAL_SOFT_SMART_ENABLED")
    signal_soft_min_smart_wallets: int = Field(default=1, alias="SIGNAL_SOFT_MIN_SMART_WALLETS")
    signal_soft_strong_m5: float = Field(default=3.0, alias="SIGNAL_SOFT_STRONG_M5")
    # T10/item 4: «трендовость» как мягкий сигнал. is_trending = токен виден в
    # trending-ленте GeckoTerminal (веб-визиты + ончейн-активность) — честный признак
    # РЕАЛЬНОГО движения, которого нет у мёртвого плоского мусора (см. диагноз
    # застоя −1% от 2026-11-23). Бонус к уверенности действует всегда (ранжирование).
    # Мягкий гейт (по умолчанию ВЫКЛ): если включён — не входим в НЕ-трендовый токен,
    # если у него нет smart-money и нет сильного m5. Env: SIGNAL_SOFT_TRENDING_ENABLED.
    signal_soft_trending_enabled: bool = Field(
        default=False, alias="SIGNAL_SOFT_TRENDING_ENABLED"
    )
    signal_conf_w_trending: float = Field(default=0.10, alias="SIGNAL_CONF_W_TRENDING")
    # Порог "низкой ликвидности" для радара/лендинга и минимальный возраст
    # токена, после которого он считается "выжившим" (проверенным).
    radar_low_liquidity_usd: float = Field(default=15000.0, alias="RADAR_LOW_LIQUIDITY_USD")
    verified_min_age_hours: float = Field(default=6.0, alias="VERIFIED_MIN_AGE_HOURS")
    verified_max_liquidity_usd: float = Field(default=5_000_000.0, alias="VERIFIED_MAX_LIQUIDITY_USD")
    # Потолок роста за 24ч для блока «Растущие» (%). Выше — считаем артефактом
    # данных (цена у нуля) и не показываем: 900% = ×10, правдоподобный максимум.
    fresh_max_change_pct: float = Field(default=900.0, alias="FRESH_MAX_CHANGE_PCT")
    # Минимальная уверенность сигнала для входа (0..1). Выше порог → меньше,
    # но качественнее входов, меньше просадок.
    signal_min_confidence: float = Field(default=0.88, alias="SIGNAL_MIN_CONFIDENCE")
    # Веса динамической части уверенности: краткосрочный моментум (m5/h1),
    # давление покупок и оборот к ликвидности. Повышают ожидаемую ценность и
    # качество ранжирования входов — это НЕ гарантия прибыли (большинство новых
    # токенов идут в ноль). Применяются только к входам, уже прошедшим ворота.
    signal_conf_w_mom_m5: float = Field(default=0.10, alias="SIGNAL_CONF_W_MOM_M5")
    signal_conf_w_mom_h1: float = Field(default=0.12, alias="SIGNAL_CONF_W_MOM_H1")
    signal_conf_w_buy_pressure: float = Field(default=0.10, alias="SIGNAL_CONF_W_BUY_PRESSURE")
    signal_conf_w_volume: float = Field(default=0.08, alias="SIGNAL_CONF_W_VOLUME")
    # Опорные точки нормировки вкладов (в % роста, отношении buys/sells и обороте).
    signal_conf_mom_m5_scale: float = Field(default=10.0, alias="SIGNAL_CONF_MOM_M5_SCALE")
    signal_conf_mom_h1_scale: float = Field(default=50.0, alias="SIGNAL_CONF_MOM_H1_SCALE")
    signal_conf_buy_sell_ref: float = Field(default=1.3, alias="SIGNAL_CONF_BUY_SELL_REF")
    signal_conf_vol_liq_ref: float = Field(default=1.0, alias="SIGNAL_CONF_VOL_LIQ_REF")
    # Volume-spike (всплеск объёма относительно предыдущих часов). По умолчанию
    # ВЫКЛ, чтобы поведение не менялось; включается на сервере отдельным флагом.
    # vol_spike_min > 0 вместе с vol_spike_enabled добавляет необязательные ворота
    # входа «объём должен всплеснуть ≥ N×». Вклад в уверенность — градиентом.
    vol_spike_enabled: bool = Field(default=False, alias="VOL_SPIKE_ENABLED")
    signal_conf_w_vol_spike: float = Field(default=0.10, alias="SIGNAL_CONF_W_VOL_SPIKE")
    signal_conf_vol_spike_ref: float = Field(default=3.0, alias="SIGNAL_CONF_VOL_SPIKE_REF")
    signal_vol_spike_min: float = Field(default=0.0, alias="SIGNAL_VOL_SPIKE_MIN")
    signal_batch_size: int = Field(default=30, alias="SIGNAL_BATCH_SIZE")
    signal_interval_seconds: int = Field(default=20, alias="SIGNAL_INTERVAL_SECONDS")
    # --- Свежая перепроверка безопасности ПЕРЕД отправкой в Telegram (анти-скам) ---
    # Хранимый safety-отчёт пишется один раз при discovery и может устареть: токен
    # получил PASS рано, позже его пометили скамом (репорты/изменился LP/холдеры/
    # появились GoPlus-флаги). Без свежей проверки воркер видит старый PASS и шлёт
    # BUY в Telegram. Этот флаг заставляет перескринить кандидата ПЕРЕД отправкой;
    # если свежий вердикт != PASS или токен malicious — сигнал НЕ создаётся и НЕ
    # уходит в Telegram, а хранимый отчёт обновляется (лента тоже перестаёт его
    # показывать зелёным). Сетевой вызов делается только для кандидата, уже
    # прошедшего ворота входа, — это дёшево и не бьёт по rate-limit.
    signal_recheck_safety_before_send: bool = Field(
        default=True, alias="SIGNAL_RECHECK_SAFETY_BEFORE_SEND"
    )

    # --- Session controller «ночная смена» (T5, видео 70) ---
    session_enabled: bool = Field(default=False, alias="SESSION_ENABLED")
    # Потолок одновременно развёрнутого капитала (0 = без лимита).
    session_budget_cap_usd: float = Field(default=0.0, alias="SESSION_BUDGET_CAP_USD")
    # Просадка реализованного P&L от старта, после которой сессия стоп + kill-switch.
    session_stop_pct: float = Field(default=0.20, alias="SESSION_STOP_PCT")

    # --- Portfolio-мультиплексор (T9, видео 71) ---
    multiplexer_enabled: bool = Field(default=False, alias="MULTIPLEXER_ENABLED")
    multiplexer_instances: int = Field(default=1, alias="MULTIPLEXER_INSTANCES")
    multiplexer_total_bank_usd: float = Field(
        default=0.0, alias="MULTIPLEXER_TOTAL_BANK_USD")
    multiplexer_global_stop_pct: float = Field(
        default=0.20, alias="MULTIPLEXER_GLOBAL_STOP_PCT")

    # --- Позиционный сайзинг по conviction (T7, рычаг ⑥) ---
    sizing_enabled: bool = Field(default=False, alias="SIZING_ENABLED")
    sizing_min_confidence: float = Field(default=0.5, alias="SIZING_MIN_CONFIDENCE")
    sizing_min_pos_pct: float = Field(default=0.002, alias="SIZING_MIN_POS_PCT")
    sizing_max_pos_pct: float = Field(default=0.01, alias="SIZING_MAX_POS_PCT")

    # --- Hard-rules R1–R6 (T4, видео 70/71) ---
    hard_rules_enabled: bool = Field(default=False, alias="HARD_RULES_ENABLED")
    hr_min_volume_usd: float = Field(default=0.0, alias="HR_MIN_VOLUME_USD")
    hr_require_verified: bool = Field(default=False, alias="HR_REQUIRE_VERIFIED")
    hr_sell_buy_max: float = Field(default=2.0, alias="HR_SELL_BUY_MAX")
    hr_dev_max_pct: float = Field(default=10.0, alias="HR_DEV_MAX_PCT")
    hr_max_consec_losses: int = Field(default=2, alias="HR_MAX_CONSEC_LOSSES")

    # --- Обучение на исходах (T3, рычаг ④) ---
    # confidence из обученных весов (при наличии) вместо эвристики.
    calibration_enabled: bool = Field(default=False, alias="CALIBRATION_ENABLED")
    # Горизонт фиксации исхода сигнала (вырос/упал), минут.
    outcome_horizon_minutes: int = Field(default=30, alias="OUTCOME_HORIZON_MIN")
    # Минимум размеченных примеров для калибровки; иначе fallback на эвристику.
    calibration_min_samples: int = Field(default=50, alias="CALIBRATION_MIN_SAMPLES")

    # --- Paper executor (Фаза 3) — ТОЛЬКО бумага, реальных денег нет ---
    paper_start_balance: float = Field(default=100_000.0, alias="PAPER_START_BALANCE")
    paper_position_size_usd: float = Field(default=300.0, alias="PAPER_POSITION_SIZE_USD")
    paper_max_positions: int = Field(default=10, alias="PAPER_MAX_POSITIONS")
    paper_daily_loss_limit_usd: float = Field(default=500.0, alias="PAPER_DAILY_LOSS_LIMIT_USD")
    # Входим ТОЛЬКО в свежие сигналы: не дренируем устаревший бэклог (старые base/bsc
    # микрокапы без позиции крутились каждый цикл). 0 = выкл (прежнее поведение).
    paper_signal_max_age_minutes: float = Field(default=0.0, alias="PAPER_SIGNAL_MAX_AGE_MINUTES")

    # --- СПЛИТ: два лейна в одном движке через размер позиции по тиру токена ---
    # Core (зрелый+ликвидный) = полный размер → стабильность; moonshot (свежий микрокап)
    # = малый размер → раг бьёт в разы меньше, но 100x всё равно окупает. Выкл → плоский
    # размер paper_position_size_usd (прежнее поведение).
    paper_split_enabled: bool = Field(default=False, alias="PAPER_SPLIT_ENABLED")
    paper_core_min_age_minutes: float = Field(default=60.0, alias="PAPER_CORE_MIN_AGE_MINUTES")
    paper_core_min_liquidity_usd: float = Field(default=30000.0, alias="PAPER_CORE_MIN_LIQUIDITY_USD")
    paper_core_size_usd: float = Field(default=300.0, alias="PAPER_CORE_SIZE_USD")
    paper_moonshot_size_usd: float = Field(default=75.0, alias="PAPER_MOONSHOT_SIZE_USD")
    paper_hard_stop_pct: float = Field(default=0.15, alias="PAPER_HARD_STOP_PCT")
    paper_arm_after_profit_pct: float = Field(default=0.12, alias="PAPER_ARM_AFTER_PROFIT_PCT")
    paper_trailing_stop_pct: float = Field(default=0.06, alias="PAPER_TRAILING_STOP_PCT")
    # Реалистичный тейк для мемов: +100% (2x) за всю историю взяла 1 сделка из 115,
    # а +30% доходили 17 — поэтому фиксируем бóльшую часть на +35%, остаток ведём трейлингом.
    paper_take_profit_x: float = Field(default=1.35, alias="PAPER_TAKE_PROFIT_X")
    paper_take_profit_fraction: float = Field(default=0.7, alias="PAPER_TAKE_PROFIT_FRACTION")
    paper_stall_minutes: int = Field(default=15, alias="PAPER_STALL_MINUTES")
    paper_max_hold_minutes: int = Field(default=240, alias="PAPER_MAX_HOLD_MINUTES")
    paper_cost_pct: float = Field(default=0.01, alias="PAPER_COST_PCT")  # издержки на сторону
    paper_deny_chains: str = Field(default="", alias="PAPER_DENY_CHAINS")  # сети, исключённые из бумажного входа (напр. "base")
    paper_interval_seconds: int = Field(default=10, alias="PAPER_INTERVAL_SECONDS")
    # --- Тренд ликвидности + быстрый выход (T2, рычаги ②⑤) ---
    # Падение ликвидности между срезами больше порога → не входить / немедленный выход.
    paper_liq_drop_pct: float = Field(default=0.10, alias="PAPER_LIQ_DROP_PCT")
    # --- Лестница выходов (опционально; пусто/False = старое поведение один TP) ---
    paper_exit_ladder: str = Field(default="", alias="PAPER_EXIT_LADDER")
    paper_exit_ladder_enabled: bool = Field(default=False, alias="PAPER_EXIT_LADDER_ENABLED")
    # --- Smart-money (анализ ончейн-сделок; НЕ торговля) ---
    smartmoney_enabled: bool = Field(default=False, alias="SMARTMONEY_ENABLED")
    smartmoney_max_tokens_per_cycle: int = Field(default=20, alias="SMARTMONEY_MAX_TOKENS_PER_CYCLE")
    smartmoney_early_trades: int = Field(default=10, alias="SMARTMONEY_EARLY_TRADES")
    smartmoney_min_pass_for_notable: int = Field(default=2, alias="SMARTMONEY_MIN_PASS_FOR_NOTABLE")
    smartmoney_concurrency: int = Field(default=3, alias="SMARTMONEY_CONCURRENCY")
    smartmoney_recheck_seconds: int = Field(default=3600, alias="SMARTMONEY_RECHECK_SECONDS")
    # Ускоренный опрос цены/ликвидности для ОТКРЫТЫХ позиций (вместо paper_interval).
    paper_open_poll_seconds: int = Field(default=5, alias="PAPER_OPEN_POLL_SECONDS")
    # Рост налога на продажу (абсолютные проценты) считается критическим изменением.
    paper_sell_tax_jump_pct: float = Field(default=5.0, alias="PAPER_SELL_TAX_JUMP_PCT")

    # --- Анти-скам гейт входа автотрейда ---
    # Не входить в токены с плохим вердиктом безопасности (меньше, но качественнее сделок).
    # BLOCK = доказанный скам → всегда пропускаем. REVIEW = не подтверждён → пропускаем по
    # умолчанию. Токены без отчёта (ещё не сканированы) и PASS — входим.
    paper_skip_block_safety: bool = Field(default=True, alias="PAPER_SKIP_BLOCK_SAFETY")
    paper_skip_review_safety: bool = Field(default=True, alias="PAPER_SKIP_REVIEW_SAFETY")

    # --- Reviewer (T6) — пост-трейд разбор + авто-блеклист ---
    # Мастер-гейт: включает учёт блеклиста на входе executor. Консервативно OFF.
    reviewer_enabled: bool = Field(default=False, alias="REVIEWER_ENABLED")
    # При убытке автоматически вносить токен в карантин (блеклист).
    blacklist_on_loss: bool = Field(default=True, alias="BLACKLIST_ON_LOSS")
    # Сколько держать токен в карантине (сек). По умолчанию — сутки.
    blacklist_ttl_seconds: int = Field(default=86_400, alias="BLACKLIST_TTL_SECONDS")

    # --- Live-исполнение (Фаза 5). ВЫКЛЮЧЕНО по умолчанию. Реальные деньги. ---
    live_trading_enabled: bool = Field(default=False, alias="LIVE_TRADING_ENABLED")
    live_require_confirmation: bool = Field(default=True, alias="LIVE_REQUIRE_CONFIRMATION")
    live_daily_cap_usd: float = Field(default=0.0, alias="LIVE_DAILY_CAP_USD")  # 0 = трат нет
    live_max_trade_usd: float = Field(default=0.0, alias="LIVE_MAX_TRADE_USD")
    live_wallet_address: str = Field(default="", alias="LIVE_WALLET_ADDRESS")
    live_private_rpc: str = Field(default="", alias="LIVE_PRIVATE_RPC")

    # --- Аккаунты и сессии ---
    jwt_secret: str = Field(default="dev-insecure-change-me", alias="JWT_SECRET")
    # Админы: список идентификаторов (subject кошелька/google/telegram ИЛИ email), через запятую.
    admin_identifiers: str = Field(default="", alias="ADMIN_IDENTIFIERS")
    session_ttl_hours: int = Field(default=720, alias="SESSION_TTL_HOURS")  # 30 дней
    # Google OAuth
    google_client_id: str = Field(default="", alias="GOOGLE_CLIENT_ID")
    google_client_secret: str = Field(default="", alias="GOOGLE_CLIENT_SECRET")
    google_redirect_uri: str = Field(default="", alias="GOOGLE_REDIRECT_URI")
    # Telegram login использует telegram_bot_token (ниже).

    # --- Биллинг: NOWPayments (крипто) ---
    nowpayments_api_key: str = Field(default="", alias="NOWPAYMENTS_API_KEY")
    nowpayments_ipn_secret: str = Field(default="", alias="NOWPAYMENTS_IPN_SECRET")
    nowpayments_base_url: str = Field(
        default="https://api.nowpayments.io/v1", alias="NOWPAYMENTS_BASE_URL"
    )
    # Скидка приглашённому по реф-ссылке: тот, у кого referred_by_id задан, платит на
    # столько меньше при оплате тарифа (доля 0..1). 0.05 = −5%. Это РЕАЛЬНАЯ скидка на
    # покупку, а не бонус-обещание; реферальная комиссия считается от фактически
    # уплаченной (уже сниженной) суммы. Выключить → 0.0.
    referral_referred_discount_pct: float = Field(
        default=0.05, alias="REFERRAL_REFERRED_DISCOUNT_PCT"
    )

    # --- ИИ-слой новостей (Фаза 4) ---
    ai_enabled: bool = Field(default=False, alias="AI_ENABLED")  # без ключа → фолбэк по правилам
    ai_base_url: str = Field(default="https://api.openai.com/v1", alias="AI_BASE_URL")
    ai_api_key: str = Field(default="", alias="AI_API_KEY")
    ai_model: str = Field(default="gpt-4o-mini", alias="AI_MODEL")
    news_feeds: str = Field(default="", alias="NEWS_FEEDS")  # запятая-разделённые RSS-URL
    news_batch_size: int = Field(default=25, alias="NEWS_BATCH_SIZE")
    news_interval_seconds: int = Field(default=120, alias="NEWS_INTERVAL_SECONDS")

    # --- Контент-движок: SEO-статьи из новостей (оригинальный разбор, не копия) ---
    content_enabled: bool = Field(default=True, alias="CONTENT_ENABLED")
    articles_per_day: int = Field(default=5, alias="ARTICLES_PER_DAY")  # тем/день
    content_lang: str = Field(default="en", alias="CONTENT_LANG")
    # Языки SEO-статей: на каждую тему генерируем версию на каждом языке.
    content_langs_raw: str = Field(default="en,ru", alias="CONTENT_LANGS")
    site_url: str = Field(default="https://altsr.app", alias="SITE_URL")

    @property
    def content_langs(self) -> list[str]:
        seen: list[str] = []
        for x in self.content_langs_raw.split(","):
            v = x.strip().lower()
            if v and v not in seen:
                seen.append(v)
        return seen or [self.content_lang]

    # --- Metricool: авто-постинг статей в соцсети (OFF по умолчанию) ---
    metricool_enabled: bool = Field(default=False, alias="METRICOOL_ENABLED")
    metricool_base_url: str = Field(
        default="https://app.metricool.com/api", alias="METRICOOL_BASE_URL"
    )
    metricool_user_token: str = Field(default="", alias="METRICOOL_USER_TOKEN")
    metricool_user_id: str = Field(default="", alias="METRICOOL_USER_ID")
    metricool_blog_id: str = Field(default="", alias="METRICOOL_BLOG_ID")
    metricool_networks: str = Field(default="twitter,telegram", alias="METRICOOL_NETWORKS")
    social_posts_per_run: int = Field(default=3, alias="SOCIAL_POSTS_PER_RUN")

    @property
    def metricool_network_list(self) -> list[str]:
        return [n.strip() for n in self.metricool_networks.split(",") if n.strip()]

    @property
    def news_feed_list(self) -> list[str]:
        return [u.strip() for u in self.news_feeds.split(",") if u.strip()]

    # --- Event bus (T8) ---
    # Шина доменных событий → Redis pub/sub (бэкенд только эмитит). OFF по умолчанию.
    eventbus_enabled: bool = Field(default=False, alias="EVENTBUS_ENABLED")
    # Тихие часы: пер-событийные уведомления копим в дайджест, а не шлём сразу.
    quiet_hours_start: int = Field(default=23, alias="QUIET_HOURS_START")
    quiet_hours_end: int = Field(default=8, alias="QUIET_HOURS_END")
    # Когда собирать и слать дайджест за тихие часы ("HH:MM", локальное время воркера).
    digest_at: str = Field(default="08:00", alias="DIGEST_AT")

    # --- Telegram (уведомления) ---
    telegram_bot_token: str = Field(default="", alias="TELEGRAM_BOT_TOKEN")
    telegram_chat_id: str = Field(default="", alias="TELEGRAM_CHAT_ID")
    telegram_api_base: str = Field(
        default="https://api.telegram.org", alias="TELEGRAM_API_BASE"
    )
    # Админский чат для служебных алертов (отдельно от пользовательского канала
    # сигналов). Пусто → админские алерты в Telegram не шлются (только лог).
    telegram_admin_chat_id: str = Field(default="", alias="TELEGRAM_ADMIN_CHAT_ID")
    # Алерт в админский чат каждый раз, когда свежая перепроверка поймала скам
    # ПЕРЕД отправкой в Telegram — видно, что защита реально срабатывает.
    signal_alert_on_blocked_scam: bool = Field(
        default=True, alias="SIGNAL_ALERT_ON_BLOCKED_SCAM"
    )

    # Интервал поллинга discovery в секундах.
    poll_interval_seconds: int = Field(default=30, alias="POLL_INTERVAL_SECONDS")
    # TTL ключа дедупа в Redis (сек). За это время повторная вставка не плодит дубли.
    dedup_ttl_seconds: int = Field(default=86_400, alias="DEDUP_TTL_SECONDS")
    # Таймаут HTTP-запросов к внешним API.
    http_timeout_seconds: float = Field(default=15.0, alias="HTTP_TIMEOUT_SECONDS")
    # Макс. ретраев с backoff на внешние API.
    http_max_retries: int = Field(default=3, alias="HTTP_MAX_RETRIES")

    # Необязательные ключи (Фаза 1+). Пустые по умолчанию.
    birdeye_api_key: str = Field(default="", alias="BIRDEYE_API_KEY")
    helius_api_key: str = Field(default="", alias="HELIUS_API_KEY")

    # --- Birdeye: ранний discovery (new_listing). Ключ — только в .env/env. ---
    birdeye_enabled: bool = Field(default=False, alias="BIRDEYE_ENABLED")
    birdeye_base_url: str = Field(
        default="https://public-api.birdeye.so", alias="BIRDEYE_BASE_URL"
    )
    # Сети Birdeye для new_listing (их имена: solana, ethereum, base, bsc, ...).
    birdeye_chains: str = Field(default="solana", alias="BIRDEYE_CHAINS")
    birdeye_new_listing_limit: int = Field(default=20, alias="BIRDEYE_NEW_LISTING_LIMIT")
    # Отдельный интервал опроса Birdeye (сек): реже общего цикла discovery, чтобы
    # экономить CU и укладываться в бесплатный лимит. 0 = каждый тик. По умолчанию 3 мин.
    birdeye_interval_seconds: int = Field(default=180, alias="BIRDEYE_INTERVAL_SECONDS")

    @property
    def birdeye_chain_list(self) -> list[str]:
        return [c.strip().lower() for c in self.birdeye_chains.split(",") if c.strip()]

    @property
    def birdeye_active(self) -> bool:
        """Birdeye включается явным флагом ИЛИ самим наличием ключа (удобнее в настройке)."""
        return self.birdeye_enabled or bool(self.birdeye_api_key)

    # --- Coinglass: МАКРО-режим рынка (деривативы BTC/ETH + весь рынок) ---
    # Это НЕ детектор микрокап-токенов, а опциональный «market regime»-фильтр
    # (funding / open interest / ликвидации / long-short). По умолчанию ВЫКЛ и
    # НИКОГДА не является жёстким гейтом торговли. Ключ — только из env/.env.
    coinglass_api_key: str = Field(default="", alias="COINGLASS_API_KEY")
    coinglass_base_url: str = Field(
        default="https://open-api-v4.coinglass.com", alias="COINGLASS_BASE_URL"
    )
    coinglass_enabled: bool = Field(default=False, alias="COINGLASS_ENABLED")
    # TTL in-memory кэша ответов Coinglass (сек) — бережём лимит тарифа ($35).
    coinglass_cache_seconds: int = Field(default=120, alias="COINGLASS_CACHE_SECONDS")
    # Интервал истории. Тариф HOBBYIST допускает только {4h,6h,8h,12h,1d} —
    # 1h/ниже отдают 403 «not available for your plan». Дефолт 4h (подтверждён живьём).
    coinglass_interval: str = Field(default="4h", alias="COINGLASS_INTERVAL")

    # CORS для фронтенда.
    cors_origins: str = Field(default="http://localhost:3000", alias="CORS_ORIGINS")

    @property
    def admin_identifier_list(self) -> list[str]:
        return [x.strip().lower() for x in self.admin_identifiers.split(",") if x.strip()]

    @property
    def gecko_network_list(self) -> list[str]:
        return [n.strip() for n in self.gecko_networks.split(",") if n.strip()]

    @property
    def gecko_key_active(self) -> bool:
        return bool((self.coingecko_api_key or "").strip())

    @property
    def onchain_base_url(self) -> str:
        """База для onchain-DEX вызовов: pro-api при наличии ключа, иначе keyless.
        Относительные пути (/networks/...) совпадают у обоих."""
        if self.gecko_key_active:
            return "https://pro-api.coingecko.com/api/v3/onchain"
        return self.gecko_base_url

    @property
    def onchain_headers(self) -> dict[str, str]:
        """Заголовок ключа ТОЛЬКО для gecko-вызовов (не вешаем на общий http —
        иначе ключ утечёт в dexscreener/rugcheck)."""
        if self.gecko_key_active:
            return {"x-cg-pro-api-key": (self.coingecko_api_key or "").strip()}
        return {}

    @property
    def paper_deny_chain_list(self) -> list[str]:
        return [c.strip().lower() for c in self.paper_deny_chains.split(",") if c.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
