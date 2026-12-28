import exchange_calendars as xcals
import pandas as pd


calendar = xcals.get_calendar("XIST")

CLOSE_BUFFER_MINUTES = 15
TIMEZONE = "Europe/Istanbul"


def get_scheduled_close_time(
    candle_date: pd.Timestamp,
    timeframe: str
) -> pd.Timestamp:
    """Return the expected candle close time in UTC."""

    candle_date = pd.Timestamp(candle_date)

    if candle_date.tzinfo is not None:

        candle_date = (
            candle_date
            .tz_convert(TIMEZONE)
            .tz_localize(None)
        )

    candle_date = candle_date.normalize()

    if timeframe == "1D":

        start_date = candle_date
        end_date = candle_date

    elif timeframe == "1W":

        start_date = candle_date - pd.Timedelta(
            days=candle_date.weekday()
        )

        end_date = start_date + pd.Timedelta(days=6)

    elif timeframe == "1M":

        start_date = candle_date.replace(day=1)

        end_date = start_date + pd.offsets.MonthEnd(0)

    else:

        raise ValueError(
            f"Unsupported timeframe: {timeframe}"
        )

    sessions = calendar.sessions_in_range(
        start_date,
        end_date
    )

    if len(sessions) == 0:

        raise ValueError(
            f"No trading sessions found for {candle_date}"
        )

    last_session = sessions[-1]

    return calendar.session_close(last_session)


def get_candle_close_time(
    candle_date: pd.Timestamp,
    timeframe: str
) -> pd.Timestamp:
    """Return close time including the confirmation buffer."""

    close_time = get_scheduled_close_time(
        candle_date,
        timeframe
    )

    return close_time + pd.Timedelta(
        minutes=CLOSE_BUFFER_MINUTES
    )


def filter_closed_candles(
    data: pd.DataFrame,
    timeframe: str,
    now: pd.Timestamp | None = None
) -> pd.DataFrame:
    """Return only closed candles."""

    if now is None:

        now = pd.Timestamp.now(tz="UTC")

    else:

        now = pd.Timestamp(now)

    if now.tzinfo is None:

        raise ValueError(
            "Current time must be timezone-aware."
        )

    now = now.tz_convert("UTC")

    if data.empty:
        return data.copy()

    for i in range(len(data) - 1, -1, -1):

        candle_date = data.index[i]

        close_time = get_candle_close_time(
            candle_date,
            timeframe
        )

        if now >= close_time:

            return data.iloc[:i + 1].copy()

    return data.iloc[:0].copy()


def is_candle_closed(
    candle_date: pd.Timestamp,
    timeframe: str,
    now: pd.Timestamp | None = None
) -> bool:
    """Return whether the scheduled close time has passed."""

    if now is None:

        now = pd.Timestamp.now(tz="UTC")

    else:

        now = pd.Timestamp(now)

    if now.tzinfo is None:

        raise ValueError(
            "Current time must be timezone-aware."
        )

    now = now.tz_convert("UTC")

    close_time = get_scheduled_close_time(
        candle_date,
        timeframe
    )

    return now >= close_time


def get_open_candle(
    data: pd.DataFrame,
    timeframe: str,
    now: pd.Timestamp | None = None
) -> pd.DataFrame:
    """Return the latest candle if it is still open."""

    if data.empty:
        return data.copy()

    candle_date = data.index[-1]

    if is_candle_closed(
        candle_date,
        timeframe,
        now=now
    ):

        return data.iloc[:0].copy()

    return data.iloc[-1:].copy()


# =====================================================
# CANDLE FRESHNESS AND CONTINUITY
# =====================================================


def get_period_keys(
    index: pd.DatetimeIndex,
    timeframe: str
) -> pd.DatetimeIndex:
    """Normalize candle timestamps to period start dates."""

    index = pd.DatetimeIndex(index)

    if index.tz is not None:

        index = (
            index
            .tz_convert(TIMEZONE)
            .tz_localize(None)
        )

    index = index.normalize()

    if timeframe == "1D":

        return index

    if timeframe == "1W":

        return index.to_period(
            "W-SUN"
        ).start_time

    if timeframe == "1M":

        return index.to_period(
            "M"
        ).start_time

    raise ValueError(
        f"Unsupported timeframe: {timeframe}"
    )


def get_expected_recent_periods(
    timeframe: str,
    required_periods: int,
    now: pd.Timestamp
) -> pd.DatetimeIndex:
    """Return the latest expected candle periods."""

    if required_periods < 1:

        raise ValueError(
            "Required periods must be at least one."
        )

    now = pd.Timestamp(now)

    if now.tzinfo is None:

        raise ValueError(
            "Current time must be timezone-aware."
        )

    now = now.tz_convert("UTC")

    today = pd.Timestamp(
        now.tz_convert(TIMEZONE).date()
    )

    sessions = pd.DatetimeIndex(
        calendar.sessions
    )

    session_dates = sessions

    if session_dates.tz is not None:

        session_dates = session_dates.tz_localize(
            None
        )

    if (
        today < session_dates[0]
        or today > session_dates[-1]
    ):

        raise ValueError(
            "Current date is outside calendar coverage."
        )

    stop = session_dates.searchsorted(
        today,
        side="right"
    )

    if stop == 0:

        return pd.DatetimeIndex([])

    # Today's session is expected only after opening.
    if now < calendar.session_open(
        sessions[stop - 1]
    ):

        stop -= 1

    available_dates = session_dates[:stop]

    period_keys = get_period_keys(
        available_dates,
        timeframe
    ).unique()

    return period_keys[-required_periods:]


def has_current_candle_sequence(
    data: pd.DataFrame,
    timeframe: str,
    now: pd.Timestamp,
    required_periods: int = 2
) -> bool:
    """Check freshness and continuity of recent candles."""

    if data.empty:
        return False

    if not isinstance(
        data.index,
        pd.DatetimeIndex
    ):

        return False

    if len(data) < required_periods:
        return False

    if data.index.has_duplicates:
        return False

    if not data.index.is_monotonic_increasing:
        return False

    actual_periods = get_period_keys(
        data.index,
        timeframe
    )

    if actual_periods.has_duplicates:
        return False

    expected_periods = get_expected_recent_periods(
        timeframe=timeframe,
        required_periods=required_periods,
        now=now
    )

    if len(expected_periods) != required_periods:
        return False

    return actual_periods[
        -required_periods:
    ].equals(expected_periods)