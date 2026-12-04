"""Кэш моментума: второй запрос того же токена обслуживается из кэша (не бьёт сеть).

Без кэша DexScreener-эндпоинт дёргается по каждому токену каждый тик и ловит 429 —
из-за чего сигналы переставали создаваться.
"""
from __future__ import annotations

import pytest

from app.signals import momentum as M


class _FakeHttp:
    def __init__(self, payload):
        self.payload = payload
        self.calls = 0

    async def get_json(self, url, **kw):
        self.calls += 1
        return self.payload


_PAYLOAD = {"pairs": [{
    "chainId": "bsc", "priceChange": {"m5": "5"},
    "volume": {"h1": "1000", "h6": "6000"},
    "txns": {"m5": {"buys": "8", "sells": "2"}},
    "liquidity": {"usd": "50000"},
}]}


@pytest.mark.asyncio
async def test_momentum_second_call_cached():
    M._MOM_CACHE.clear()
    http = _FakeHttp(_PAYLOAD)
    m1 = await M.fetch_momentum(http, "http://x", "bsc", "0xAAA")
    m2 = await M.fetch_momentum(http, "http://x", "bsc", "0xAAA")
    assert http.calls == 1  # второй вызов — из кэша, без сетевого запроса
    assert m1 is m2
    assert m1.buys_m5 == 8 and m1.price_change_m5 == 5.0


@pytest.mark.asyncio
async def test_momentum_cache_expires():
    M._MOM_CACHE.clear()
    http = _FakeHttp(_PAYLOAD)
    await M.fetch_momentum(http, "http://x", "bsc", "0xAAA", ttl=0.0)
    await M.fetch_momentum(http, "http://x", "bsc", "0xAAA", ttl=0.0)
    assert http.calls == 2  # ttl=0 → кэш не держит, оба вызова бьют сеть


@pytest.mark.asyncio
async def test_momentum_caches_none():
    M._MOM_CACHE.clear()
    http = _FakeHttp({"pairs": []})  # нет пар → None
    r1 = await M.fetch_momentum(http, "http://x", "bsc", "0xZZZ")
    r2 = await M.fetch_momentum(http, "http://x", "bsc", "0xZZZ")
    assert r1 is None and r2 is None
    assert http.calls == 1  # None тоже кэшируется — не долбим впустую
