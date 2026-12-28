from app.strategies.base import BaseStrategy


class StrategyRegistry:
    """Central registry for trading strategies."""

    def __init__(self) -> None:

        self._strategies: dict[
            str, BaseStrategy
        ] = {}

    def register(
        self,
        strategy: BaseStrategy
    ) -> None:
        """Register a strategy instance."""

        if not isinstance(
            strategy,
            BaseStrategy
        ):

            raise TypeError(
                "Strategy must inherit from BaseStrategy."
            )

        strategy_id = getattr(
            strategy,
            "strategy_id",
            None
        )

        if (
            not isinstance(strategy_id, str)
            or not strategy_id
            or strategy_id != strategy_id.strip()
        ):

            raise ValueError(
                "Strategy ID must be a non-empty string."
            )

        timeframes = getattr(
            strategy,
            "supported_timeframes",
            None
        )

        if (
            not isinstance(timeframes, tuple)
            or not timeframes
        ):

            raise ValueError(
                "Strategy must support at least one timeframe."
            )

        if any(
            not isinstance(timeframe, str)
            or not timeframe
            or timeframe != timeframe.strip()
            for timeframe in timeframes
        ):

            raise ValueError(
                "Supported timeframes must be valid strings."
            )

        if len(set(timeframes)) != len(timeframes):

            raise ValueError(
                "Supported timeframes must be unique."
            )

        if strategy_id in self._strategies:

            raise ValueError(
                f"Strategy already registered: {strategy_id}"
            )

        self._strategies[strategy_id] = strategy

    def get(
        self,
        strategy_id: str
    ) -> BaseStrategy | None:
        """Retrieve a registered strategy."""

        return self._strategies.get(
            strategy_id
        )

    def get_all(
        self
    ) -> tuple[BaseStrategy, ...]:
        """Return all registered strategies."""

        return tuple(
            self._strategies.values()
        )

    def get_ids(
        self
    ) -> tuple[str, ...]:
        """Return all registered strategy IDs."""

        return tuple(
            self._strategies.keys()
        )

    def is_registered(
        self,
        strategy_id: str
    ) -> bool:
        """Check whether a strategy is registered."""

        return strategy_id in self._strategies