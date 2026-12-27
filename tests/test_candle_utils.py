import pandas as pd
import pytest

from app.candle_utils import (
    get_candle_close_time,
    filter_closed_candles
)


@pytest.mark.parametrize(
    "candle_date, timeframe, expected",
    [
        ("2026-12-21", "1D", "2026-12-21 18:15"),
        ("2026-12-21", "1W", "2026-12-25 18:15"),
        ("2026-12-01", "1M", "2026-12-31 18:15"),

        # Week ending with an official holiday
        ("2026-04-20", "1W", "2026-04-24 18:15"),
        ("2026-04-27", "1W", "2026-04-30 18:15"),

        # Month ending on a weekend
        ("2026-01-01", "1M", "2026-01-30 18:15"),
    ]
)
def test_get_candle_close_time(
    candle_date,
    timeframe,
    expected
):
    result = get_candle_close_time(
        pd.Timestamp(candle_date),
        timeframe
    )

    expected_time = pd.Timestamp(
        expected,
        tz="Europe/Istanbul"
    )

    assert result == expected_time

@pytest.mark.parametrize(
    "current_time, expected_count",
    [
        ("2026-12-25 14:00", 2),
        ("2026-12-25 18:00", 2),
        ("2026-12-25 18:14:59", 2),
        ("2026-12-25 18:15", 3),
        ("2026-12-25 22:00", 3),
        ("2026-12-27 12:00", 3),
    ]
)
def test_filter_daily_candles(
    current_time,
    expected_count
):
    data = pd.DataFrame(
        {"Close": [100.0, 105.0, 110.0]},
        index=pd.to_datetime([
            "2026-12-23",
            "2026-12-24",
            "2026-12-25"
        ])
    )

    now = pd.Timestamp(
        current_time,
        tz="Europe/Istanbul"
    )

    result = filter_closed_candles(
        data,
        "1D",
        now=now
    )

    assert len(result) == expected_count


@pytest.mark.parametrize(
    "timeframe, dates, current_time, expected_count",
    [
        (
            "1W",
            ["2026-12-14", "2026-12-21"],
            "2026-12-23 20:00",
            1
        ),
        (
            "1W",
            ["2026-12-14", "2026-12-21"],
            "2026-12-25 18:15",
            2
        ),
        (
            "1M",
            ["2026-11-01", "2026-12-01"],
            "2026-12-27 22:00",
            1
        ),
        (
            "1M",
            ["2026-11-01", "2026-12-01"],
            "2026-12-31 18:15",
            2
        ),
    ]
)
def test_higher_timeframe_filtering(
    timeframe,
    dates,
    current_time,
    expected_count
):
    data = pd.DataFrame(
        {"Close": [100.0, 110.0]},
        index=pd.to_datetime(dates)
    )

    now = pd.Timestamp(
        current_time,
        tz="Europe/Istanbul"
    )

    result = filter_closed_candles(
        data,
        timeframe,
        now=now
    )

    assert len(result) == expected_count


def test_empty_dataframe():
    data = pd.DataFrame()

    result = filter_closed_candles(data, "1D")

    assert result.empty


def test_all_candles_open():
    data = pd.DataFrame(
        {"Close": [100.0]},
        index=pd.to_datetime(["2026-12-25"])
    )

    now = pd.Timestamp(
        "2026-12-25 14:00",
        tz="Europe/Istanbul"
    )

    result = filter_closed_candles(
        data,
        "1D",
        now=now
    )

    assert result.empty


def test_invalid_timeframe():
    with pytest.raises(ValueError):
        get_candle_close_time(
            pd.Timestamp("2026-12-25"),
            "INVALID"
        )


def test_timezone_naive_current_time():
    data = pd.DataFrame(
        {"Close": [100.0]},
        index=pd.to_datetime(["2026-12-25"])
    )

    with pytest.raises(ValueError):
        filter_closed_candles(
            data,
            "1D",
            now=pd.Timestamp("2026-12-25 20:00")
        )