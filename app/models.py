from dataclasses import dataclass
from datetime import datetime


@dataclass
class Signal:
    symbol: str
    strategy: str
    timeframe: str
    price: float
    candle_date: datetime