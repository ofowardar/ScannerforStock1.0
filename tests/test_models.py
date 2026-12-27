from datetime import datetime

import pytest

from app.models import Signal, SignalStatus


def test_signal_default_status():
    signal = Signal(
        symbol="THYAO",
        strategy="WMA20_CROSS",
        timeframe="1W",
        price=305.50,
        candle_date=datetime(2026, 12, 28)
    )

    assert signal.signal_status == SignalStatus.CONFIRMED


@pytest.mark.parametrize(
    "status",
    [
        SignalStatus.EARLY,
        SignalStatus.CONFIRMED,
        SignalStatus.INVALIDATED,
    ]
)
def test_signal_custom_status(status):
    signal = Signal(
        symbol="THYAO",
        strategy="WMA20_CROSS",
        timeframe="1W",
        price=305.50,
        candle_date=datetime(2026, 12, 28),
        signal_status=status
    )

    assert signal.signal_status == status


@pytest.mark.parametrize(
    "status, expected_value",
    [
        (SignalStatus.EARLY, "EARLY"),
        (SignalStatus.CONFIRMED, "CONFIRMED"),
        (SignalStatus.INVALIDATED, "INVALIDATED"),
    ]
)
def test_signal_status_value(status, expected_value):
    assert status.value == expected_value
    assert status == expected_value