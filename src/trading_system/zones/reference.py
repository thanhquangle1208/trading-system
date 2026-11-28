"""Đọc cột 'Chuỗi/sàn tham chiếu' + bảng overrides để chọn sàn và cặp."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from trading_system.settings import REPO_ROOT

_SYMBOL_RE = re.compile(r"\b([A-Z0-9]{2,20})(?:[/\-])?(USDT|USDC|BUSD|USD)\b")
_COINGECKO_ID_RE = re.compile(
    r"(?i)\bcoingecko\b[^A-Za-z0-9_-]*([a-z0-9]+(?:-[a-z0-9]+)*)"
)


@dataclass(frozen=True)
class PriceTarget:
    ticker: str
    venue: str | None
    symbol: str
    market: str  # spot | perp
    coingecko_id: str | None = None

    def label(self) -> str:
        if self.venue == "coingecko":
            return f"coingecko {self.coingecko_id or self.ticker}"
        where = self.venue or "mặc định"
        return f"{where} {self.market} {self.symbol}"


def parse_reference(text: str, ticker: str) -> PriceTarget:
    """Parse cột tham chiếu Notion, rồi áp overrides (nếu có)."""
    ticker = _clean_ticker(ticker)
    upper = (text or "").upper()
    venue: str | None = None
    coingecko_id: str | None = None
    market = "spot"

    cg = _COINGECKO_ID_RE.search(text or "")
    if cg:
        venue = "coingecko"
        coingecko_id = cg.group(1).lower()
    elif "BYBIT" in upper:
        venue = "bybit"
    elif "BINANCE" in upper:
        venue = "binance"
    elif "OKX" in upper or "OKEX" in upper:
        venue = "okx"

    if any(word in upper for word in ("PERP", "FUTURE", "HỢP ĐỒNG", "LINEAR", "SWAP")):
        market = "perp"

    match = _SYMBOL_RE.search(upper)
    if match:
        symbol = f"{match.group(1)}{match.group(2)}"
    elif ticker:
        symbol = f"{ticker}USDT"
    else:
        symbol = ""

    target = PriceTarget(
        ticker=ticker,
        venue=venue,
        symbol=symbol,
        market=market,
        coingecko_id=coingecko_id,
    )
    return apply_ticker_overrides(target)


def apply_ticker_overrides(target: PriceTarget) -> PriceTarget:
    """Ghi đè venue/symbol/coingecko_id từ configs/ticker_overrides.yaml."""
    row = load_ticker_overrides().get(target.ticker)
    if not row:
        return target
    venue = str(row.get("venue") or target.venue or "").strip().lower() or target.venue
    market = str(row.get("market") or target.market or "spot").strip().lower() or "spot"
    symbol = str(row.get("symbol") or target.symbol or "").strip().upper() or target.symbol
    cg = row.get("coingecko_id")
    coingecko_id = str(cg).strip().lower() if cg else target.coingecko_id
    if venue == "coingecko" and not symbol and target.ticker:
        symbol = f"{target.ticker}USDT"
    return PriceTarget(
        ticker=target.ticker,
        venue=venue,
        symbol=symbol,
        market=market if market in {"spot", "perp"} else "spot",
        coingecko_id=coingecko_id,
    )


@lru_cache(maxsize=1)
def load_ticker_overrides(path: str | None = None) -> dict[str, dict]:
    file_path = Path(path) if path else (REPO_ROOT / "configs" / "ticker_overrides.yaml")
    if not file_path.exists():
        return {}
    raw = yaml.safe_load(file_path.read_text(encoding="utf-8")) or {}
    tickers = raw.get("tickers") or {}
    if not isinstance(tickers, dict):
        return {}
    out: dict[str, dict] = {}
    for key, value in tickers.items():
        if not isinstance(value, dict):
            continue
        ticker = _clean_ticker(str(key))
        if ticker:
            out[ticker] = value
    return out


def _clean_ticker(raw: str) -> str:
    text = (raw or "").strip().upper().replace("$", "")
    if "/" in text:
        text = text.split("/", 1)[0]
    return re.sub(r"[^A-Z0-9]", "", text)
