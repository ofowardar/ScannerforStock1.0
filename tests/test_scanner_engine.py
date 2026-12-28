import pandas as pd
import pytest

from datetime import datetime

from app import scanner_engine
from app.models import Signal, SignalStatus

from app.candle_utils import (
    calendar,
    has_current_candle_sequence
)


TEST_SCAN_TIME = pd.Timestamp(
    "2025-12-01 13:00",
    tz="Europe/Istanbul"
)


def create_market_data(
    periods: int = 60,
    freq: str = "B"
) -> pd.DataFrame:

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

    def mock_fetch(symbol, period, interval, **kwargs):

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

    signals = scanner_engine.scan_symbol(
        "TEST.IS",
        now=TEST_SCAN_TIME
    )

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

    def mock_fetch(symbol, period, interval, **kwargs):

        if interval == "1d":

            raise ValueError(
                "Daily data unavailable"
            )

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

    signals = scanner_engine.scan_symbol(
        "TEST.IS",
        now=TEST_SCAN_TIME
    )

    assert len(signals) == 1

    signal = signals[0]

    assert signal.strategy == "WMA_20_CROSSOVER"

    assert signal.rsi_daily is None
    assert signal.macd_daily.histogram is None

    assert signal.rsi_weekly is not None
    assert signal.macd_weekly.histogram is not None


def test_scan_symbol_monthly_failure(monkeypatch):

    def mock_fetch(symbol, period, interval, **kwargs):

        if interval == "1mo":

            raise ValueError(
                "Monthly data unavailable"
            )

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

    signals = scanner_engine.scan_symbol(
        "TEST.IS",
        now=TEST_SCAN_TIME
    )

    assert len(signals) == 2

    for signal in signals:

        assert signal.rsi_monthly is None
        assert signal.macd_monthly.histogram is None

        assert signal.rsi_daily is not None
        assert signal.rsi_weekly is not None


def test_scan_symbol_all_data_failed(monkeypatch):

    def mock_fetch(symbol, period, interval, **kwargs):

        raise ValueError(
            "Market data unavailable"
        )

    monkeypatch.setattr(
        scanner_engine,
        "fetch_yfinance_data",
        mock_fetch
    )

    with pytest.raises(
        ValueError,
        match="No daily or weekly data available"
    ):

        scanner_engine.scan_symbol(
            "TEST.IS",
            now=TEST_SCAN_TIME
        )


def test_scan_symbol_no_signal(monkeypatch):

    calls = []

    def mock_fetch(symbol, period, interval, **kwargs):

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

    signals = scanner_engine.scan_symbol(
        "TEST.IS",
        now=TEST_SCAN_TIME
    )

    assert signals == []
    assert calls == ["1d", "1wk"]


def test_scan_symbol_weekly_failure(monkeypatch):

    def mock_fetch(symbol, period, interval, **kwargs):

        if interval == "1wk":

            raise ValueError(
                "Weekly data unavailable"
            )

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

    signals = scanner_engine.scan_symbol(
        "TEST.IS",
        now=TEST_SCAN_TIME
    )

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

            raise ValueError(
                "Market data unavailable"
            )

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
        ("2026-12-25 18:30", SignalStatus.CONFIRMED)
    ]
)
def test_scan_symbol_intrabar_status(
    monkeypatch,
    current_time,
    expected_status
):

    calls = []

    def mock_fetch(symbol, period, interval, **kwargs):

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

    def mock_fetch(symbol, period, interval, **kwargs):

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

            return pd.concat([
                data,
                open_candle
            ])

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

    def mock_fetch(symbol, period, interval, **kwargs):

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

        assert result.price == pytest.approx(
            target_price
        )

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


# =====================================================
# MARKET DATA SNAPSHOT OPTIMIZATION TESTS
# =====================================================


