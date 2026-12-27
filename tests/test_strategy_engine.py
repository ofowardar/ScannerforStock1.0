import pandas as pd
import pytest

from app.strategy_engine import (
    detect_crossover,
    check_weekly_wma_crossover,
    check_daily_ema_crossover
)
from app.models import Signal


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