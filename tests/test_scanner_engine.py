import pandas as pd
import pytest

from app import scanner_engine
from app.models import Signal


def create_market_data(
    periods: int = 60,
    freq: str = "B"
) -> pd.DataFrame:
    """Create synthetic market data with an upward crossover."""

    prices = [100.0] * (periods - 1) + [120.0]

    return pd.DataFrame(
        {
            "Open": prices,
            "High": prices,
            "Low": prices,
            "Close": prices,
            "Volume": [1000] * periods
        },
        index=pd.date_range(
            end="2025-12-01",
            periods=periods,
            freq=freq
        )
    )

def test_scan_symbol_success(monkeypatch):

    calls = []

    def mock_fetch(symbol, period, interval):

        calls.append(interval)

        frequencies = {
            "1d": "B",
            "1wk": "W-MON",
            "1mo": "MS"
        }

        return create_market_data(
            freq=frequencies[interval]
        )

    monkeypatch.setattr(
        scanner_engine,
        "fetch_yfinance_data",
        mock_fetch
    )

    signals = scanner_engine.scan_symbol("TEST.IS")

    assert len(signals) == 2

    assert {s.strategy for s in signals} == {
        "EMA_5_21_CROSSOVER",
        "WMA_20_CROSSOVER"
    }

    for signal in signals:

        assert signal.rsi_daily is not None
        assert signal.rsi_weekly is not None
        assert signal.rsi_monthly is not None

        assert signal.macd_daily.histogram is not None
        assert signal.macd_weekly.histogram is not None
        assert signal.macd_monthly.histogram is not None

    assert calls == ["1d", "1wk", "1mo"]

def test_scan_symbol_daily_failure(monkeypatch):

    def mock_fetch(symbol, period, interval):

        if interval == "1d":
            raise ValueError("Daily data unavailable")

        frequencies = {
            "1wk": "W-MON",
            "1mo": "MS"
        }

        return create_market_data(
            freq=frequencies[interval]
        )

    monkeypatch.setattr(
        scanner_engine,
        "fetch_yfinance_data",
        mock_fetch
    )

    signals = scanner_engine.scan_symbol("TEST.IS")

    assert len(signals) == 1

    signal = signals[0]

    assert signal.strategy == "WMA_20_CROSSOVER"

    assert signal.rsi_daily is None
    assert signal.macd_daily.histogram is None

    assert signal.rsi_weekly is not None
    assert signal.macd_weekly.histogram is not None

def test_scan_symbol_monthly_failure(monkeypatch):

    def mock_fetch(symbol, period, interval):

        if interval == "1mo":
            raise ValueError("Monthly data unavailable")

        frequencies = {
            "1d": "B",
            "1wk": "W-MON"
        }

        return create_market_data(
            freq=frequencies[interval]
        )

    monkeypatch.setattr(
        scanner_engine,
        "fetch_yfinance_data",
        mock_fetch
    )

    signals = scanner_engine.scan_symbol("TEST.IS")

    assert len(signals) == 2

    for signal in signals:

        assert signal.rsi_monthly is None
        assert signal.macd_monthly.histogram is None

        assert signal.rsi_daily is not None
        assert signal.rsi_weekly is not None

def test_scan_symbol_all_data_failed(monkeypatch):

    def mock_fetch(symbol, period, interval):

        raise ValueError("Market data unavailable")

    monkeypatch.setattr(
        scanner_engine,
        "fetch_yfinance_data",
        mock_fetch
    )

    with pytest.raises(
        ValueError,
        match="No daily or weekly data available"
    ):
        scanner_engine.scan_symbol("TEST.IS")

def test_scan_symbol_no_signal(monkeypatch):

    calls = []

    def mock_fetch(symbol, period, interval):

        calls.append(interval)

        frequencies = {
            "1d": "B",
            "1wk": "W-MON"
        }

        data = create_market_data(
            freq=frequencies[interval]
        )

        data["Close"] = 100.0

        return data

    monkeypatch.setattr(
        scanner_engine,
        "fetch_yfinance_data",
        mock_fetch
    )

    signals = scanner_engine.scan_symbol("TEST.IS")

    assert signals == []

    assert calls == ["1d", "1wk"]

def test_scan_symbol_weekly_failure(monkeypatch):

    def mock_fetch(symbol, period, interval):

        if interval == "1wk":
            raise ValueError("Weekly data unavailable")

        frequencies = {
            "1d": "B",
            "1mo": "MS"
        }

        return create_market_data(
            freq=frequencies[interval]
        )

    monkeypatch.setattr(
        scanner_engine,
        "fetch_yfinance_data",
        mock_fetch
    )

    signals = scanner_engine.scan_symbol("TEST.IS")

    assert len(signals) == 1

    signal = signals[0]

    assert signal.strategy == "EMA_5_21_CROSSOVER"

    assert signal.rsi_weekly is None
    assert signal.macd_weekly.histogram is None

    assert signal.rsi_daily is not None
    assert signal.macd_daily.histogram is not None

def test_scan_index_skips_failed_symbols(monkeypatch):

    symbols = [
        "TEST1.IS",
        "INVALID.IS",
        "TEST2.IS"
    ]

    scanned_symbols = []

    def mock_get_index_symbols(index):
        return symbols

    def mock_scan_symbol(symbol):

        scanned_symbols.append(symbol)

        if symbol == "INVALID.IS":
            raise ValueError("Market data unavailable")

        return [
            Signal(
                symbol=symbol,
                strategy="EMA_5_21_CROSSOVER",
                timeframe="1D",
                price=120.0,
                candle_date=pd.Timestamp(
                    "2025-12-01"
                ).to_pydatetime()
            )
        ]

    monkeypatch.setattr(
        scanner_engine,
        "get_index_symbols",
        mock_get_index_symbols
    )

    monkeypatch.setattr(
        scanner_engine,
        "scan_symbol",
        mock_scan_symbol
    )

    signals = scanner_engine.scan_index("XU030")

    assert len(signals) == 2

    assert [s.symbol for s in signals] == [
        "TEST1.IS",
        "TEST2.IS"
    ]

    assert scanned_symbols == symbols