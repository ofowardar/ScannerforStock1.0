from datetime import datetime

import pytest

from app.models import Signal, MACDValues, SignalStatus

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
    assert "#ISCTR | 1W (HAFTALIK)" in message
    assert ".IS" not in message

    assert "ONAYLANMIŞ SİNYAL" in message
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
    assert "#THYAO | 1D (GÜNLÜK)" in message
    assert "337.25 TL" in message
    assert "25.12.2026" in message
    assert "⚫ Yetersiz veri" in message


@pytest.mark.parametrize(
    "status, expected_status, expected_candle, expected_price",
    [
        (
            SignalStatus.EARLY,
            "🟡 ERKEN SİNYAL",
            "MUM KAPANIŞI BEKLENİYOR",
            "Tarama fiyatı"
        ),
        (
            SignalStatus.CONFIRMED,
            "🟢 ONAYLANMIŞ SİNYAL",
            "KAPANIŞ ONAYLANDI",
            "Kapanış fiyatı"
        ),
        (
            SignalStatus.INVALIDATED,
            "🔴 GEÇERSİZ SİNYAL",
            "KAPANIŞTA KESİŞİM KOŞULU SAĞLANMADI",
            "Kapanış fiyatı"
        )
    ]
)
def test_format_signal_status(
    status,
    expected_status,
    expected_candle,
    expected_price
):
    signal = Signal(
        symbol="ISCTR.IS",
        strategy="WMA_20_CROSSOVER",
        timeframe="1W",
        price=13.60,
        candle_date=datetime(2026, 12, 21),
        signal_status=status
    )

    message = format_signal_message(signal)

    assert expected_status in message
    assert expected_candle in message

    assert f"{expected_price}: 13.60 TL" in message

    if status == SignalStatus.EARLY:

        assert "KAPANIŞ ONAYLANDI" not in message
        assert "Kapanış fiyatı" not in message

    elif status == SignalStatus.CONFIRMED:

        assert "ERKEN SİNYAL" not in message
        assert "GEÇERSİZ SİNYAL" not in message

    elif status == SignalStatus.INVALIDATED:

        assert "KAPANIŞ ONAYLANDI" not in message
        assert "ONAYLANMIŞ SİNYAL" not in message


@pytest.mark.parametrize(
    "timeframe, expected_timeframe, expected_date",
    [
        (
            "1H",
            "1H (SAATLİK)",
            "28.12.2026 10:00"
        ),
        (
            "4H",
            "4H (4 SAATLİK)",
            "28.12.2026 10:00"
        ),
        (
            "1D",
            "1D (GÜNLÜK)",
            "28.12.2026"
        ),
        (
            "1W",
            "1W (HAFTALIK)",
            "28.12.2026"
        ),
        (
            "1M",
            "1M (AYLIK)",
            "28.12.2026"
        )
    ]
)
def test_format_timeframe_and_candle_date(
    timeframe,
    expected_timeframe,
    expected_date
):
    signal = Signal(
        symbol="THYAO.IS",
        strategy="TEST_STRATEGY",
        timeframe=timeframe,
        price=300.0,
        candle_date=datetime(
            2026, 12, 28, 10, 0
        )
    )

    message = format_signal_message(signal)

    assert expected_timeframe in message

    candle_date_line = message.splitlines()[-1]

    assert candle_date_line == (
        f"📅 Mum başlangıcı: {expected_date}"
    )


def test_format_unknown_strategy_and_timeframe():

    signal = Signal(
        symbol="TEST.IS",
        strategy="CUSTOM_STRATEGY",
        timeframe="CUSTOM",
        price=100.0,
        candle_date=datetime(2026, 12, 28)
    )

    message = format_signal_message(signal)

    assert "CUSTOM_STRATEGY" in message
    assert "#TEST | CUSTOM" in message