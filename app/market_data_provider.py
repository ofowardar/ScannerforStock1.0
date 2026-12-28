import pandas as pd
import yfinance as yf

from app.candle_utils import (
    calendar,
    get_candle_close_time
)


TIMEZONE = "Europe/Istanbul"

OHLCV_COLUMNS = [
    "Open",
    "High",
    "Low",
    "Close",
    "Volume"
]

HIGHER_TIMEFRAMES = {
    "1wk": "1W",
    "1mo": "1M"
}


def validate_market_data(data: pd.DataFrame) -> bool:
    """Validate OHLCV market data."""

    if data is None or data.empty:
        return False

    if not set(OHLCV_COLUMNS).issubset(data.columns):
        return False

    if data[OHLCV_COLUMNS].isna().any().any():
        return False

    return True


def download_market_data(
    symbol: str,
    period: str,
    interval: str
) -> pd.DataFrame:

    return yf.download(
        tickers=symbol,
        period=period,
        interval=interval,
        auto_adjust=False,
        progress=False,
        multi_level_index=False
    )


def get_local_date_index(
    data: pd.DataFrame
) -> pd.DatetimeIndex:

    index = pd.DatetimeIndex(data.index)

    if index.tz is not None:

        index = (
            index
            .tz_convert(TIMEZONE)
            .tz_localize(None)
        )

    return index.normalize()


def get_period_start(
    candle_date: pd.Timestamp,
    timeframe: str
) -> pd.Timestamp:

    candle_date = pd.Timestamp(candle_date).normalize()

    if timeframe == "1W":

        return candle_date - pd.Timedelta(
            days=candle_date.weekday()
        )

    if timeframe == "1M":

        return candle_date.replace(day=1)

    raise ValueError(
        f"Unsupported aggregation timeframe: {timeframe}"
    )


def aggregate_daily_candles(
    daily_data: pd.DataFrame,
    candle_date: pd.Timestamp,
    timeframe: str,
    now: pd.Timestamp
) -> pd.Series:
    """Reconstruct an open weekly or monthly candle."""

    now = pd.Timestamp(now)

    if now.tzinfo is None:
        raise ValueError(
            "Current time must be timezone-aware."
        )

    local_now = now.tz_convert(TIMEZONE)

    today = pd.Timestamp(local_now.date())

    period_start = get_period_start(
        candle_date,
        timeframe
    )

    current_period_start = get_period_start(
        today,
        timeframe
    )

    if period_start != current_period_start:
        raise ValueError(
            "Candle does not belong to the current period."
        )

    if daily_data is None or daily_data.empty:
        raise ValueError("Daily data unavailable.")

    if not set(OHLCV_COLUMNS).issubset(
        daily_data.columns
    ):
        raise ValueError("Missing OHLCV columns.")

    daily_data = daily_data.copy()

    daily_data.index = get_local_date_index(
        daily_data
    )

    daily_data = daily_data.sort_index()

    if daily_data.index.has_duplicates:
        raise ValueError("Duplicate daily candles.")

    sessions = calendar.sessions_in_range(
        period_start,
        today
    )

    expected_dates = pd.DatetimeIndex([
        pd.Timestamp(session.date())
        for session in sessions
        if calendar.session_open(session) <= now
    ])

    if expected_dates.empty:
        raise ValueError(
            "No trading sessions have started."
        )

    period_data = daily_data.loc[
        (daily_data.index >= period_start)
        & (daily_data.index <= today)
    ]

    if not period_data.index.equals(expected_dates):
        raise ValueError(
            "Missing or unexpected daily trading sessions."
        )

    if not validate_market_data(period_data):
        raise ValueError(
            "Invalid daily candles for aggregation."
        )

    return pd.Series({
        "Open": float(
            period_data["Open"].iloc[0]
        ),
        "High": float(
            period_data["High"].max()
        ),
        "Low": float(
            period_data["Low"].min()
        ),
        "Close": float(
            period_data["Close"].iloc[-1]
        ),
        "Volume": period_data["Volume"].sum()
    })


def fetch_yfinance_data(
    symbol: str,
    period: str = "1y",
    interval: str = "1d",
    now: pd.Timestamp | None = None,
    daily_data: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Fetch and validate Yahoo Finance market data."""

    if now is None:
        now = pd.Timestamp.now(tz="UTC")
    else:
        now = pd.Timestamp(now)

    if now.tzinfo is None:
        raise ValueError(
            "Current time must be timezone-aware."
        )

    now = now.tz_convert("UTC")

    data = download_market_data(
        symbol,
        period,
        interval
    )

    if data is None or data.empty:
        raise ValueError(
            f"No market data for {symbol}"
        )

    if not set(OHLCV_COLUMNS).issubset(data.columns):
        raise ValueError(
            f"Missing OHLCV columns for {symbol}"
        )

    data = data[OHLCV_COLUMNS].copy()
    data = data.sort_index()

    if data.index.has_duplicates:
        raise ValueError(
            f"Duplicate candles for {symbol}"
        )

    if validate_market_data(data):
        return data

    timeframe = HIGHER_TIMEFRAMES.get(interval)

    if timeframe is None:
        raise ValueError(
            f"Invalid market data for {symbol}"
        )

    historical_data = data.iloc[:-1].copy()

    if (
        not historical_data.empty
        and not validate_market_data(historical_data)
    ):
        raise ValueError(
            f"Invalid historical market data for {symbol}"
        )

    candle_date = get_local_date_index(data)[-1]

    today = pd.Timestamp(
        now.tz_convert(TIMEZONE).date()
    )

    if (
        candle_date > today
        or get_period_start(candle_date, timeframe)
        != get_period_start(today, timeframe)
        or now >= get_candle_close_time(
            candle_date,
            timeframe
        )
    ):
        raise ValueError(
            f"Invalid closed or non-current candle for {symbol}"
        )

    try:

        # None means no daily snapshot was supplied.
        # An empty DataFrame means a previous request failed.
        if daily_data is None:

            daily_data = download_market_data(
                symbol,
                "3mo",
                "1d"
            )

        reconstructed_candle = aggregate_daily_candles(
            daily_data=daily_data,
            candle_date=candle_date,
            timeframe=timeframe,
            now=now
        )

        data.loc[
            data.index[-1],
            OHLCV_COLUMNS
        ] = reconstructed_candle[
            OHLCV_COLUMNS
        ].to_numpy()

        if not validate_market_data(data):
            raise ValueError(
                "Reconstructed data is invalid."
            )

    except Exception as exc:

        if not historical_data.empty:

            print(
                f"[FALLBACK FAILED] "
                f"{symbol} | {timeframe}: {exc}"
            )

            print(
                f"[DATA] {symbol} | {timeframe}: "
                f"Using closed candles only."
            )

            return historical_data

        raise ValueError(
            f"Unable to reconstruct candle for {symbol}"
        ) from exc

    print(
        f"[DATA REPAIRED] {symbol} | {timeframe}: "
        f"Open candle reconstructed from daily data."
    )

    return data