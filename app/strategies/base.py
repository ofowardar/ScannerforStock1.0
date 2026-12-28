from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

import pandas as pd


@dataclass(frozen=True)
class StrategyEvaluation:
    """Result of evaluating a strategy across candles."""

    trigger: pd.Series
    condition: pd.Series

    def __post_init__(self) -> None:

        if not self.trigger.index.equals(
            self.condition.index
        ):

            raise ValueError(
                "Strategy evaluation indexes must match."
            )

        if not isinstance(
            self.trigger.index,
            pd.DatetimeIndex
        ):

            raise ValueError(
                "Strategy evaluation requires a DatetimeIndex."
            )

        if self.trigger.index.has_duplicates:

            raise ValueError(
                "Strategy evaluation contains duplicate candles."
            )

        if not self.trigger.index.is_monotonic_increasing:

            raise ValueError(
                "Strategy evaluation must be chronological."
            )

        if not pd.api.types.is_bool_dtype(
            self.trigger.dtype
        ):

            raise TypeError(
                "Trigger series must contain boolean values."
            )

        if not pd.api.types.is_bool_dtype(
            self.condition.dtype
        ):

            raise TypeError(
                "Condition series must contain boolean values."
            )


class BaseStrategy(ABC):
    """Common interface for all trading strategies."""

    

    strategy_id: ClassVar[str]

    supported_timeframes: ClassVar[tuple[str, ...]]

    minimum_recheck_history: ClassVar[int] = 2

    @abstractmethod
    def evaluate(
        self,
        data: pd.DataFrame
    ) -> StrategyEvaluation:
        """Evaluate trigger and validity conditions."""

        raise NotImplementedError