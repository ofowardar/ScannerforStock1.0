from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from math import isfinite


class SignalStatus(str, Enum):

    EARLY = "EARLY"
    CONFIRMED = "CONFIRMED"
    INVALIDATED = "INVALIDATED"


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

    # Multi-timeframe RSI
    rsi_daily: float | None = None
    rsi_weekly: float | None = None
    rsi_monthly: float | None = None

    # Multi-timeframe MACD
    macd_daily: MACDValues | None = None
    macd_weekly: MACDValues | None = None
    macd_monthly: MACDValues | None = None

    # Technical confirmation status
    signal_status: SignalStatus = SignalStatus.CONFIRMED

    # Signal lookback and validity
    signal_age: int | None = None
    current_price: float | None = None
    is_valid: bool | None = None

    @property
    def price_change_pct(self) -> float | None:
        """Calculate price change since the crossover."""

        if self.current_price is None:
            return None

        if not isfinite(self.price):
            return None

        if not isfinite(self.current_price):
            return None

        if self.price <= 0:
            return None

        if self.current_price <= 0:
            return None

        return (
            (self.current_price - self.price)
            / self.price
        ) * 100