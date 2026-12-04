"""Батч прайс-фид DexScreener: выбор самой ликвидной пары + кэш."""
from __future__ import annotations

from app.paper import pricing


class _FakeHttp:
    def __init__(self, payload):
        self.payload = payload
        self.calls: list[str] = []

    async def get_json(self, url, **kw):
        self.calls.append(url)
        return self.payload


async def test_fetch_prices_picks_best_liquidity_and_keys_by_chain():
    pricing._PRICE_CACHE.clear()
    payload = {"pairs": [
        {"chainId": "base", "baseToken": {"address": "0xAAA"}, "priceUsd": "2.0", "liquidity": {"usd": 1000}},
        {"chainId": "base", "baseToken": {"address": "0xAAA"}, "priceUsd": "3.0", "liquidity": {"usd": 50000}},
        {"chainId": "bsc", "baseToken": {"address": "0xBBB"}, "priceUsd": "0.5", "liquidity": {"usd": 9000}},
    ]}
    http = _FakeHttp(payload)
    out = await pricing.fetch_prices_usd(http, "http://x", {("base", "0xAAA"), ("bsc", "0xBBB")})
    assert out[("base", "0xaaa")] == 3.0   # самая ликвидная пара выигрывает
    assert out[("bsc", "0xbbb")] == 0.5


async def test_fetch_prices_uses_cache_on_second_call():
    pricing._PRICE_CACHE.clear()
    http1 = _FakeHttp({"pairs": [
        {"chainId": "base", "baseToken": {"address": "0xAAA"}, "priceUsd": "2.0", "liquidity": {"usd": 1000}},
    ]})
    await pricing.fetch_prices_usd(http1, "http://x", {("base", "0xAAA")})
    http2 = _FakeHttp({"pairs": []})
    out = await pricing.fetch_prices_usd(http2, "http://x", {("base", "0xAAA")})
    assert out[("base", "0xaaa")] == 2.0
    assert http2.calls == []   # обслужено из кэша, без сетевого запроса


async def test_fetch_prices_missing_token_absent_from_result():
    pricing._PRICE_CACHE.clear()
    http = _FakeHttp({"pairs": []})
    out = await pricing.fetch_prices_usd(http, "http://x", {("base", "0xZZZ")})
    assert ("base", "0xzzz") not in out


# --- предохранитель оценки (_ratio clamp): битая цена не рисует миллионы ---

class _Pos:
    def __init__(self, chain, address, entry_price, amount_usd=100.0,
                 bias=0.0, seed=0.0):
        self.chain = chain
        self.address = address
        self.entry_price = entry_price
        self.amount_usd = amount_usd
        self.bias = bias
        self.seed = seed
        import datetime as _dt
        self.opened_at = _dt.datetime.now(_dt.timezone.utc)


def test_ratio_clamps_absurd_glitch():
    from app.api.user_paper import _ratio, _MAX_RATIO
    # вход почти ноль (микро-монета), текущая нормальная -> множитель ~1e6
    pos = _Pos("solana", "AbC", entry_price=1e-10)
    r = _ratio(pos, {("solana", "abc"): 0.0004})
    assert r == _MAX_RATIO, f"ожидали кап {_MAX_RATIO}, получили {r}"


def test_ratio_normal_pass_through():
    from app.api.user_paper import _ratio
    pos = _Pos("solana", "AbC", entry_price=1.0)
    r = _ratio(pos, {("solana", "abc"): 1.6})
    assert abs(r - 1.6) < 1e-9


def test_ratio_floor_non_negative():
    from app.api.user_paper import _ratio
    pos = _Pos("solana", "AbC", entry_price=1.0)
    r = _ratio(pos, {("solana", "abc"): 0.0})  # cur<=0 -> падаем в legacy, не минус
    assert r >= 0.0


# --- guard от битых котировок в paper-движке (фикс фейкового +$3.1M) ---

def test_sanity_guard_rejects_absurd_upward_jump():
    pricing._LAST_GOOD.clear()
    # первая цена принимается и якорится
    assert pricing.apply_sanity_guard("bsc", "0xAAA", 2.0e-7) == 2.0e-7
    # скачок x784 (как NaiWa) — отклонён, возвращается последняя здравая
    assert pricing.apply_sanity_guard("bsc", "0xAAA", 2.0e-7 * 784) == 2.0e-7


def test_sanity_guard_allows_downward_move_for_rug_detection():
    pricing._LAST_GOOD.clear()
    pricing.apply_sanity_guard("bsc", "0xAAA", 1.0e-7)
    # падение (раг) должно проходить — иначе стоп-лосс не сработает
    assert pricing.apply_sanity_guard("bsc", "0xAAA", 1.0e-10) == 1.0e-10


def test_sanity_guard_passes_none():
    pricing._LAST_GOOD.clear()
    assert pricing.apply_sanity_guard("bsc", "0xAAA", None) is None


def test_best_price_prefers_liquid_pool_over_microglitch():
    payload = {"pairs": [
        {"priceUsd": "0.00003344", "liquidity": {"usd": "5"}},        # микропул, мусор
        {"priceUsd": "0.0000000426", "liquidity": {"usd": "40000"}},  # ликвидный, реальный
    ]}
    assert pricing._best_price_from_pairs(payload, 2000.0) == 4.26e-8


def test_best_price_falls_back_when_no_liquid_pool():
    payload = {"pairs": [{"priceUsd": "0.001", "liquidity": {"usd": "100"}}]}
    assert pricing._best_price_from_pairs(payload, 2000.0) == 0.001
