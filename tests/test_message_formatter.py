
from datetime import datetime

import pytest

from app.models import Signal, MACDValues
from app.message_formatter import (
    format_rsi,
    format_macd_status,
    format_macd,
    format_signal_message
)


@pytest.mark.parametrize(
    "value, expected",
    [
        (73.35, "🟢 73.35"),
        (46.94, "🔴 46.94"),
        (50.0, "⚪ 50.00"),
        (None, "⚫ Yetersiz veri")
    ]
)
def test_format_rsi(value, expected):
    assert format_rsi(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        (0.25, "🟢 Pozitif"),
        (-0.25, "🔴 Negatif"),
        (0.0, "⚪ Nötr"),
        (None, "⚫ Yetersiz veri")
    ]
)
def test_format_macd_status(value, expected):
    assert format_macd_status(value) == expected


def test_format_macd():

    values = MACDValues(
        macd=0.25,
        signal=0.50,
        histogram=-0.25
    )

    result = format_macd(values)

    assert result == (
        "MACD 🟢 Pozitif | Histogram 🔴 Negatif"
    )


def test_format_macd_missing_data():

    result = format_macd(None)

    assert result == (
        "MACD ⚫ Yetersiz veri | "
        "Histogram ⚫ Yetersiz veri"
    )


def test_format_weekly_wma_signal():

    signal = Signal(
        symbol="ISCTR.IS",
        strategy="WMA_20_CROSSOVER",
        timeframe="1W",
        price=13.60,
        candle_date=datetime(2026, 12, 21),
        rsi_daily=73.35,
        rsi_weekly=54.82,
        rsi_monthly=46.94,
        macd_daily=MACDValues(
            macd=0.0453,
            histogram=0.2818
        )
    )

    message = format_signal_message(signal)

    assert "WMA(20) YUKARI KESİŞİM" in message
    assert "#ISCTR | 1W" in message
    assert ".IS" not in message
    assert "KAPANIŞ ONAYLANDI" in message
    assert "Günlük: 🟢 73.35" in message
    assert "Haftalık: 🟢 54.82" in message
    assert "Aylık: 🔴 46.94" in message
    assert "MACD 🟢 Pozitif" in message
    assert "13.60 TL" in message
    assert "21.12.2026" in message


def test_format_daily_ema_signal():

    signal = Signal(
        symbol="THYAO.IS",
        strategy="EMA_5_21_CROSSOVER",
        timeframe="1D",
        price=337.25,
        candle_date=datetime(2026, 12, 25)
    )

    message = format_signal_message(signal)

    assert "EMA(5/21) YUKARI KESİŞİM" in message
    assert "#THYAO | 1D" in message
    assert "337.25 TL" in message
    assert "25.12.2026" in message
    assert "⚫ Yetersiz veri" in message
