import pandas as pd
import pytest

from app.strategies.ema_crossover import (
    EMACrossoverStrategy
)

from app.strategies.wma_crossover import (
    WMACrossoverStrategy
)

from app.strategies.defaults import (
    create_default_registry
)

from app.strategy_engine import (
    resolve_strategy_series
)


@pytest.fixture
def market_data():

    prices = (
        [100.0] * 30
        + [120.0, 120.0, 50.0]
    )

    return pd.DataFrame(
        {
            "Close": prices
        },
        index=pd.date_range(
            "2026-10-01",
            periods=len(prices),
            freq="B"
        )
    )


@pytest.mark.parametrize(
    "strategy_class",
    [
        EMACrossoverStrategy,
        WMACrossoverStrategy
    ]
)
def test_strategy_crossover_lifecycle(
    strategy_class,
    market_data
):

    strategy = strategy_class()

    result = strategy.evaluate(
        market_data
    )

    assert bool(
        result.trigger.iloc[-3]
    ) is True

    assert bool(
        result.condition.iloc[-3]
    ) is True

    assert bool(
        result.trigger.iloc[-2]
    ) is False

    assert bool(
        result.condition.iloc[-2]
    ) is True

    assert bool(
        result.trigger.iloc[-1]
    ) is False

    assert bool(
        result.condition.iloc[-1]
    ) is False


@pytest.mark.parametrize(
    "strategy_class",
    [
        EMACrossoverStrategy,
        WMACrossoverStrategy
    ]
)
def test_strategy_matches_legacy_indicators(
    strategy_class,
    market_data
):

    strategy = strategy_class()

    close = market_data["Close"]

    new_a, new_b = strategy.build_series(
        close
    )

    old_a, old_b = resolve_strategy_series(
        strategy.strategy_id,
        close
    )

    pd.testing.assert_series_equal(
        new_a,
        old_a
    )

    pd.testing.assert_series_equal(
        new_b,
        old_b
    )


@pytest.mark.parametrize(
    "strategy_class",
    [
        EMACrossoverStrategy,
        WMACrossoverStrategy
    ]
)
def test_first_candle_trigger_is_unknown(
    strategy_class,
    market_data
):

    strategy = strategy_class()

    result = strategy.evaluate(
        market_data
    )

    assert pd.isna(
        result.trigger.iloc[0]
    )

    assert result.trigger.index.equals(
        market_data.index
    )

    assert result.condition.index.equals(
        market_data.index
    )


@pytest.mark.parametrize(
    "strategy_class",
    [
        EMACrossoverStrategy,
        WMACrossoverStrategy
    ]
)
def test_strategy_missing_close_column(
    strategy_class,
    market_data
):

    strategy = strategy_class()

    invalid_data = market_data.drop(
        columns=["Close"]
    )

    with pytest.raises(
        ValueError,
        match="Close column"
    ):

        strategy.evaluate(invalid_data)


@pytest.mark.parametrize(
    "invalid_price",
    [
        0.0,
        -10.0,
        float("nan"),
        float("inf")
    ]
)
def test_strategy_invalid_price(
    market_data,
    invalid_price
):

    strategy = EMACrossoverStrategy()

    data = market_data.copy()

    data.loc[
        data.index[-1],
        "Close"
    ] = invalid_price

    with pytest.raises(ValueError):

        strategy.evaluate(data)


def test_default_registry():

    registry = create_default_registry()

    assert registry.get_ids() == (
        "EMA_5_21_CROSSOVER",
        "WMA_20_CROSSOVER"
    )

    ema_strategy = registry.get(
        "EMA_5_21_CROSSOVER"
    )

    wma_strategy = registry.get(
        "WMA_20_CROSSOVER"
    )

    assert isinstance(
        ema_strategy,
        EMACrossoverStrategy
    )

    assert isinstance(
        wma_strategy,
        WMACrossoverStrategy
    )

    assert ema_strategy.supported_timeframes == (
        "1D",
    )

    assert wma_strategy.supported_timeframes == (
        "1W",
    )


def test_default_registries_are_independent():

    first = create_default_registry()

    second = create_default_registry()

    assert first is not second

    assert first.get(
        "EMA_5_21_CROSSOVER"
    ) is not second.get(
        "EMA_5_21_CROSSOVER"
    )