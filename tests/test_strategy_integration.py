from dataclasses import replace

import pandas as pd
import pytest

from app import strategy_engine

from app.models import SignalStatus

from app.strategy_config import StrategyConfig

from app.strategies.base import (
    BaseStrategy,
    StrategyEvaluation
)

from app.strategies.registry import (
    StrategyRegistry
)


class ExampleVolumeStrategy(BaseStrategy):

    strategy_id = "TEST_VOLUME"

    supported_timeframes = ("1D",)

    def evaluate(
        self,
        data: pd.DataFrame
    ) -> StrategyEvaluation:

        condition = (
            data["Volume"].astype("Float64") > 100
        ).astype("boolean")

        previous = condition.shift(1)

        trigger = (
            condition & ~previous
        ).where(
            condition.notna()
            & previous.notna(),
            pd.NA
        )

        return StrategyEvaluation(
            trigger=trigger,
            condition=condition
        )


@pytest.fixture
def volume_strategy(monkeypatch):

    registry = StrategyRegistry()

    strategy = ExampleVolumeStrategy()

    registry.register(strategy)

    monkeypatch.setattr(
        strategy_engine,
        "STRATEGY_REGISTRY",
        registry
    )

    monkeypatch.setitem(
        strategy_engine.STRATEGY_CONFIGS,
        strategy.strategy_id,
        StrategyConfig(
            timeframe="1D",
            closed_lookback=3,
            detect_intrabar=True,
            require_continuous_validity=True,
            enabled=True
        )
    )

    return strategy


@pytest.fixture
def market_data():

    return pd.DataFrame(
        {
            "Close": [
                10.0,
                10.5,
                11.0,
                12.0,
                10.0
            ],
            "Volume": [
                10,
                10,
                200,
                200,
                10
            ]
        },
        index=pd.date_range(
            "2026-12-21",
            periods=5,
            freq="B"
        )
    )


def test_custom_strategy_latest_trigger(
    volume_strategy,
    market_data
):

    signal = strategy_engine.check_latest_crossover(
        symbol="TEST.IS",
        strategy=volume_strategy.strategy_id,
        data=market_data.iloc[:3],
        signal_status=SignalStatus.EARLY
    )

    assert signal is not None

    assert signal.strategy == "TEST_VOLUME"

    assert signal.signal_status == SignalStatus.EARLY

    assert signal.signal_age == 0

    assert signal.price == 11.0


def test_custom_strategy_lookback(
    volume_strategy,
    market_data
):

    signal = (
        strategy_engine.find_recent_confirmed_signal(
            symbol="TEST.IS",
            strategy=volume_strategy.strategy_id,
            closed_data=market_data.iloc[:4]
        )
    )

    assert signal is not None

    assert signal.signal_status == (
        SignalStatus.CONFIRMED
    )

    assert signal.signal_age == 1

    assert signal.price == 11.0

    assert signal.current_price == 12.0

    assert signal.is_valid is True


def test_custom_strategy_loses_validity(
    volume_strategy,
    market_data
):

    signal = (
        strategy_engine.find_recent_confirmed_signal(
            symbol="TEST.IS",
            strategy=volume_strategy.strategy_id,
            closed_data=market_data
        )
    )

    assert signal is None


def test_custom_strategy_recheck(
    volume_strategy,
    market_data
):

    early_signal = (
        strategy_engine.check_latest_crossover(
            symbol="TEST.IS",
            strategy=volume_strategy.strategy_id,
            data=market_data.iloc[:3],
            signal_status=SignalStatus.EARLY
        )
    )

    assert early_signal is not None

    result = strategy_engine.recheck_early_signal(
        early_signal=early_signal,
        closed_data=market_data
    )

    assert result is not None

    assert result.signal_status == (
        SignalStatus.CONFIRMED
    )

    assert result.candle_date == (
        early_signal.candle_date
    )


def test_disabled_strategy_can_finalize(
    volume_strategy,
    market_data,
    monkeypatch
):

    strategy_id = volume_strategy.strategy_id

    early_signal = (
        strategy_engine.check_latest_crossover(
            symbol="TEST.IS",
            strategy=strategy_id,
            data=market_data.iloc[:3],
            signal_status=SignalStatus.EARLY
        )
    )

    assert early_signal is not None

    config = strategy_engine.STRATEGY_CONFIGS[
        strategy_id
    ]

    monkeypatch.setitem(
        strategy_engine.STRATEGY_CONFIGS,
        strategy_id,
        replace(
            config,
            enabled=False
        )
    )

    new_signal = (
        strategy_engine.check_latest_crossover(
            symbol="TEST.IS",
            strategy=strategy_id,
            data=market_data.iloc[:3],
            signal_status=SignalStatus.EARLY
        )
    )

    assert new_signal is None

    result = strategy_engine.recheck_early_signal(
        early_signal=early_signal,
        closed_data=market_data
    )

    assert result is not None

    assert result.signal_status == (
        SignalStatus.CONFIRMED
    )


def test_custom_strategy_invalidated_at_close(
    volume_strategy,
    market_data
):

    early_signal = (
        strategy_engine.check_latest_crossover(
            symbol="TEST.IS",
            strategy=volume_strategy.strategy_id,
            data=market_data.iloc[:3],
            signal_status=SignalStatus.EARLY
        )
    )

    assert early_signal is not None

    closed_data = market_data.copy()

    closed_data.loc[
        early_signal.candle_date,
        "Volume"
    ] = 10

    result = strategy_engine.recheck_early_signal(
        early_signal=early_signal,
        closed_data=closed_data
    )

    assert result is not None

    assert result.signal_status == (
        SignalStatus.INVALIDATED
    )

    assert result.is_valid is False


def test_mismatched_historical_snapshot(
    volume_strategy,
    market_data
):

    closed_data = market_data.iloc[:3].copy()

    latest_data = market_data.iloc[:4].copy()

    latest_data.loc[
        latest_data.index[2],
        "Volume"
    ] = 500

    signal = (
        strategy_engine.find_recent_confirmed_signal(
            symbol="TEST.IS",
            strategy=volume_strategy.strategy_id,
            closed_data=closed_data,
            latest_data=latest_data
        )
    )

    assert signal is None