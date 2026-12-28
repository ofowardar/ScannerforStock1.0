import pandas as pd

from dataclasses import replace
from math import isfinite

from app.indicator_engine import (
    calculate_wma,
    calculate_ema
)

from app.models import Signal, SignalStatus
from app.strategy_config import STRATEGY_CONFIGS


SUPPORTED_TIMEFRAMES = {
    "EMA_5_21_CROSSOVER": "1D",
    "WMA_20_CROSSOVER": "1W"
}


def detect_crossover(
    series_a: pd.Series,
    series_b: pd.Series
) -> bool:
    """Detect an upward crossover between two series."""

    if len(series_a) < 2 or len(series_b) < 2:
        return False

    if not series_a.index.equals(series_b.index):
        return False

    if series_a.iloc[-2:].isna().any():
        return False

    if series_b.iloc[-2:].isna().any():
        return False

    previous_a = series_a.iloc[-2]
    current_a = series_a.iloc[-1]

    previous_b = series_b.iloc[-2]
    current_b = series_b.iloc[-1]

    return bool(
        previous_a <= previous_b
        and current_a > current_b
    )


def resolve_strategy_series(
    strategy: str,
    close: pd.Series
) -> tuple[pd.Series, pd.Series]:
    """Return the indicator series used by a strategy."""

    if strategy == "WMA_20_CROSSOVER":

        return (
            close,
            calculate_wma(close, 20)
        )

    if strategy == "EMA_5_21_CROSSOVER":

        return (
            calculate_ema(close, 5),
            calculate_ema(close, 21)
        )

    raise ValueError(
        f"Unsupported strategy: {strategy}"
    )


def get_strategy_config(strategy: str):
    """Return a supported strategy configuration."""

    config = STRATEGY_CONFIGS.get(strategy)

    if config is None:
        return None

    expected_timeframe = SUPPORTED_TIMEFRAMES.get(
        strategy
    )

    if config.timeframe != expected_timeframe:

        raise ValueError(
            f"Unsupported timeframe for strategy: {strategy}"
        )

    return config


def get_valid_close_series(
    data: pd.DataFrame
) -> pd.Series | None:
    """Return a valid chronological close-price series."""

    if data.empty:
        return None

    if "Close" not in data.columns:
        return None

    if not isinstance(data.index, pd.DatetimeIndex):
        return None

    if data.index.has_duplicates:
        return None

    if not data.index.is_monotonic_increasing:
        return None

    close = pd.to_numeric(
        data["Close"],
        errors="coerce"
    ).astype(float)

    if close.isna().any():
        return None

    if not all(isfinite(value) for value in close):
        return None

    if (close <= 0).any():
        return None

    return close


def check_signal_validity(
    series_a: pd.Series,
    series_b: pd.Series,
    crossover_position: int,
    require_continuous_validity: bool = True
) -> bool:
    """Check whether a crossover remains technically valid."""

    if len(series_a) != len(series_b):
        return False

    if not series_a.index.equals(series_b.index):
        return False

    if crossover_position < 0:
        return False

    if crossover_position >= len(series_a):
        return False

    if require_continuous_validity:

        relevant_a = series_a.iloc[
            crossover_position:
        ]

        relevant_b = series_b.iloc[
            crossover_position:
        ]

    else:

        relevant_a = series_a.iloc[-1:]
        relevant_b = series_b.iloc[-1:]

    if relevant_a.isna().any():
        return False

    if relevant_b.isna().any():
        return False

    if not all(
        isfinite(value) for value in relevant_a
    ):
        return False

    if not all(
        isfinite(value) for value in relevant_b
    ):
        return False

    return bool(
        (relevant_a > relevant_b).all()
    )


def find_recent_confirmed_signal(
    symbol: str,
    strategy: str,
    closed_data: pd.DataFrame,
    latest_data: pd.DataFrame | None = None
) -> Signal | None:
    """Find the most recent closed crossover that remains valid."""

    config = get_strategy_config(strategy)

    if config is None or not config.enabled:
        return None

    closed_close = get_valid_close_series(
        closed_data
    )

    if closed_close is None:
        return None

    if latest_data is None:

        latest_data = closed_data

    latest_close = get_valid_close_series(
        latest_data
    )

    if latest_close is None:
        return None

    closed_count = len(closed_close)

    # Latest data may contain the closed candles
    # and at most one additional open candle.
    if len(latest_close) < closed_count:
        return None

    if len(latest_close) > closed_count + 1:
        return None

    # Ensure that both datasets represent the same
    # historical candle snapshot.
    latest_closed_part = latest_close.iloc[
        :closed_count
    ]

    if not latest_closed_part.equals(closed_close):
        return None

    series_a, series_b = resolve_strategy_series(
        strategy,
        latest_close
    )

    last_closed_position = closed_count - 1

    first_position = max(
        1,
        closed_count - config.closed_lookback
    )

    # Search from the newest closed candle backwards.
    for position in range(
        last_closed_position,
        first_position - 1,
        -1
    ):

        crossover = detect_crossover(
            series_a.iloc[position - 1:position + 1],
            series_b.iloc[position - 1:position + 1]
        )

        if not crossover:
            continue

        is_valid = check_signal_validity(
            series_a=series_a,
            series_b=series_b,
            crossover_position=position,
            require_continuous_validity=(
                config.require_continuous_validity
            )
        )

        if not is_valid:
            continue

        signal_age = (
            len(latest_close) - 1 - position
        )

        return Signal(
            symbol=symbol,
            strategy=strategy,
            timeframe=config.timeframe,
            price=float(
                latest_close.iloc[position]
            ),
            candle_date=latest_close.index[
                position
            ].to_pydatetime(),
            signal_status=SignalStatus.CONFIRMED,
            signal_age=signal_age,
            current_price=float(
                latest_close.iloc[-1]
            ),
            is_valid=True
        )

    return None


