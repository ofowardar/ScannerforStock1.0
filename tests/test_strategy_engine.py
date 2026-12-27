import pandas as pd
import pytest
from datetime import datetime


from app.strategy_engine import recheck_early_signal
from app.strategy_engine import (
    detect_crossover,
    check_weekly_wma_crossover,
    check_daily_ema_crossover
)
from app.models import Signal,SignalStatus


@pytest.mark.parametrize(
    "series_a, series_b, expected",
    [
        ([10, 15], [12, 12], True),
        ([15, 18], [12, 12], False),
        ([15, 10], [12, 12], False),
        ([12, 15], [12, 12], True),
        ([10, 12], [12, 12], False),
        ([10], [12], False),
        ([float("nan"), 15], [12, 12], False),
    ]
)
def test_detect_crossover(series_a, series_b, expected):

    result = detect_crossover(
        pd.Series(series_a),
        pd.Series(series_b)
    )

    assert result is expected


def test_weekly_wma_crossover():

    data = pd.DataFrame(
        {"Close": [100.0] * 20 + [120.0]},
        index=pd.date_range(
            "2026-01-05",
            periods=21,
            freq="W-MON"
        )
    )

    signal = check_weekly_wma_crossover(
        "TEST.IS", data
    )

    assert isinstance(signal, Signal)
    assert signal.symbol == "TEST.IS"
    assert signal.strategy == "WMA_20_CROSSOVER"
    assert signal.timeframe == "1W"
    assert signal.price == 120.0
    assert signal.candle_date == data.index[-1].to_pydatetime()


def test_daily_ema_crossover():

    data = pd.DataFrame(
        {"Close": [100.0] * 30 + [120.0]},
        index=pd.date_range(
            "2026-01-01",
            periods=31,
            freq="B"
        )
    )

    signal = check_daily_ema_crossover(
        "TEST.IS", data
    )

    assert isinstance(signal, Signal)
    assert signal.symbol == "TEST.IS"
    assert signal.strategy == "EMA_5_21_CROSSOVER"
    assert signal.timeframe == "1D"
    assert signal.price == 120.0
    assert signal.candle_date == data.index[-1].to_pydatetime()


@pytest.mark.parametrize(
    "strategy",
    [
        check_weekly_wma_crossover,
        check_daily_ema_crossover
    ]
)
def test_no_crossover(strategy):

    data = pd.DataFrame(
        {"Close": [100.0] * 50},
        index=pd.date_range(
            "2026-01-01",
            periods=50
        )
    )

    assert strategy("TEST.IS", data) is None


from app.models import SignalStatus


@pytest.mark.parametrize(
    "strategy_function",
    [
        check_daily_ema_crossover,
        check_weekly_wma_crossover,
    ]
)
@pytest.mark.parametrize(
    "status",
    [
        SignalStatus.EARLY,
        SignalStatus.CONFIRMED,
    ]
)
def test_strategy_signal_status(
    strategy_function,
    status
):
    data = pd.DataFrame(
        {"Close": [100.0] * 30 + [110.0]},
        index=pd.date_range(
            "2026-01-01",
            periods=31
        )
    )

    signal = strategy_function(
        "THYAO",
        data,
        signal_status=status
    )

    assert signal is not None
    assert signal.signal_status == status
    assert signal.price == 110.0
    assert signal.candle_date == data.index[-1].to_pydatetime()


@pytest.mark.parametrize(
    "strategy_function",
    [
        check_daily_ema_crossover,
        check_weekly_wma_crossover,
    ]
)
def test_strategy_empty_dataframe(strategy_function):
    data = pd.DataFrame()

    signal = strategy_function("THYAO", data)

    assert signal is None


@pytest.mark.parametrize(
    "strategy, timeframe, frequency",
    [
        ("EMA_5_21_CROSSOVER", "1D", "B"),
        ("WMA_20_CROSSOVER", "1W", "W-MON")
    ]
)
@pytest.mark.parametrize(
    "target_price, expected_status",
    [
        (120.0, SignalStatus.CONFIRMED),
        (100.0, SignalStatus.INVALIDATED)
    ]
)
def test_recheck_early_signal(
    strategy,
    timeframe,
    frequency,
    target_price,
    expected_status
):
    data = pd.DataFrame(
        {
            "Close": (
                [100.0] * 30
                + [target_price]
                + [150.0]
            )
        },
        index=pd.date_range(
            "2025-01-01",
            periods=32,
            freq=frequency
        )
    )

    target_date = data.index[-2].to_pydatetime()

    early_signal = Signal(
        symbol="THYAO.IS",
        strategy=strategy,
        timeframe=timeframe,
        price=120.0,
        candle_date=target_date,
        signal_status=SignalStatus.EARLY
    )

    result = recheck_early_signal(
        early_signal,
        data
    )

    assert result is not None
    assert result.signal_status == expected_status
    assert result.price == pytest.approx(target_price)
    assert result.candle_date == target_date

    # Original signal must remain unchanged
    assert early_signal.signal_status == SignalStatus.EARLY
    assert early_signal.price == 120.0

def test_recheck_early_signal_missing_candle():

    data = pd.DataFrame(
        {"Close": [100.0] * 30},
        index=pd.date_range(
            "2026-10-01",
            periods=30,
            freq="B"
        )
    )

    early_signal = Signal(
        symbol="THYAO.IS",
        strategy="EMA_5_21_CROSSOVER",
        timeframe="1D",
        price=120.0,
        candle_date=datetime(2026, 12, 25),
        signal_status=SignalStatus.EARLY
    )

    result = recheck_early_signal(
        early_signal,
        data
    )

    assert result is None


def test_recheck_early_signal_insufficient_data():

    data = pd.DataFrame(
        {"Close": [100.0, 110.0]},
        index=pd.to_datetime([
            "2026-12-24",
            "2026-12-25"
        ])
    )

    early_signal = Signal(
        symbol="THYAO.IS",
        strategy="EMA_5_21_CROSSOVER",
        timeframe="1D",
        price=110.0,
        candle_date=datetime(2026, 12, 25),
        signal_status=SignalStatus.EARLY
    )

    assert recheck_early_signal(
        early_signal,
        data
    ) is None


def test_recheck_early_signal_empty_data():

    early_signal = Signal(
        symbol="THYAO.IS",
        strategy="WMA_20_CROSSOVER",
        timeframe="1W",
        price=120.0,
        candle_date=datetime(2026, 12, 21),
        signal_status=SignalStatus.EARLY
    )

    assert recheck_early_signal(
        early_signal,
        pd.DataFrame()
    ) is None

def test_recheck_early_signal_invalid_data():

    data = pd.DataFrame(
        {"Close": [100.0] * 30 + [float("nan")]},
        index=pd.date_range(
            "2026-10-01",
            periods=31,
            freq="B"
        )
    )

    early_signal = Signal(
        symbol="THYAO.IS",
        strategy="EMA_5_21_CROSSOVER",
        timeframe="1D",
        price=120.0,
        candle_date=data.index[-1].to_pydatetime(),
        signal_status=SignalStatus.EARLY
    )

    assert recheck_early_signal(
        early_signal,
        data
    ) is None