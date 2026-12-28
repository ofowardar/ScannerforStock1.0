from app.strategies.registry import (
    StrategyRegistry
)

from app.strategies.ema_crossover import (
    EMACrossoverStrategy
)

from app.strategies.wma_crossover import (
    WMACrossoverStrategy
)


def create_default_registry() -> StrategyRegistry:
    """Create the registry with built-in strategies."""

    registry = StrategyRegistry()

    registry.register(
        EMACrossoverStrategy()
    )

    registry.register(
        WMACrossoverStrategy()
    )

    return registry