def test_scan_symbol_reuses_daily_snapshot(monkeypatch):

    calls = []

    original_daily = create_market_data(freq="B")

    def mock_fetch(
        symbol,
        period,
        interval,
        now=None,
        daily_data=None
    ):

        calls.append({
            "interval": interval,
            "now": now,
            "daily_data": daily_data
        })

        if interval == "1d":

            return original_daily.copy()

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

    scanner_engine.scan_symbol(
        "TEST.IS",
        now=TEST_SCAN_TIME
    )

    assert [
        call["interval"]
        for call in calls
    ] == ["1d", "1wk", "1mo"]

    assert calls[0]["daily_data"] is None

    pd.testing.assert_frame_equal(
        calls[1]["daily_data"],
        original_daily
    )

    pd.testing.assert_frame_equal(
        calls[2]["daily_data"],
        original_daily
    )

    for call in calls:

        assert call["now"] == (
            TEST_SCAN_TIME.tz_convert("UTC")
        )


def test_daily_snapshot_preserved_during_close_buffer(
    monkeypatch
):

    daily_data = create_market_data(freq="B")

    daily_data.index = pd.date_range(
        end="2026-12-28",
        periods=len(daily_data),
        freq="B"
    )

    now = pd.Timestamp(
        "2026-12-28 18:10",
        tz="Europe/Istanbul"
    )

    def mock_fetch(**kwargs):

        return daily_data.copy()

    monkeypatch.setattr(
        scanner_engine,
        "fetch_yfinance_data",
        mock_fetch
    )

    closed, intrabar, snapshot = (
        scanner_engine.fetch_candle_snapshot(
            symbol="TEST.IS",
            period="1y",
            interval="1d",
            timeframe="1D",
            now=now
        )
    )

    assert intrabar.empty

    assert len(closed) == len(daily_data) - 1

    assert len(snapshot) == len(daily_data)

    assert snapshot.index[-1] == pd.Timestamp(
        "2026-12-28"
    )

    assert snapshot.iloc[-1]["Close"] == 120.0


def test_scan_symbol_no_redundant_downloads(
    monkeypatch
):

    from app import market_data_provider

    calls = []

    sessions = calendar.sessions_in_range(
        pd.Timestamp("2026-09-01"),
        pd.Timestamp("2026-12-28")
    )

    daily_dates = pd.DatetimeIndex([
        pd.Timestamp(session.date())
        for session in sessions
    ])

    daily = create_market_data(
        periods=len(daily_dates)
    )

    daily.index = daily_dates

    weekly = create_market_data(
        freq="W-MON"
    )

    weekly.index = pd.date_range(
        end="2026-12-28",
        periods=len(weekly),
        freq="W-MON"
    )

    weekly.loc[
        weekly.index[-1],
        "Close"
    ] = float("nan")

    monthly = create_market_data(
        freq="MS"
    )

    monthly.index = pd.date_range(
        end="2026-12-01",
        periods=len(monthly),
        freq="MS"
    )

    monthly.loc[
        monthly.index[-1],
        "Close"
    ] = float("nan")

    data_map = {
        "1d": daily,
        "1wk": weekly,
        "1mo": monthly
    }

    def mock_download(symbol, period, interval):

        calls.append(interval)

        return data_map[interval].copy()

    monkeypatch.setattr(
        market_data_provider,
        "download_market_data",
        mock_download
    )

    now = pd.Timestamp(
        "2026-12-28 13:00",
        tz="Europe/Istanbul"
    )

    signals = scanner_engine.scan_symbol(
        "TEST.IS",
        now=now
    )

    assert calls == ["1d", "1wk", "1mo"]

    weekly_signals = [
        signal for signal in signals
        if signal.strategy == "WMA_20_CROSSOVER"
    ]

    assert len(weekly_signals) == 1

    assert weekly_signals[0].signal_status == (
        SignalStatus.EARLY
    )

    assert weekly_signals[0].price == 120.0

    assert weekly_signals[0].macd_monthly is not None

    assert (
        weekly_signals[0].macd_monthly.histogram
        is not None
    )


# =====================================================
# CANDLE FRESHNESS AND CONTINUITY TESTS
# =====================================================


