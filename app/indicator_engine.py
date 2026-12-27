import pandas as pd
import numpy as np

def calculate_ema( close: pd.Series, period: int) -> pd.Series:
    """Calculate Exponential Moving Average."""
    if period < 0:
        raise ValueError("Period must be greater than zero!")

    return close.ewm(
        span=period,
        adjust=False,
        min_periods=period
    ).mean()

def calculate_wma(close: pd.Series, period: int) -> pd.Series:
    """Calculate Weighted Moving Average."""

    if period <= 0:
        raise ValueError("Period must be greater than zero.")

    weights = np.arange(1, period + 1)

    return close.rolling(window=period).apply(
        lambda prices: np.dot(prices, weights) / weights.sum(),
        raw=True
    )


#Calculate RSI
def calculate_rsi(close: pd.Series,period: int = 14) -> pd.Series:
    """Calculate RSI using Wilder's smoothing."""

    if period <= 0:
        raise ValueError("Period must be greater than zero.")

    if len(close) <= period:
        return pd.Series(
            np.nan,
            index=close.index,
            dtype=float
        )

    delta = close.diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    gain.iloc[period] = gain.iloc[1:period + 1].mean()
    loss.iloc[period] = loss.iloc[1:period + 1].mean()

    avg_gain = gain.iloc[period:].ewm(
        alpha=1 / period,
        adjust=False
    ).mean()

    avg_loss = loss.iloc[period:].ewm(
        alpha=1 / period,
        adjust=False
    ).mean()

    rs = avg_gain / avg_loss

    rsi = 100 - (100 / (1 + rs))

    rsi = rsi.mask(
        (avg_gain == 0) & (avg_loss == 0),
        50
    )

    return rsi.reindex(close.index)


#Calculate MACD
def calculate_macd(
    close: pd.Series,
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9
) -> pd.DataFrame:
    """Calculate MACD, signal line and histogram."""

    if fast_period >= slow_period:
        raise ValueError(
            "Fast period must be smaller than slow period."
        )

    fast_ema = calculate_ema(close, fast_period)
    slow_ema = calculate_ema(close, slow_period)

    macd = fast_ema - slow_ema

    signal = calculate_ema(macd, signal_period)

    histogram = macd - signal

    return pd.DataFrame({
        "MACD": macd,
        "MACD_SIGNAL": signal,
        "MACD_HISTOGRAM": histogram
    })