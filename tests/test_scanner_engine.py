import pandas as pd
import pytest
from datetime import datetime

from app import scanner_engine
from app.models import Signal, SignalStatus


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


@pytest.mark.parametrize(
    "current_time, expected_status",
    [
        ("2026-12-25 10:15", SignalStatus.EARLY),
        ("2026-12-25 13:00", SignalStatus.EARLY),
        ("2026-12-25 17:59:59", SignalStatus.EARLY),
        ("2026-12-25 18:00", None),
        ("2026-12-25 18:10", None),
        ("2026-12-25 18:14:59", None),
        ("2026-12-25 18:15", SignalStatus.CONFIRMED),
        ("2026-12-25 18:30", SignalStatus.CONFIRMED),
    ]
)
def test_scan_symbol_intrabar_status(
    monkeypatch,
    current_time,
    expected_status
):
    calls = []

    def mock_fetch(symbol, period, interval):

        calls.append(interval)

        frequencies = {
            "1d": "B",
            "1wk": "W-MON",
            "1mo": "MS"
        }

        end_dates = {
            "1d": "2026-12-25",
            "1wk": "2026-12-21",
            "1mo": "2026-12-01"
        }

        data = create_market_data(
            freq=frequencies[interval]
        )

        data.index = pd.date_range(
            end=end_dates[interval],
            periods=len(data),
            freq=frequencies[interval]
        )

        return data

    monkeypatch.setattr(
        scanner_engine,
        "fetch_yfinance_data",
        mock_fetch
    )

    now = pd.Timestamp(
        current_time,
        tz="Europe/Istanbul"
    )

    signals = scanner_engine.scan_symbol(
        "TEST.IS",
        now=now
    )

    if expected_status is None:

        assert signals == []
        assert calls == ["1d", "1wk"]

    else:

        assert len(signals) == 2

        assert {
            signal.strategy for signal in signals
        } == {
            "EMA_5_21_CROSSOVER",
            "WMA_20_CROSSOVER"
        }

        for signal in signals:

            assert signal.signal_status == expected_status
            assert signal.rsi_daily is not None
            assert signal.rsi_weekly is not None
            assert signal.macd_daily.histogram is not None
            assert signal.macd_weekly.histogram is not None

        assert calls == ["1d", "1wk", "1mo"]


def test_scan_symbol_preserves_previous_closed_signal(
    monkeypatch
):
    def mock_fetch(symbol, period, interval):

        if interval == "1d":

            data = create_market_data(freq="B")

            data.index = pd.date_range(
                end="2026-12-25",
                periods=len(data),
                freq="B"
            )

            open_candle = data.iloc[[-1]].copy()

            open_candle.index = pd.to_datetime([
                "2026-12-28"
            ])

            return pd.concat([data, open_candle])

        frequencies = {
            "1wk": "W-MON",
            "1mo": "MS"
        }

        end_dates = {
            "1wk": "2026-12-28",
            "1mo": "2026-12-01"
        }

        data = create_market_data(
            freq=frequencies[interval]
        )

        data.index = pd.date_range(
            end=end_dates[interval],
            periods=len(data),
            freq=frequencies[interval]
        )

        # Prevent a crossover in the other timeframes
        data["Close"] = 100.0

        return data

    monkeypatch.setattr(
        scanner_engine,
        "fetch_yfinance_data",
        mock_fetch
    )

    now = pd.Timestamp(
        "2026-12-28 13:00",
        tz="Europe/Istanbul"
    )

    signals = scanner_engine.scan_symbol(
        "TEST.IS",
        now=now
    )

    assert len(signals) == 1

    signal = signals[0]

    assert signal.strategy == "EMA_5_21_CROSSOVER"
    assert signal.signal_status == SignalStatus.CONFIRMED
    assert signal.candle_date == pd.Timestamp(
        "2026-12-25"
    ).to_pydatetime()

