import pandas as pd
import pytest

from app.candle_utils import (
    get_candle_close_time,
    filter_closed_candles,
    is_candle_closed,
    get_open_candle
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

@pytest.mark.parametrize(
    "current_time, expected_count",
    [
        ("2026-12-25 10:15", 1),
        ("2026-12-25 13:00", 1),
        ("2026-12-25 17:59:59", 1),
        ("2026-12-25 18:00", 0),
        ("2026-12-25 18:10", 0),
        ("2026-12-25 18:15", 0),
        ("2026-12-25 18:30", 0),
    ]
)
def test_get_open_candle(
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

    result = get_open_candle(
        data,
        "1D",
        now=now
    )

    assert len(result) == expected_count

    if expected_count == 1:
        pd.testing.assert_frame_equal(
            result,
            data.iloc[-1:]
        )
    else:
        pd.testing.assert_frame_equal(
            result,
            data.iloc[:0]
        )


def test_get_open_candle_empty_dataframe():
    data = pd.DataFrame()

    result = get_open_candle(data, "1D")

    assert result.empty


def test_get_open_candle_weekly():
    data = pd.DataFrame(
        {"Close": [100.0, 110.0]},
        index=pd.to_datetime([
            "2026-12-14",
            "2026-12-21"
        ])
    )

    now = pd.Timestamp(
        "2026-12-23 13:00",
        tz="Europe/Istanbul"
    )

    result = get_open_candle(
        data,
        "1W",
        now=now
    )

    pd.testing.assert_frame_equal(
        result,
        data.iloc[-1:]
    )


def test_get_open_candle_does_not_modify_original():
    data = pd.DataFrame(
        {"Close": [100.0, 110.0]},
        index=pd.to_datetime([
            "2026-12-24",
            "2026-12-25"
        ])
    )

    original_data = data.copy(deep=True)

    now = pd.Timestamp(
        "2026-12-25 13:00",
        tz="Europe/Istanbul"
    )

    result = get_open_candle(
        data,
        "1D",
        now=now
    )

    result.iloc[0, 0] = 999.0

    pd.testing.assert_frame_equal(
        data,
        original_data
    )


@pytest.mark.parametrize(
    "current_time, expected_closed, expected_open",
    [
        ("2026-12-25 10:15", 2, 1),
        ("2026-12-25 13:00", 2, 1),
        ("2026-12-25 17:59:59", 2, 1),
        ("2026-12-25 18:00", 2, 0),
        ("2026-12-25 18:10", 2, 0),
        ("2026-12-25 18:14:59", 2, 0),
        ("2026-12-25 18:15", 3, 0),
        ("2026-12-25 18:30", 3, 0),
        ("2026-12-27 12:00", 3, 0),
    ]
)
def test_candle_management_integration(
    current_time,
    expected_closed,
    expected_open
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

    closed_candles = filter_closed_candles(
        data,
        "1D",
        now=now
    )

    open_candle = get_open_candle(
        data,
        "1D",
        now=now
    )

    assert len(closed_candles) == expected_closed
    assert len(open_candle) == expected_open

    assert closed_candles.index.intersection(
        open_candle.index
    ).empty


@pytest.mark.parametrize(
    "current_time, expected_closed, expected_open",
    [
        ("2026-12-21 10:15", 1, 1),
        ("2026-12-23 13:00", 1, 1),
        ("2026-12-24 18:30", 1, 1),
        ("2026-12-25 13:00", 1, 1),
        ("2026-12-25 18:00", 1, 0),
        ("2026-12-25 18:14:59", 1, 0),
        ("2026-12-25 18:15", 2, 0),
        ("2026-12-27 12:00", 2, 0),
    ]
)
def test_weekly_candle_management_integration(
    current_time,
    expected_closed,
    expected_open
):
    data = pd.DataFrame(
        {"Close": [100.0, 110.0]},
        index=pd.to_datetime([
            "2026-12-14",
            "2026-12-21"
        ])
    )

    now = pd.Timestamp(
        current_time,
        tz="Europe/Istanbul"
    )

    closed_candles = filter_closed_candles(
        data,
        "1W",
        now=now
    )

    open_candle = get_open_candle(
        data,
        "1W",
        now=now
    )

    assert len(closed_candles) == expected_closed
    assert len(open_candle) == expected_open

    assert closed_candles.index.intersection(
        open_candle.index
    ).empty