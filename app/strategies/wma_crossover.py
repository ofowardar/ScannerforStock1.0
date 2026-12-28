import pandas as pd

from app.indicator_engine import calculate_wma

from app.strategies.crossover import (
    CrossoverStrategy
)


class WMACrossoverStrategy(CrossoverStrategy):
    """Price crossover above WMA(20)."""

    strategy_id = "WMA_20_CROSSOVER"

    supported_timeframes = ("1W",)

    minimum_recheck_history = 21

    def build_series(
        self,
        close: pd.Series
    ) -> tuple[pd.Series, pd.Series]:

        wma_20 = calculate_wma(
            close,
            20
        )

        return close, wma_20