def check_latest_crossover(
    symbol: str,
    strategy: str,
    data: pd.DataFrame,
    signal_status: SignalStatus
) -> Signal | None:
    """Evaluate only the latest candle for a crossover."""

    config = get_strategy_config(strategy)

    if config is None or not config.enabled:
        return None

    if (
        signal_status == SignalStatus.EARLY
        and not config.detect_intrabar
    ):

        return None

    close = get_valid_close_series(data)

    if close is None:
        return None

    series_a, series_b = resolve_strategy_series(
        strategy,
        close
    )

    if not detect_crossover(series_a, series_b):
        return None

    return Signal(
        symbol=symbol,
        strategy=strategy,
        timeframe=config.timeframe,
        price=float(close.iloc[-1]),
        candle_date=close.index[-1].to_pydatetime(),
        signal_status=signal_status,
        signal_age=0,
        current_price=float(close.iloc[-1]),
        is_valid=True
    )


def check_weekly_wma_crossover(
    symbol: str,
    data: pd.DataFrame,
    signal_status: SignalStatus = SignalStatus.CONFIRMED
) -> Signal | None:
    """Detect a weekly price crossover above WMA(20)."""

    return check_latest_crossover(
        symbol=symbol,
        strategy="WMA_20_CROSSOVER",
        data=data,
        signal_status=signal_status
    )


def check_daily_ema_crossover(
    symbol: str,
    data: pd.DataFrame,
    signal_status: SignalStatus = SignalStatus.CONFIRMED
) -> Signal | None:
    """Detect a daily EMA(5/21) upward crossover."""

    return check_latest_crossover(
        symbol=symbol,
        strategy="EMA_5_21_CROSSOVER",
        data=data,
        signal_status=signal_status
    )


def recheck_early_signal(
    early_signal: Signal,
    closed_data: pd.DataFrame
) -> Signal | None:
    """Re-evaluate an early signal using its original candle."""

    if early_signal.signal_status != SignalStatus.EARLY:
        return None

    if closed_data.empty:
        return None

    if not isinstance(
        closed_data.index,
        pd.DatetimeIndex
    ):
        return None

    if closed_data.index.has_duplicates:
        return None

    if "Close" not in closed_data.columns:
        return None

    data = closed_data.sort_index()

    candle_date = pd.Timestamp(
        early_signal.candle_date
    )

    # Do not mix timezone-aware and naive timestamps.
    if (
        (data.index.tz is None)
        != (candle_date.tzinfo is None)
    ):
        return None

    # The exact signal candle must be available.
    if candle_date not in data.index:
        return None

    # Exclude candles after the original signal candle.
    historical_data = data.loc[:candle_date].copy()

    close = pd.to_numeric(
        historical_data["Close"],
        errors="coerce"
    )

    if close.isna().any():
        return None

    if not all(isfinite(value) for value in close):
        return None

    if (
        early_signal.strategy == "WMA_20_CROSSOVER"
        and early_signal.timeframe == "1W"
    ):

        if len(close) < 21:
            return None

        series_a = close
        series_b = calculate_wma(close, 20)

    elif (
        early_signal.strategy == "EMA_5_21_CROSSOVER"
        and early_signal.timeframe == "1D"
    ):

        if len(close) < 22:
            return None

        series_a = calculate_ema(close, 5)
        series_b = calculate_ema(close, 21)

    else:

        return None

    if series_a.iloc[-2:].isna().any():
        return None

    if series_b.iloc[-2:].isna().any():
        return None

    if not all(
        isfinite(value)
        for value in series_a.iloc[-2:]
    ):
        return None

    if not all(
        isfinite(value)
        for value in series_b.iloc[-2:]
    ):
        return None

    crossover = detect_crossover(
        series_a,
        series_b
    )

    final_status = (
        SignalStatus.CONFIRMED
        if crossover
        else SignalStatus.INVALIDATED
    )

    return replace(
        early_signal,
        price=float(close.iloc[-1]),
        signal_status=final_status,
        signal_age=None,
        current_price=None,
        is_valid=(
            None if crossover else False
        )
    )