from datetime import datetime

import pytest

from app.models import Signal, SignalStatus


def create_signal(**kwargs):

    values = {
        "symbol": "THYAO.IS",
        "strategy": "EMA_5_21_CROSSOVER",
        "timeframe": "1D",
        "price": 100.0,
        "candle_date": datetime(2026, 12, 28)
    }

    values.update(kwargs)

    return Signal(**values)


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
        SignalStatus.INVALIDATED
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
        (SignalStatus.INVALIDATED, "INVALIDATED")
    ]
)
def test_signal_status_value(status, expected_value):

    assert status.value == expected_value
    assert status == expected_value


def test_signal_lookback_default_values():

    signal = create_signal()

    assert signal.signal_age is None
    assert signal.current_price is None
    assert signal.is_valid is None
    assert signal.price_change_pct is None


def test_signal_lookback_custom_values():

    signal = create_signal(
        signal_age=2,
        current_price=110.0,
        is_valid=True
    )

    assert signal.signal_age == 2
    assert signal.current_price == 110.0
    assert signal.is_valid is True

    assert signal.price_change_pct == pytest.approx(
        10.0
    )


@pytest.mark.parametrize(
    "price, current_price, expected",
    [
        (100.0, 110.0, 10.0),
        (100.0, 90.0, -10.0),
        (100.0, 100.0, 0.0),
        (200.0, 205.0, 2.5)
    ]
)
def test_signal_price_change_pct(
    price,
    current_price,
    expected
):

    signal = create_signal(
        price=price,
        current_price=current_price
    )

    assert signal.price_change_pct == pytest.approx(
        expected
    )


@pytest.mark.parametrize(
    "price, current_price",
    [
        (100.0, None),
        (0.0, 110.0),
        (-100.0, 110.0),
        (float("nan"), 110.0),
        (float("inf"), 110.0),
        (100.0, float("nan")),
        (100.0, float("inf")),
        (100.0, 0.0),
        (100.0, -10.0)
    ]
)
def test_signal_invalid_price_change(
    price,
    current_price
):

    signal = create_signal(
        price=price,
        current_price=current_price
    )

    assert signal.price_change_pct is None


def test_signal_price_change_updates_dynamically():

    signal = create_signal(
        price=100.0,
        current_price=105.0
    )

    assert signal.price_change_pct == pytest.approx(
        5.0
    )

    signal.current_price = 120.0

    assert signal.price_change_pct == pytest.approx(
        20.0
    )


def test_confirmed_signal_can_lose_validity():

    signal = create_signal(
        signal_status=SignalStatus.CONFIRMED,
        signal_age=2,
        current_price=95.0,
        is_valid=False
    )

    assert signal.signal_status == SignalStatus.CONFIRMED

    assert signal.is_valid is False

    assert signal.price_change_pct == pytest.approx(
        -5.0
    )