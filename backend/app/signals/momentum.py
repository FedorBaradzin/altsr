"""Моментум из DexScreener — чтобы входить только в РАСТУЩИЕ токены.

DexScreener бесплатный, без ключа (300 req/min). Один запрос
`GET /latest/dex/tokens/{address}` отдаёт по каждой паре:
priceChange m5/h1/h6/h24, volume m5/h1/h6/h24, txns.*.buys/sells, liquidity.
Берём пару с наибольшей ликвидностью (предпочтительно нужной сети).

Падение провайдера не роняет скрининг: возвращаем None, решает движок.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from ..discovery.base import HttpClient

logger = logging.getLogger("altsr.signals.momentum")

# Кэш моментума: (chain,addr) -> (Momentum|None, ts). DexScreener-эндпоинт один и
# тот же дёргают и paper (цена), и signals (моментум) по каждому токену каждый тик —
# без кэша это выжирает лимит 300/мин и ответы начинают прилетать 429. Один и тот же
# токен держится в кандидатах/позициях много тиков подряд, поэтому кэш на ~45с режет
# число запросов в разы. Кэшируем и None (нет данных) — чтобы не долбить впустую.
_MOM_CACHE: dict[tuple[str, str], tuple["Momentum | None", float]] = {}
_MOM_TTL = 45.0


@dataclass
class Momentum:
    price_change_m5: float | None = None   # проценты, напр. +36.4
    price_change_h1: float | None = None
    vol_h1: float | None = None            # USD
    vol_h6: float | None = None
    buys_m5: int | None = None
    sells_m5: int | None = None
    buys_h1: int | None = None
    sells_h1: int | None = None


def _f(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _i(v) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _liq(p: dict) -> float:
    return _f((p.get("liquidity") or {}).get("usd")) or 0.0


def _momentum_from_birdeye(data: dict) -> Momentum | None:
    """Маппинг Birdeye token_overview → Momentum. Самое короткое окно Birdeye — 30м,
    используем его как прокси для m5 (для свежих Solana это разумный барьер качества)."""
    if not data:
        return None
    return Momentum(
        price_change_m5=_f(data.get("priceChange30mPercent")),
        price_change_h1=_f(data.get("priceChange1hPercent")),
        vol_h1=_f(data.get("v1hUSD")),
        vol_h6=_f(data.get("v6hUSD")),
        buys_m5=_i(data.get("buy30m")),
        sells_m5=_i(data.get("sell30m")),
        buys_h1=_i(data.get("buy1h")),
        sells_h1=_i(data.get("sell1h")),
    )


async def fetch_momentum(
    http: HttpClient, base_url: str, chain: str, address: str, *, ttl: float = _MOM_TTL,
    birdeye_base_url: str | None = None, birdeye_key: str | None = None,
) -> Momentum | None:
    """Моментум с кэшем (TTL). DexScreener основной; для Solana, которого DexScreener
    почти не индексирует (pump.fun), фолбэк на Birdeye — иначе свежий Solana без данных
    моментума не проходит вход и сигналов по нему нет."""
    key = (chain.lower(), address.lower())
    now = time.time()
    hit = _MOM_CACHE.get(key)
    if hit is not None and now - hit[1] < ttl:
        return hit[0]
    result = await _fetch_momentum_uncached(http, base_url, chain, address)
    if result is None and birdeye_key and chain.lower() == "solana":
        from ..discovery import birdeye
        data = await birdeye.fetch_overview(
            http, base_url=birdeye_base_url or "https://public-api.birdeye.so",
            api_key=birdeye_key, chain="solana", address=address,
        )
        result = _momentum_from_birdeye(data) if data else None
    _MOM_CACHE[key] = (result, now)
    return result


async def _fetch_momentum_uncached(
    http: HttpClient, base_url: str, chain: str, address: str
) -> Momentum | None:
    url = f"{base_url}/latest/dex/tokens/{address}"
    data = await http.get_json(url)
    if not isinstance(data, dict):
        return None
    pairs = data.get("pairs") or []
    if not pairs:
        return None
    same = [p for p in pairs if (p.get("chainId") or "").lower() == chain.lower()]
    pool = max(same or pairs, key=_liq)

    pc = pool.get("priceChange") or {}
    vol = pool.get("volume") or {}
    tx = pool.get("txns") or {}
    m5 = tx.get("m5") or {}
    h1 = tx.get("h1") or {}
    return Momentum(
        price_change_m5=_f(pc.get("m5")),
        price_change_h1=_f(pc.get("h1")),
        vol_h1=_f(vol.get("h1")),
        vol_h6=_f(vol.get("h6")),
        buys_m5=_i(m5.get("buys")),
        sells_m5=_i(m5.get("sells")),
        buys_h1=_i(h1.get("buys")),
        sells_h1=_i(h1.get("sells")),
    )
