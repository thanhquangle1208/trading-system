"""Ánh xạ cứng ticker → mã sàn / CoinGecko (BABY1, CLANKER, …)."""

from __future__ import annotations

from datetime import datetime, timezone

from trading_system.data.public_prices import fetch_quotes
from trading_system.zones.reference import (
    load_ticker_overrides,
    parse_reference,
)
from tests.fakes import FakeHttp


def setup_function() -> None:
    load_ticker_overrides.cache_clear()


def test_baby_maps_to_bybit_baby1usdt() -> None:
    target = parse_reference("Bybit BABYUSDT", "BABY")
    assert target.venue == "bybit"
    assert target.symbol == "BABY1USDT"
    assert target.market == "spot"
    assert target.coingecko_id is None


def test_clanker_maps_to_coingecko_tokenbot_2() -> None:
    target = parse_reference("", "CLANKER")
    assert target.venue == "coingecko"
    assert target.coingecko_id == "tokenbot-2"
    assert target.label() == "coingecko tokenbot-2"


def test_special_bybit_tickers_keep_usdt_pair() -> None:
    expected = {
        "0G": "0GUSDT",
        "ZAMA": "ZAMAUSDT",
        "SENT": "SENTUSDT",
        "AZTEC": "AZTECUSDT",
        "BREV": "BREVUSDT",
        "PROVE": "PROVEUSDT",
    }
    for ticker, symbol in expected.items():
        target = parse_reference("", ticker)
        assert target.venue == "bybit", ticker
        assert target.symbol == symbol, ticker
        assert target.market == "spot", ticker


def test_clanker_fetch_uses_fixed_coingecko_id_without_search() -> None:
    now = datetime(2026, 11, 27, 1, 0, tzinfo=timezone.utc)
    target = parse_reference("", "CLANKER")
    http = FakeHttp(
        [
            (
                "GET",
                "api.coingecko.com/api/v3/simple/price",
                {"tokenbot-2": {"usd": 12.34}},
            ),
        ]
    )
    result = fetch_quotes(http, [target], now, need_daily=set(), sleep=lambda _s: None)
    assert result.quotes[target].price == 12.34
    assert result.quotes[target].source == "coingecko tokenbot-2"
    assert result.id_cache["CLANKER"] == "tokenbot-2"
    assert not any("/search" in call["url"] for call in http.calls)
    assert not any("binance" in call["url"] or "bybit" in call["url"] for call in http.calls)


def test_baby_fetch_uses_baby1_on_bybit() -> None:
    now = datetime(2026, 11, 27, 1, 0, tzinfo=timezone.utc)
    target = parse_reference("", "BABY")
    http = FakeHttp(
        [
            (
                "GET",
                "api.bybit.com/v5/market/tickers",
                {
                    "retCode": 0,
                    "result": {
                        "list": [
                            {"symbol": "BABYUSDT", "lastPrice": "0.01"},
                            {"symbol": "BABY1USDT", "lastPrice": "0.042"},
                        ]
                    },
                },
            ),
        ]
    )
    result = fetch_quotes(http, [target], now, need_daily=set(), sleep=lambda _s: None)
    assert result.quotes[target].price == 0.042
    assert result.quotes[target].source == "bybit spot BABY1USDT"
