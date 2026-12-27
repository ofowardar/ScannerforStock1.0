import pandas as pd
from app.indicator_engine import calculate_wma, calculate_ema
from app.models import Signal


def detect_crossover(series_a: pd.Series,series_b: pd.Series) -> bool:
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
    data: pd.DataFrame
) -> Signal | None:
    """Detect a weekly price crossover above WMA(20)."""

    close = data["Close"]

    wma_20 = calculate_wma(close, 20)

    if not detect_crossover(close, wma_20):
        return None

    return Signal(
        symbol=symbol,
        strategy="WMA_20_CROSSOVER",
        timeframe="1W",
        price=float(close.iloc[-1]),
        candle_date=data.index[-1].to_pydatetime()
    )

def check_daily_ema_crossover(
    symbol: str,
    data: pd.DataFrame
) -> Signal | None:
    """Detect a daily EMA(5/21) upward crossover."""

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
        candle_date=data.index[-1].to_pydatetime()
    )