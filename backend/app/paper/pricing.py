"""Прайс-фид для бумажных позиций (DexScreener). Возвращает цену в USD или None."""
from __future__ import annotations

import logging
import time
from typing import Any

from ..discovery.base import HttpClient, to_float

logger = logging.getLogger("altsr.paper.pricing")

# Ключ прайс-кэша: (chain_lower, address_lower) -> (price_usd, ts).
PriceKey = tuple[str, str]
_PRICE_CACHE: dict[PriceKey, tuple[float, float]] = {}
_PRICE_TTL = 60.0  # сек: ограничиваем частоту обращений к DexScreener
_BATCH = 30        # DexScreener tokens-эндпоинт принимает до 30 адресов за запрос


# chain → имя сети в GeckoTerminal (для фолбэка цены при 429 DexScreener).
_CHAIN_TO_GECKO_NETWORK = {
    "ethereum": "eth",
    "eth": "eth",
    "bsc": "bsc",
    "base": "base",
    "polygon": "polygon_pos",
    "arbitrum": "arbitrum",
    "solana": "solana",
}

# Последняя «здравая» цена по токену: (chain,addr_lower) -> (price, ts).
# Нужна для guard от невозможных скачков цены ВВЕРХ (битые котировки DexScreener
# из микроликвидных пулов давали фейковые x100+ «выигрыши» в бумажном P&L).
_LAST_GOOD: dict[PriceKey, tuple[float, float]] = {}

# Кэш одиночной цены: (chain,addr) -> (price, ts). paper дёргает DexScreener по
# каждой открытой позиции каждый тик — без кэша это (вместе с signals-моментумом)
# выжирает rate-limit и ловит 429. TTL ~45с достаточно свеж для бумажных выходов.
_PRICE1_CACHE: dict[PriceKey, tuple[float, float]] = {}
_PRICE1_TTL = 45.0


def _best_price_from_pairs(payload: Any, min_liq: float) -> float | None:
    """Лучшая цена из пар DexScreener.

    Предпочитаем пулы с ликвидностью ≥ min_liq (цена из микропула ненадёжна и
    даёт мусорные котировки). Если таких нет — берём самый ликвидный из доступных,
    чтобы всё же отметить позицию (guard от скачков защитит от мусора отдельно).
    """
    pairs = (payload or {}).get("pairs") or []
    best_qual: tuple[float, float] | None = None  # (liq, price) среди liq>=min_liq
    best_any: tuple[float, float] | None = None    # (liq, price) среди всех
    for p in pairs:
        price = to_float(p.get("priceUsd"))
        if price is None or price <= 0:
            continue
        liq = to_float((p.get("liquidity") or {}).get("usd")) or 0.0
        if best_any is None or liq > best_any[0]:
            best_any = (liq, price)
        if liq >= min_liq and (best_qual is None or liq > best_qual[0]):
            best_qual = (liq, price)
    chosen = best_qual or best_any
    return chosen[1] if chosen else None


async def _gecko_price(http: HttpClient, gecko_base_url: str, chain: str, address: str) -> float | None:
    """Фолбэк-цена из GeckoTerminal simple/token_price. None при любой неудаче."""
    network = _CHAIN_TO_GECKO_NETWORK.get((chain or "").lower())
    if not network:
        return None
    url = f"{gecko_base_url}/simple/networks/{network}/token_price/{address}"
    try:
        payload = await http.get_json(url)
    except Exception as exc:  # noqa: BLE001 — фолбэк не должен ронять тик
        logger.warning("gecko price fetch failed: %s", exc)
        return None
    prices = (((payload or {}).get("data") or {}).get("attributes") or {}).get("token_prices") or {}
    return to_float(prices.get((address or "").lower()) or prices.get(address))


def apply_sanity_guard(
    chain: str, address: str, price: float | None, *,
    max_up_ratio: float = 6.0, window_s: float = 1200.0,
) -> float | None:
    """Отсечь невозможные скачки цены ВВЕРХ (фейковые выигрыши от битых котировок).

    Скачки ВНИЗ пропускаем без изменений — это реальные раги, их нужно ловить
    стоп-лоссом. Если новая цена > last_good * max_up_ratio в пределах окна —
    считаем её мусором, возвращаем последнюю здравую цену и НЕ обновляем якорь.
    None на входе → None (нет свежей котировки, позиция не переотмечается).
    """
    if price is None or price <= 0:
        return price
    key = ((chain or "").lower(), (address or "").lower())
    now = time.time()
    prev = _LAST_GOOD.get(key)
    if prev is not None and now - prev[1] < window_s and price > prev[0] * max_up_ratio:
        logger.warning(
            "price guard: %s:%s скачок %.3g→%.3g (x%.0f) отклонён как битая котировка",
            chain, address, prev[0], price, price / prev[0],
        )
        return prev[0]
    _LAST_GOOD[key] = (price, now)
    return price


