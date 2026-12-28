import pytest

from app.strategies.base import BaseStrategy
from app.strategies.registry import StrategyRegistry


class ExampleStrategy(BaseStrategy):

    strategy_id = "EXAMPLE_STRATEGY"

    supported_timeframes = ("1D",)

    def evaluate(self, data):

        raise NotImplementedError


class SecondStrategy(BaseStrategy):

    strategy_id = "SECOND_STRATEGY"

    supported_timeframes = ("1W",)

    def evaluate(self, data):

        raise NotImplementedError


def test_register_strategy():

    registry = StrategyRegistry()

    strategy = ExampleStrategy()

    registry.register(strategy)

    assert registry.get(
        "EXAMPLE_STRATEGY"
    ) is strategy

    assert registry.is_registered(
        "EXAMPLE_STRATEGY"
    )


def test_unknown_strategy():

    registry = StrategyRegistry()

    assert registry.get("UNKNOWN") is None

    assert not registry.is_registered(
        "UNKNOWN"
    )


def test_duplicate_strategy_registration():

    registry = StrategyRegistry()

    original = ExampleStrategy()

    registry.register(original)

    with pytest.raises(
        ValueError,
        match="Strategy already registered"
    ):

        registry.register(
            ExampleStrategy()
        )

    assert registry.get(
        "EXAMPLE_STRATEGY"
    ) is original


def test_invalid_strategy_type():

    registry = StrategyRegistry()

    with pytest.raises(TypeError):

        registry.register(object())


@pytest.mark.parametrize(
    "strategy_id",
    [
        "",
        " ",
        " EXAMPLE "
    ]
)
def test_invalid_strategy_id(strategy_id):

    registry = StrategyRegistry()

    class InvalidStrategy(ExampleStrategy):
        pass

    strategy = InvalidStrategy()

    strategy.strategy_id = strategy_id

    with pytest.raises(ValueError):

        registry.register(strategy)


@pytest.mark.parametrize(
    "timeframes",
    [
        (),
        ("1D", "1D"),
        ("",)
    ]
)
def test_invalid_supported_timeframes(timeframes):

    registry = StrategyRegistry()

    class InvalidStrategy(ExampleStrategy):
        pass

    strategy = InvalidStrategy()

    strategy.supported_timeframes = timeframes

    with pytest.raises(ValueError):

        registry.register(strategy)


def test_registry_preserves_registration_order():

    registry = StrategyRegistry()

    first = ExampleStrategy()

    second = SecondStrategy()

    registry.register(first)

    registry.register(second)

    assert registry.get_all() == (
        first,
        second
    )

    assert registry.get_ids() == (
        "EXAMPLE_STRATEGY",
        "SECOND_STRATEGY"
    )


def test_registry_instances_are_independent():

    first_registry = StrategyRegistry()

    second_registry = StrategyRegistry()

    first_registry.register(
        ExampleStrategy()
    )

    assert first_registry.is_registered(
        "EXAMPLE_STRATEGY"
    )

    assert not second_registry.is_registered(
        "EXAMPLE_STRATEGY"
    )

    assert second_registry.get_all() == ()

    assert second_registry.get_ids() == ()