@pytest.mark.parametrize(
    "target_price, current_time, missing_target, expected_status",
    [
        (
            120.0,
            "2026-12-29 18:30",
            False,
            SignalStatus.CONFIRMED
        ),
        (
            100.0,
            "2026-12-29 18:30",
            False,
            SignalStatus.INVALIDATED
        ),
        (
            120.0,
            "2026-12-25 18:10",
            False,
            None
        ),
        (
            120.0,
            "2026-12-29 18:30",
            True,
            None
        )
    ]
)
def test_scan_symbol_rechecks_pending_signal(
    monkeypatch,
    target_price,
    current_time,
    missing_target,
    expected_status
):
    calls = []

    def mock_fetch(symbol, period, interval):

        calls.append(interval)

        frequencies = {
            "1d": "B",
            "1wk": "W-MON",
            "1mo": "MS"
        }

        end_dates = {
            "1d": "2026-12-25",
            "1wk": "2026-12-21",
            "1mo": "2026-12-01"
        }

        data = create_market_data(
            freq=frequencies[interval]
        )

        data.index = pd.date_range(
            end=end_dates[interval],
            periods=len(data),
            freq=frequencies[interval]
        )

        data["Close"] = 100.0

        if interval == "1d":

            data.loc[
                pd.Timestamp("2026-12-25"),
                "Close"
            ] = target_price

            if pd.Timestamp(current_time).date() > datetime(
                2026, 12, 25
            ).date():

                next_candle = data.iloc[[-1]].copy()

                next_candle.index = pd.to_datetime([
                    "2026-12-28"
                ])

                next_candle["Close"] = 150.0

                data = pd.concat([
                    data,
                    next_candle
                ])

            if missing_target:

                data = data.drop(
                    pd.Timestamp("2026-12-25")
                )

        return data

    monkeypatch.setattr(
        scanner_engine,
        "fetch_yfinance_data",
        mock_fetch
    )

    pending_signal = Signal(
        symbol="TEST.IS",
        strategy="EMA_5_21_CROSSOVER",
        timeframe="1D",
        price=120.0,
        candle_date=datetime(2026, 12, 25),
        signal_status=SignalStatus.EARLY
    )

    now = pd.Timestamp(
        current_time,
        tz="Europe/Istanbul"
    )

    signals = scanner_engine.scan_symbol(
        "TEST.IS",
        now=now,
        pending_signals=[pending_signal]
    )

    matching_signals = [
        signal for signal in signals
        if signal.strategy == pending_signal.strategy
        and signal.candle_date == pending_signal.candle_date
        and signal.signal_status != SignalStatus.EARLY
    ]

    if expected_status is None:

        assert matching_signals == []

    else:

        assert len(matching_signals) == 1

        result = matching_signals[0]

        assert result.signal_status == expected_status
        assert result.price == pytest.approx(target_price)

    # Each timeframe must be requested at most once
    assert calls.count("1d") == 1
    assert calls.count("1wk") == 1
    assert calls.count("1mo") <= 1

def test_scan_index_includes_pending_symbols(
    monkeypatch
):
    scanned_symbols = []

    pending_signal = Signal(
        symbol="OLD.IS",
        strategy="EMA_5_21_CROSSOVER",
        timeframe="1D",
        price=120.0,
        candle_date=datetime(2026, 12, 25),
        signal_status=SignalStatus.EARLY
    )

    def mock_get_index_symbols(index):
        return ["TEST.IS"]

    def mock_scan_symbol(
        symbol,
        pending_signals=None
    ):

        scanned_symbols.append(symbol)

        if symbol == "OLD.IS":
            assert pending_signals == [pending_signal]
        else:
            assert pending_signals is None

        return []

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

    scanner_engine.scan_index(
        "XU030",
        pending_signals=[pending_signal]
    )

    assert scanned_symbols == [
        "TEST.IS",
        "OLD.IS"
    ]