async def fetch_price_usd(
    http: HttpClient, base_url: str, address: str, *,
    chain: str = "", min_liq: float = 0.0, gecko_base_url: str | None = None,
    birdeye_base_url: str | None = None, birdeye_key: str | None = None,
) -> float | None:
    """Текущая цена токена в USD — по ликвидной паре DexScreener, фолбэк GeckoTerminal.

    Guard применяется вызывающим (runner) через apply_sanity_guard, чтобы функция
    добычи цены оставалась чистой и тестируемой. Кэш (TTL) снижает нагрузку на
    DexScreener — тот же токен держится в позициях много тиков подряд.
    """
    key = ((chain or "").lower(), (address or "").lower())
    now = time.time()
    hit = _PRICE1_CACHE.get(key)
    if hit is not None and now - hit[1] < _PRICE1_TTL:
        return hit[0]
    url = f"{base_url}/latest/dex/tokens/{address}"
    payload = await http.get_json(url)
    price = _best_price_from_pairs(payload, min_liq)
    if price is None and gecko_base_url:
        price = await _gecko_price(http, gecko_base_url, chain, address)
    # Solana: свежие/pump.fun токены часто не в DexScreener/Gecko — цена из Birdeye.
    if price is None and birdeye_key and (chain or "").lower() == "solana":
        from ..discovery import birdeye
        price = await birdeye.fetch_price(
            http, base_url=birdeye_base_url or "https://public-api.birdeye.so",
            api_key=birdeye_key, chain="solana", address=address,
        )
    if price is not None:
        _PRICE1_CACHE[key] = (price, now)
    return price


async def fetch_prices_usd(
    http: HttpClient, base_url: str, keys: set[PriceKey], *, ttl: float = _PRICE_TTL
) -> dict[PriceKey, float]:
    """Цены в USD для набора (chain, address). Батчами по 30 адресов, с кэшем.

    Возвращает только те ключи, для которых цена нашлась. Сетевые сбои не роняют
    вызов — отдаём что есть (из кэша/успешных батчей).
    """
    now = time.time()
    out: dict[PriceKey, float] = {}
    need: list[PriceKey] = []
    for chain, addr in keys:
        k = (chain.lower(), addr.lower())
        hit = _PRICE_CACHE.get(k)
        if hit and now - hit[1] < ttl:
            out[k] = hit[0]
        else:
            need.append(k)
    if not need:
        return out

    uniq_addrs = list({addr for _c, addr in need})
    for i in range(0, len(uniq_addrs), _BATCH):
        chunk = uniq_addrs[i : i + _BATCH]
        url = f"{base_url}/latest/dex/tokens/{','.join(chunk)}"
        try:
            payload = await http.get_json(url)
        except Exception as exc:  # noqa: BLE001 — прайс не должен ронять оценку счёта
            logger.warning("batch price fetch failed: %s", exc)
            continue
        best: dict[PriceKey, tuple[float, float]] = {}  # (chain,addr)->(price,liq)
        for p in (payload or {}).get("pairs") or []:
            cid = (p.get("chainId") or "").lower()
            base_addr = ((p.get("baseToken") or {}).get("address") or "").lower()
            if not cid or not base_addr:
                continue
            price = to_float(p.get("priceUsd"))
            if price is None:
                continue
            liq = to_float((p.get("liquidity") or {}).get("usd")) or 0.0
            kk = (cid, base_addr)
            if kk not in best or liq > best[kk][1]:
                best[kk] = (price, liq)
        for kk, (price, _liq) in best.items():
            _PRICE_CACHE[kk] = (price, now)

    for k in need:
        hit = _PRICE_CACHE.get(k)
        if hit and now - hit[1] < ttl:
            out[k] = hit[0]
    return out


async def get_live_price_map(keys: set[PriceKey]) -> dict[PriceKey, float]:
    """Открыть HttpClient и вернуть {(chain,addr_lower): priceUsd}. Никогда не бросает."""
    if not keys:
        return {}
    from ..config import get_settings

    settings = get_settings()
    try:
        async with HttpClient(
            timeout=getattr(settings, "http_timeout_seconds", 10.0), max_retries=2
        ) as http:
            return await fetch_prices_usd(http, settings.dexscreener_base_url, keys)
    except Exception as exc:  # noqa: BLE001
        logger.warning("get_live_price_map failed: %s", exc)
        return {}
