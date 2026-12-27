import pandas as pd
from dataclasses import replace
from math import isfinite
from app.indicator_engine import calculate_wma, calculate_ema
from app.models import Signal, SignalStatus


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


def check_weekly_wma_crossover(
    symbol: str,
    data: pd.DataFrame,
    signal_status: SignalStatus = SignalStatus.CONFIRMED
) -> Signal | None:
    """Detect a weekly price crossover above WMA(20)."""

    if data.empty:
        return None

    close = data["Close"]

    wma_20 = calculate_wma(close, 20)

    if not detect_crossover(close, wma_20):
        return None

    return Signal(
        symbol=symbol,
        strategy="WMA_20_CROSSOVER",
        timeframe="1W",
        price=float(close.iloc[-1]),
        candle_date=data.index[-1].to_pydatetime(),
        signal_status=signal_status
    )


def check_daily_ema_crossover(
    symbol: str,
    data: pd.DataFrame,
    signal_status: SignalStatus = SignalStatus.CONFIRMED
) -> Signal | None:
    """Detect a daily EMA(5/21) upward crossover."""

    if data.empty:
        return None

    close = data["Close"]

    ema_5 = calculate_ema(close, 5)
    ema_21 = calculate_ema(close, 21)

    if not detect_crossover(ema_5, ema_21):
        return None

    return Signal(
        symbol=symbol,
        strategy="EMA_5_21_CROSSOVER",
        timeframe="1D",
        price=float(close.iloc[-1]),
        candle_date=data.index[-1].to_pydatetime(),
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

    if not isinstance(closed_data.index, pd.DatetimeIndex):
        return None

    if closed_data.index.has_duplicates:
        return None

    if "Close" not in closed_data.columns:
        return None

    data = closed_data.sort_index()

    candle_date = pd.Timestamp(
        early_signal.candle_date
    )

    # Do not mix timezone-aware and naive timestamps
    if (
        (data.index.tz is None)
        != (candle_date.tzinfo is None)
    ):
        return None

    # The exact signal candle must be available
    if candle_date not in data.index:
        return None

    # Exclude every candle after the original signal candle
    historical_data = data.loc[:candle_date].copy()

    close = pd.to_numeric(
        historical_data["Close"],
        errors="coerce"
    )

    if close.isna().any():
        return None

    if not all(isfinite(value) for value in close):
        return None

    # Resolve the original strategy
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

    # Insufficient indicator data is not a failed signal
    if series_a.iloc[-2:].isna().any():
        return None

    if series_b.iloc[-2:].isna().any():
        return None

    if not all(isfinite(value) for value in series_a.iloc[-2:]):
        return None

    if not all(isfinite(value) for value in series_b.iloc[-2:]):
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
        signal_status=final_status
    )