
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class MACDValues:
    macd: float | None = None
    signal: float | None = None
    histogram: float | None = None


@dataclass
class Signal:
    symbol: str
    strategy: str
    timeframe: str
    price: float
    candle_date: datetime

    rsi_daily: float | None = None
    rsi_weekly: float | None = None
    rsi_monthly: float | None = None

    macd_daily: MACDValues | None = None
    macd_weekly: MACDValues | None = None
    macd_monthly: MACDValues | None = None
