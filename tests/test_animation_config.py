from datetime import datetime

import pytest

from app.models import Signal, SignalStatus

from app.animation_config import (
    animations_enabled,
    get_animation_path
)


@pytest.mark.parametrize(
    "strategy, stem",
    [
        (
            "EMA_5_21_CROSSOVER",
            "ema_5_21_crossover"
        ),
        (
            "WMA_20_CROSSOVER",
            "wma_20_crossover"
        )
    ]
)
@pytest.mark.parametrize(
    "status, suffix",
    [
        (SignalStatus.EARLY, "early"),
        (SignalStatus.CONFIRMED, "confirmed"),
        (SignalStatus.INVALIDATED, "invalidated")
    ]
)
def test_get_animation_path(
    tmp_path,
    strategy,
    stem,
    status,
    suffix
):

    signal = Signal(
        symbol="TEST.IS",
        strategy=strategy,
        timeframe="1D",
        price=100.0,
        candle_date=datetime(2026, 12, 28),
        signal_status=status
    )

    expected_path = (
        tmp_path / f"{stem}_{suffix}.gif"
    )

    expected_path.write_bytes(b"GIF89a")

    result = get_animation_path(
        signal,
        animation_dir=tmp_path
    )

    assert result == expected_path


def test_unknown_strategy(tmp_path):

    signal = Signal(
        symbol="TEST.IS",
        strategy="UNKNOWN_STRATEGY",
        timeframe="1D",
        price=100.0,
        candle_date=datetime(2026, 12, 28)
    )

    assert get_animation_path(
        signal,
        animation_dir=tmp_path
    ) is None


def test_missing_animation(tmp_path):

    signal = Signal(
        symbol="TEST.IS",
        strategy="EMA_5_21_CROSSOVER",
        timeframe="1D",
        price=100.0,
        candle_date=datetime(2026, 12, 28)
    )

    assert get_animation_path(
        signal,
        animation_dir=tmp_path
    ) is None


@pytest.mark.parametrize(
    "value, expected",
    [
        (None, False),
        ("true", True),
        ("1", True),
        ("yes", True),
        ("on", True),
        ("false", False),
        ("invalid", False)
    ]
)
def test_animations_enabled(
    monkeypatch,
    value,
    expected
):

    if value is None:

        monkeypatch.delenv(
            "TELEGRAM_ANIMATIONS_ENABLED",
            raising=False
        )

    else:

        monkeypatch.setenv(
            "TELEGRAM_ANIMATIONS_ENABLED",
            value
        )

    assert animations_enabled() is expected