@pytest.mark.parametrize(
    "timeframe, dates, current_time, expected",
    [
        # Complete daily sequence.
        (
            "1D",
            [
                "2026-12-24",
                "2026-12-25",
                "2026-12-28"
            ],
            "2026-12-28 13:00",
            True
        ),

        # Missing current trading session.
        (
            "1D",
            [
                "2026-12-23",
                "2026-12-24",
                "2026-12-25"
            ],
            "2026-12-28 13:00",
            False
        ),

        # Missing intermediate trading session.
        (
            "1D",
            [
                "2026-12-23",
                "2026-12-24",
                "2026-12-28"
            ],
            "2026-12-28 13:00",
            False
        ),

        # Friday remains latest during weekend.
        (
            "1D",
            [
                "2026-12-23",
                "2026-12-24",
                "2026-12-25"
            ],
            "2026-12-27 13:00",
            True
        ),

        # Complete weekly sequence.
        (
            "1W",
            [
                "2026-12-14",
                "2026-12-21",
                "2026-12-28"
            ],
            "2026-12-28 13:00",
            True
        ),

        # Previous trading day before market opening.
        (
            "1D",
            [
                "2026-12-23",
                "2026-12-24",
                "2026-12-25"
            ],
            "2026-12-28 08:00",
            True
        )
    ]
)
def test_current_candle_sequence(
    timeframe,
    dates,
    current_time,
    expected
):

    data = pd.DataFrame(
        {"Close": [100.0] * len(dates)},
        index=pd.to_datetime(dates)
    )

    now = pd.Timestamp(
        current_time,
        tz="Europe/Istanbul"
    )

    result = has_current_candle_sequence(
        data=data,
        timeframe=timeframe,
        now=now,
        required_periods=3
    )

    assert result == expected


# =====================================================
# HISTORICAL SIGNAL INTEGRATION TESTS
# =====================================================


@pytest.mark.parametrize(
    "scenario, expected_valid",
    [
        ("valid", True),
        ("missing_latest", False),
        ("missing_intermediate", False),
        ("invalidated", False)
    ]
)
def test_evaluate_historical_signal(
    scenario,
    expected_valid
):

    sessions = calendar.sessions_in_range(
        pd.Timestamp("2026-10-01"),
        pd.Timestamp("2026-12-28")
    )

    dates = pd.DatetimeIndex([
        pd.Timestamp(session.date())
        for session in sessions
    ])

    prices = [100.0] * len(dates)

    # Crossover two trading candles ago.
    prices[-3] = 120.0
    prices[-2] = 122.0
    prices[-1] = 125.0

    data = pd.DataFrame(
        {
            "Open": prices,
            "High": prices,
            "Low": prices,
            "Close": prices,
            "Volume": [1000] * len(prices)
        },
        index=dates
    )

    now = pd.Timestamp(
        "2026-12-28 13:00",
        tz="Europe/Istanbul"
    )

    if scenario == "missing_latest":

        closed_data = data.iloc[:-1].copy()

        intrabar_data = pd.DataFrame()

    elif scenario == "missing_intermediate":

        data = data.drop(
            pd.Timestamp("2026-12-25")
        )

        closed_data = data.iloc[:-1].copy()

        intrabar_data = data.copy()

    elif scenario == "invalidated":

        data.loc[
            data.index[-1],
            "Close"
        ] = 80.0

        closed_data = data.iloc[:-1].copy()

        intrabar_data = data.copy()

    else:

        closed_data = data.iloc[:-1].copy()

        intrabar_data = data.copy()

    confirmed_signal, early_signal = (
        scanner_engine.evaluate_strategy(
            symbol="TEST.IS",
            strategy="EMA_5_21_CROSSOVER",
            closed_data=closed_data,
            intrabar_data=intrabar_data,
            now=now
        )
    )

    if expected_valid:

        assert confirmed_signal is not None

        assert confirmed_signal.signal_status == (
            SignalStatus.CONFIRMED
        )

        assert confirmed_signal.signal_age == 2

        assert confirmed_signal.price == 120.0

        assert confirmed_signal.current_price == 125.0

        assert confirmed_signal.is_valid is True

        assert confirmed_signal.candle_date == datetime(
            2026, 12, 24
        )

        assert (
            confirmed_signal.price_change_pct
            == pytest.approx(
                (125.0 - 120.0) / 120.0 * 100
            )
        )

    else:

        assert confirmed_signal is None

    assert early_signal is None