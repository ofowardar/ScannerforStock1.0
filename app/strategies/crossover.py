from abc import abstractmethod
from math import isfinite

import pandas as pd

from app.strategies.base import (
    BaseStrategy,
    StrategyEvaluation
)


class CrossoverStrategy(BaseStrategy):
    """Base implementation for crossover strategies."""

    @abstractmethod
    def build_series(
        self,
        close: pd.Series
    ) -> tuple[pd.Series, pd.Series]:
        """Build the two series used for crossover detection."""

        raise NotImplementedError

    def evaluate(
        self,
        data: pd.DataFrame
    ) -> StrategyEvaluation:
        """Evaluate crossover triggers and conditions."""

        if "Close" not in data.columns:

            raise ValueError(
                "Market data requires a Close column."
            )

        if not isinstance(
            data.index,
            pd.DatetimeIndex
        ):

            raise ValueError(
                "Market data requires a DatetimeIndex."
            )

        if data.index.has_duplicates:

            raise ValueError(
                "Market data contains duplicate candles."
            )

        if not data.index.is_monotonic_increasing:

            raise ValueError(
                "Market data must be chronological."
            )

        close = pd.to_numeric(
            data["Close"],
            errors="coerce"
        ).astype(float)

        if close.isna().any():

            raise ValueError(
                "Close prices contain missing values."
            )

        if not all(
            isfinite(value)
            for value in close
        ):

            raise ValueError(
                "Close prices must be finite."
            )

        if (close <= 0).any():

            raise ValueError(
                "Close prices must be positive."
            )

        series_a, series_b = self.build_series(
            close
        )

        if (
            not series_a.index.equals(close.index)
            or not series_b.index.equals(close.index)
        ):

            raise ValueError(
                "Indicator indexes must match market data."
            )

        series_a = series_a.replace(
            [float("inf"), float("-inf")],
            float("nan")
        )

        series_b = series_b.replace(
            [float("inf"), float("-inf")],
            float("nan")
        )

        available = (
            series_a.notna()
            & series_b.notna()
        )

        condition = (
            series_a > series_b
        ).astype("boolean")

        condition = condition.where(
            available,
            pd.NA
        )

        previous_condition = condition.shift(1)

        trigger = (
            ~previous_condition
            & condition
        )

        trigger = trigger.where(
            condition.notna()
            & previous_condition.notna(),
            pd.NA
        )

        return StrategyEvaluation(
            trigger=trigger,
            condition=condition
        )