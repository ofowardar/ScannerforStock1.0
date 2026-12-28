import pandas as pd
import pytest

from app.strategies.base import (
    BaseStrategy,
    StrategyEvaluation
)


@pytest.fixture
def candle_index():

    return pd.date_range(
        "2026-12-21",
        periods=5,
        freq="B"
    )


def test_strategy_evaluation(candle_index):

    trigger = pd.Series(
        [False, False, True, False, False],
        index=candle_index
    )

    condition = pd.Series(
        [False, False, True, True, True],
        index=candle_index
    )

    result = StrategyEvaluation(
        trigger=trigger,
        condition=condition
    )

    assert result.trigger.equals(trigger)
    assert result.condition.equals(condition)


def test_strategy_evaluation_mismatched_indexes(
    candle_index
):

    trigger = pd.Series(
        False,
        index=candle_index
    )

    condition = pd.Series(
        True,
        index=candle_index + pd.Timedelta(days=1)
    )

    with pytest.raises(ValueError):

        StrategyEvaluation(
            trigger=trigger,
            condition=condition
        )


def test_strategy_evaluation_invalid_index():

    trigger = pd.Series(
        [False, True]
    )

    condition = pd.Series(
        [False, True]
    )

    with pytest.raises(ValueError):

        StrategyEvaluation(
            trigger=trigger,
            condition=condition
        )


def test_strategy_evaluation_duplicate_candles():

    index = pd.to_datetime([
        "2026-12-21",
        "2026-12-21"
    ])

    trigger = pd.Series(
        [False, True],
        index=index
    )

    condition = pd.Series(
        [False, True],
        index=index
    )

    with pytest.raises(ValueError):

        StrategyEvaluation(
            trigger=trigger,
            condition=condition
        )


def test_strategy_evaluation_unsorted_candles():

    index = pd.to_datetime([
        "2026-12-22",
        "2026-12-21"
    ])

    trigger = pd.Series(
        [False, True],
        index=index
    )

    condition = pd.Series(
        [False, True],
        index=index
    )

    with pytest.raises(ValueError):

        StrategyEvaluation(
            trigger=trigger,
            condition=condition
        )


@pytest.mark.parametrize(
    "invalid_field",
    ["trigger", "condition"]
)
def test_strategy_evaluation_invalid_values(
    candle_index,
    invalid_field
):

    valid = pd.Series(
        True,
        index=candle_index
    )

    invalid = pd.Series(
        100.0,
        index=candle_index
    )

    values = {
        "trigger": valid,
        "condition": valid
    }

    values[invalid_field] = invalid

    with pytest.raises(TypeError):

        StrategyEvaluation(**values)


def test_strategy_evaluation_missing_values(
    candle_index
):

    trigger = pd.Series(
        [pd.NA, False, True, False, False],
        index=candle_index,
        dtype="boolean"
    )

    condition = pd.Series(
        [pd.NA, False, True, True, True],
        index=candle_index,
        dtype="boolean"
    )

    result = StrategyEvaluation(
        trigger=trigger,
        condition=condition
    )

    assert pd.isna(result.trigger.iloc[0])
    assert pd.isna(result.condition.iloc[0])

    assert bool(result.trigger.iloc[2])
    assert bool(result.condition.iloc[-1])


def test_base_strategy_is_abstract():

    with pytest.raises(TypeError):

        BaseStrategy()


def test_concrete_strategy(candle_index):

    class ExampleStrategy(BaseStrategy):

        strategy_id = "EXAMPLE"

        supported_timeframes = ("1D",)

        def evaluate(
            self,
            data: pd.DataFrame
        ) -> StrategyEvaluation:

            condition = data["Close"] > 100

            trigger = (
                condition
                & ~condition.shift(
                    1,
                    fill_value=False
                )
            )

            return StrategyEvaluation(
                trigger=trigger,
                condition=condition
            )

    data = pd.DataFrame(
        {
            "Close": [
                90.0,
                95.0,
                105.0,
                110.0,
                115.0
            ]
        },
        index=candle_index
    )

    strategy = ExampleStrategy()

    result = strategy.evaluate(data)

    assert strategy.strategy_id == "EXAMPLE"

    assert strategy.supported_timeframes == (
        "1D",
    )

    assert result.trigger.tolist() == [
        False,
        False,
        True,
        False,
        False
    ]

    assert result.condition.tolist() == [
        False,
        False,
        True,
        True,
        True
    ]