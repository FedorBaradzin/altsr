"""GoPlus token-security — анти-раг гейт перед сигналом.

Ловит honeypot / невозможность продать / конскую комиссию на продажу —
это ~80% наших paper-убытков (BSC-мемы, у которых выдёргивают ликвидность).

GET https://api.gopluslabs.io/api/v1/token_security/{chain_id}?contract_addresses={addr}
Бесплатно, без ключа. Поддержка EVM (BSC=56, ETH=1, Base=8453, ...).
Solana — отдельный эндпоинт, здесь НЕ покрыт → fail-open (не блокируем).
Любая ошибка/недоступность API → fail-open, чтобы не глушить весь вход.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

from .base import HttpClient

logger = logging.getLogger("altsr.discovery.goplus")

GOPLUS_BASE = "https://api.gopluslabs.io/api/v1"

# Наш канонический chain → chain_id в GoPlus. Нет в таблице → сеть не поддержана.
CHAIN_TO_GOPLUS_ID = {
    "ethereum": "1",
    "eth": "1",
    "bsc": "56",
    "base": "8453",
    "polygon": "137",
    "polygon_pos": "137",
    "arbitrum": "42161",
    "optimism": "10",
    "avalanche": "43114",
}


def is_evm_chain(chain: str | None) -> bool:
    """Поддерживается ли сеть GoPlus token_security (EVM). Solana и прочие → False."""
    return (chain or "").strip().lower() in CHAIN_TO_GOPLUS_ID


@dataclass
class TokenSecurity:
    is_honeypot: bool
    cannot_sell_all: bool
    buy_tax: float | None
    sell_tax: float | None
    is_open_source: bool | None
    # Доля ликвидности, которая залочена ИЛИ сожжена (0..1). None, если нет lp_holders.
    # Низкое значение = LP можно выдернуть → классический "мягкий" раг (слив ликвидности).
    lp_locked_pct: float | None = None
    raw: dict = field(default_factory=dict)


# key "{gid}:{addr}" → (monotonic_ts, TokenSecurity|None). None кэшируем тоже
# (отрицательный результат / fail-open), чтобы не долбить API по одному токену.
_cache: dict[str, tuple[float, "TokenSecurity | None"]] = {}


def _to_float(v) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _is_true(v) -> bool:
    return str(v) == "1"


_BURN_ADDRS = {
    "0x000000000000000000000000000000000000dead",
    "0x0000000000000000000000000000000000000000",
}


def _lp_locked_pct(lp_holders) -> float | None:
    """Доля LP, которая залочена ИЛИ сожжена (0..1). None, если список пуст/нет.
    GoPlus помечает заблокированные (и нулевой адрес) is_locked=1; жжёные адреса
    учитываем и по адресу — на случай, если is_locked не проставлен."""
    if not isinstance(lp_holders, list) or not lp_holders:
        return None
    total = 0.0
    for h in lp_holders:
        if not isinstance(h, dict):
            continue
        pct = _to_float(h.get("percent")) or 0.0
        addr = (h.get("address") or "").strip().lower()
        if _is_true(h.get("is_locked")) or addr in _BURN_ADDRS:
            total += pct
    return total


async def fetch_token_security(
    http: HttpClient, chain: str | None, address: str | None, *, ttl: float = 1800.0
) -> TokenSecurity | None:
    """Безопасность токена по GoPlus. None → сеть не поддержана ИЛИ API недоступен
    (fail-open: вызывающий не блокирует). Результаты кэшируются на ttl секунд."""
    gid = CHAIN_TO_GOPLUS_ID.get((chain or "").strip().lower())
    if not gid:
        return None
    addr = (address or "").strip().lower()
    if not addr:
        return None
    key = f"{gid}:{addr}"
    now = time.monotonic()
    hit = _cache.get(key)
    if hit and now - hit[0] < ttl:
        return hit[1]

    url = f"{GOPLUS_BASE}/token_security/{gid}?contract_addresses={addr}"
    sec: TokenSecurity | None = None
    try:
        payload = await http.get_json(url)
        if isinstance(payload, dict) and str(payload.get("code")) == "1":
            res = ((payload.get("result") or {}).get(addr)) or {}
            if res:
                osrc = res.get("is_open_source")
                sec = TokenSecurity(
                    is_honeypot=_is_true(res.get("is_honeypot")),
                    cannot_sell_all=_is_true(res.get("cannot_sell_all")),
                    buy_tax=_to_float(res.get("buy_tax")),
                    sell_tax=_to_float(res.get("sell_tax")),
                    is_open_source=(_is_true(osrc) if osrc not in (None, "") else None),
                    lp_locked_pct=_lp_locked_pct(res.get("lp_holders")),
                    raw=res,
                )
    except Exception as exc:  # noqa: BLE001
        logger.debug("goplus %s:%s не получен: %s", gid, addr, exc)
        sec = None

    _cache[key] = (now, sec)
    return sec


def rug_reason(
    sec: "TokenSecurity | None",
    *,
    max_buy_tax: float,
    max_sell_tax: float,
    min_lp_locked: float = 0.0,
) -> str | None:
    """Причина блокировки токена как раг, или None если чисто / данных нет (fail-open)."""
    if sec is None:
        return None
    if sec.is_honeypot:
        return "honeypot"
    if sec.cannot_sell_all:
        return "cannot_sell_all"
    if sec.sell_tax is not None and sec.sell_tax > max_sell_tax:
        return f"sell_tax {sec.sell_tax * 100:.0f}%"
    if sec.buy_tax is not None and sec.buy_tax > max_buy_tax:
        return f"buy_tax {sec.buy_tax * 100:.0f}%"
    # Незалоченная ликвидность = её можно выдернуть → "мягкий" раг. Блокируем, только
    # когда порог включён (>0) И у нас есть данные по LP (fail-open при их отсутствии).
    if (
        min_lp_locked > 0.0
        and sec.lp_locked_pct is not None
        and sec.lp_locked_pct < min_lp_locked
    ):
        return f"LP залочено {sec.lp_locked_pct * 100:.0f}% < {min_lp_locked * 100:.0f}%"
    return None
