import exchange_calendars as xcals
import pandas as pd

calendar = xcals.get_calendar("XIST")

CLOSE_BUFFER_MINUTES = 15


def get_scheduled_close_time(
    candle_date: pd.Timestamp,
    timeframe: str
) -> pd.Timestamp:
    """Return the expected candle close time in UTC."""

    candle_date = pd.Timestamp(candle_date).normalize()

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

    close_time = calendar.session_close(last_session)

    return close_time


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
        raise ValueError("Current time must be timezone-aware.")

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

def get_candle_close_time(
    candle_date: pd.Timestamp,
    timeframe: str
) -> pd.Timestamp:
    """Return the candle close time including the confirmation buffer."""

    close_time = get_scheduled_close_time(
        candle_date,
        timeframe
    )

    return close_time + pd.Timedelta(
        minutes=CLOSE_BUFFER_MINUTES
    )

def is_candle_closed(
    candle_date: pd.Timestamp,
    timeframe: str,
    now: pd.Timestamp | None = None
) -> bool:
    """Return whether the scheduled candle close time has passed."""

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