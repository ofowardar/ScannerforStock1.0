import pandas as pd

from app.indicator_engine import calculate_ema

from app.strategies.crossover import (
    CrossoverStrategy
)


class EMACrossoverStrategy(CrossoverStrategy):
    """EMA(5/21) upward crossover strategy."""

    strategy_id = "EMA_5_21_CROSSOVER"

    supported_timeframes = ("1D",)

    minimum_recheck_history = 22

    def build_series(
        self,
        close: pd.Series
    ) -> tuple[pd.Series, pd.Series]:

        ema_5 = calculate_ema(
            close,
            5
        )

        ema_21 = calculate_ema(
            close,
            21
        )

        return ema_5, ema_21