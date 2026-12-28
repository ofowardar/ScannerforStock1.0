from dataclasses import replace

import pandas as pd
import pytest

from app import scanner_engine
from app import strategy_engine

from app.models import (
    Signal,
    SignalStatus
)

from app.strategy_config import StrategyConfig

from app.strategies.base import (
    BaseStrategy,
    StrategyEvaluation
)

from app.strategies.registry import (
    StrategyRegistry
)


@pytest.fixture
def market_data():

    return pd.DataFrame(
        {
            "Close": [100.0] * 30,
            "Volume": [200] * 30
        },
        index=pd.date_range(
            "2026-11-01",
            periods=30,
            freq="B"
        )
    )


@pytest.fixture
def now():

    return pd.Timestamp(
        "2026-12-28 18:30",
        tz="Europe/Istanbul"
    )


@pytest.fixture
def snapshot_calls(
    monkeypatch,
    market_data
):

    calls = []

    def mock_snapshot(
        symbol,
        period,
        interval,
        timeframe,
        now,
        daily_data=None
    ):

        calls.append(
            (timeframe, daily_data)
        )

        return (
            market_data.copy(),
            market_data.iloc[:0].copy(),
            market_data
        )

    monkeypatch.setattr(
        scanner_engine,
        "fetch_candle_snapshot",
        mock_snapshot
    )

    monkeypatch.setattr(
        scanner_engine,
        "enrich_signals",
        lambda signals, *args: signals
    )

    return calls


def test_multiple_strategies_share_timeframe(
    monkeypatch,
    snapshot_calls,
    now
):

    evaluated = []

    configs = {
        "STRATEGY_A": StrategyConfig(
            timeframe="1D"
        ),
        "STRATEGY_B": StrategyConfig(
            timeframe="1D"
        )
    }

    monkeypatch.setattr(
        scanner_engine,
        "STRATEGY_CONFIGS",
        configs
    )

    def mock_evaluate(
        symbol,
        strategy,
        closed_data,
        intrabar_data,
        now
    ):

        evaluated.append(strategy)

        return None, None

    monkeypatch.setattr(
        scanner_engine,
        "evaluate_strategy",
        mock_evaluate
    )

    signals = scanner_engine.scan_symbol(
        "TEST.IS",
        now=now
    )

    assert signals == []

    assert evaluated == [
        "STRATEGY_A",
        "STRATEGY_B"
    ]

    assert [
        timeframe
        for timeframe, _ in snapshot_calls
    ] == ["1D", "1W"]

    assert snapshot_calls[1][1] is not None


def test_monthly_strategy_reuses_snapshot(
    monkeypatch,
    snapshot_calls,
    market_data,
    now
):

    monkeypatch.setattr(
        scanner_engine,
        "STRATEGY_CONFIGS",
        {
            "MONTHLY_TEST": StrategyConfig(
                timeframe="1M"
            )
        }
    )

    def mock_evaluate(
        symbol,
        strategy,
        closed_data,
        intrabar_data,
        now
    ):

        signal = Signal(
            symbol=symbol,
            strategy=strategy,
            timeframe="1M",
            price=100.0,
            candle_date=(
                market_data.index[-1].to_pydatetime()
            )
        )

        return signal, None

    monkeypatch.setattr(
        scanner_engine,
        "evaluate_strategy",
        mock_evaluate
    )

    signals = scanner_engine.scan_symbol(
        "TEST.IS",
        now=now
    )

    assert len(signals) == 1

    assert signals[0].timeframe == "1M"

    assert [
        timeframe
        for timeframe, _ in snapshot_calls
    ] == ["1D", "1W", "1M"]

    assert (
        snapshot_calls[1][1]
        is snapshot_calls[2][1]
    )


def test_disabled_strategy_skips_new_detection(
    monkeypatch,
    snapshot_calls,
    now
):

    monkeypatch.setattr(
        scanner_engine,
        "STRATEGY_CONFIGS",
        {
            "DISABLED_TEST": StrategyConfig(
                timeframe="1M",
                enabled=False
            )
        }
    )

    def unexpected_evaluation(**kwargs):

        pytest.fail(
            "Disabled strategy must not be evaluated."
        )

    monkeypatch.setattr(
        scanner_engine,
        "evaluate_strategy",
        unexpected_evaluation
    )

    signals = scanner_engine.scan_symbol(
        "TEST.IS",
        now=now
    )

    assert signals == []

    assert [
        timeframe
        for timeframe, _ in snapshot_calls
    ] == ["1D", "1W"]


def test_pending_strategy_loads_required_timeframe(
    monkeypatch,
    snapshot_calls,
    market_data,
    now
):

    monkeypatch.setattr(
        scanner_engine,
        "STRATEGY_CONFIGS",
        {
            "MONTHLY_TEST": StrategyConfig(
                timeframe="1M",
                enabled=False
            )
        }
    )

    pending_signal = Signal(
        symbol="TEST.IS",
        strategy="MONTHLY_TEST",
        timeframe="1M",
        price=100,
        candle_date=(
            market_data.index[-1].to_pydatetime()
        ),
        signal_status=SignalStatus.EARLY
    )

    def mock_recheck(signal, data):

        return replace(
            signal,
            signal_status=SignalStatus.CONFIRMED
        )

    monkeypatch.setattr(
        scanner_engine,
        "recheck_early_signal",
        mock_recheck
    )

    monkeypatch.setattr(
        scanner_engine,
        "update_final_signal_context",
        lambda signal, latest_data, now: signal
    )

    signals = scanner_engine.scan_symbol(
        "TEST.IS",
        now=now,
        pending_signals=[pending_signal]
    )

    assert len(signals) == 1

    assert signals[0].signal_status == (
        SignalStatus.CONFIRMED
    )

    assert [
        timeframe
        for timeframe, _ in snapshot_calls
    ] == ["1D", "1W", "1M"]


@pytest.mark.parametrize(
    "latest_volume, expected_validity",
    [
        (200, True),
        (50, False)
    ]
)
def test_generic_final_signal_context(
    monkeypatch,
    market_data,
    now,
    latest_volume,
    expected_validity
):

    class VolumeStrategy(BaseStrategy):

        strategy_id = "VOLUME_TEST"

        supported_timeframes = ("1D",)

        def evaluate(self, data):

            condition = (
                data["Volume"] > 100
            ).astype("boolean")

            trigger = (
                condition
                & ~condition.shift(1)
            )

            return StrategyEvaluation(
                trigger=trigger,
                condition=condition
            )

    registry = StrategyRegistry()

    registry.register(
        VolumeStrategy()
    )

    monkeypatch.setattr(
        strategy_engine,
        "STRATEGY_REGISTRY",
        registry
    )

    monkeypatch.setitem(
        scanner_engine.STRATEGY_CONFIGS,
        "VOLUME_TEST",
        StrategyConfig(
            timeframe="1D"
        )
    )

    monkeypatch.setattr(
        scanner_engine,
        "has_current_candle_sequence",
        lambda **kwargs: True
    )

    data = market_data.copy()

    data.loc[
        data.index[-1],
        "Volume"
    ] = latest_volume

    signal = Signal(
        symbol="TEST.IS",
        strategy="VOLUME_TEST",
        timeframe="1D",
        price=100.0,
        candle_date=(
            data.index[-2].to_pydatetime()
        )
    )

    result = scanner_engine.update_final_signal_context(
        signal=signal,
        latest_data=data,
        now=now
    )

    assert result.signal_age == 1

    assert result.current_price == 100.0

    assert result.is_valid is expected_validity