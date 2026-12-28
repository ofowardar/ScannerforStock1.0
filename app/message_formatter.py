from math import isfinite

from app.models import (
    Signal,
    MACDValues,
    SignalStatus
)


STRATEGY_TITLES = {
    "WMA_20_CROSSOVER": "WMA(20) YUKARI KESİŞİM",
    "EMA_5_21_CROSSOVER": "EMA(5/21) YUKARI KESİŞİM"
}


TIMEFRAME_LABELS = {
    "1H": "SAATLİK",
    "4H": "4 SAATLİK",
    "1D": "GÜNLÜK",
    "1W": "HAFTALIK",
    "1M": "AYLIK"
}


SIGNAL_STATUS_LABELS = {
    SignalStatus.EARLY: "🟡 ERKEN SİNYAL",
    SignalStatus.CONFIRMED: "🟢 ONAYLANMIŞ SİNYAL",
    SignalStatus.INVALIDATED: "🔴 GEÇERSİZ SİNYAL"
}


CANDLE_STATUS_LABELS = {
    SignalStatus.EARLY: (
        "⏳ MUM KAPANIŞI BEKLENİYOR"
    ),
    SignalStatus.CONFIRMED: (
        "✓ KAPANIŞ ONAYLANDI"
    ),
    SignalStatus.INVALIDATED: (
        "✕ KAPANIŞTA KESİŞİM KOŞULU SAĞLANMADI"
    )
}


def format_rsi(value: float | None) -> str:
    """Format RSI value with its momentum status."""

    if value is None:
        return "⚫ Yetersiz veri"

    if value > 50:

        emoji = "🟢"

    elif value < 50:

        emoji = "🔴"

    else:

        emoji = "⚪"

    return f"{emoji} {value:.2f}"


def format_macd_status(value: float | None) -> str:
    """Format MACD or histogram status."""

    if value is None:
        return "⚫ Yetersiz veri"

    if value > 0:
        return "🟢 Pozitif"

    if value < 0:
        return "🔴 Negatif"

    return "⚪ Nötr"


def format_macd(
    values: MACDValues | None
) -> str:
    """Format MACD line and histogram."""

    if values is None:

        values = MACDValues()

    macd = format_macd_status(
        values.macd
    )

    histogram = format_macd_status(
        values.histogram
    )

    return f"MACD {macd} | Histogram {histogram}"


def format_timeframe(
    timeframe: str
) -> str:
    """Format timeframe with its Turkish label."""

    label = TIMEFRAME_LABELS.get(
        timeframe
    )

    if label is None:

        return timeframe

    return f"{timeframe} ({label})"


def format_candle_date(
    signal: Signal
) -> str:
    """Format candle date according to its timeframe."""

    if signal.timeframe in ("1H", "4H"):

        return signal.candle_date.strftime(
            "%d.%m.%Y %H:%M"
        )

    return signal.candle_date.strftime(
        "%d.%m.%Y"
    )


def format_signal_age(
    signal_age: int | None
) -> str:
    """Format the number of candles since the signal."""

    if signal_age is None or signal_age < 0:

        return "Bilinmiyor"

    if signal_age == 0:

        return "Bu mumda"

    return f"{signal_age} mum önce"


def format_signal_validity(
    is_valid: bool | None
) -> str:
    """Format the latest recorded technical validity."""

    if is_valid is True:

        return "🟢 SİNYAL KOŞULU DEVAM EDİYOR"

    if is_valid is False:

        return "🔴 SİNYAL KOŞULU BOZULDU"

    return "⚪ GÜNCEL KOŞUL DOĞRULANAMADI"


def format_price(
    value: float | None
) -> str:
    """Format a valid market price."""

    if (
        value is None
        or not isfinite(value)
        or value <= 0
    ):

        return "⚫ Yetersiz veri"

    return f"{value:.2f} TL"


def format_price_change(
    value: float | None
) -> str:
    """Format percentage change since the crossover."""

    if value is None or not isfinite(value):

        return (
            "⚪ Kesişimden itibaren değişim: "
            "Bilinmiyor"
        )

    rounded_value = round(value, 2)

    if rounded_value > 0:

        return (
            f"📈 Kesişimden itibaren değişim: "
            f"+%{rounded_value:.2f}"
        )

    if rounded_value < 0:

        return (
            f"📉 Kesişimden itibaren değişim: "
            f"-%{abs(rounded_value):.2f}"
        )

    return (
        "⚪ Kesişimden itibaren değişim: %0.00"
    )


def format_price_details(
    signal: Signal
) -> str:
    """Format crossover, closing and observed prices."""

    lines = []

    if signal.signal_status == SignalStatus.EARLY:

        if (
            signal.current_price is not None
            and isfinite(signal.current_price)
            and signal.current_price > 0
            and signal.current_price != signal.price
        ):

            lines.append(
                f"💰 Erken kesişim fiyatı: "
                f"{format_price(signal.price)}"
            )

            lines.append(
                f"💰 Tarama fiyatı: "
                f"{format_price(signal.current_price)}"
            )

        else:

            lines.append(
                f"💰 Tarama fiyatı: "
                f"{format_price(signal.price)}"
            )

        if signal.current_price is not None:

            lines.append(
                format_price_change(
                    signal.price_change_pct
                )
            )

    elif signal.signal_status == SignalStatus.CONFIRMED:

        is_historical = (
            signal.signal_age is not None
            and signal.signal_age > 0
        )

        price_label = (
            "Kesişim fiyatı"
            if is_historical
            else "Kapanış fiyatı"
        )

        lines.append(
            f"💰 {price_label}: "
            f"{format_price(signal.price)}"
        )

        lines.append(
            f"💰 Tarama fiyatı: "
            f"{format_price(signal.current_price)}"
        )

        lines.append(
            format_price_change(
                signal.price_change_pct
            )
        )

    else:

        # An invalidated early signal did not produce
        # a confirmed closing crossover.
        lines.append(
            f"💰 Kapanış fiyatı: "
            f"{format_price(signal.price)}"
        )

        lines.append(
            f"💰 Tarama fiyatı: "
            f"{format_price(signal.current_price)}"
        )

    return "\n".join(lines)


def format_signal_message(
    signal: Signal
) -> str:
    """Convert a trading signal into a Telegram message."""

    title = STRATEGY_TITLES.get(
        signal.strategy,
        signal.strategy
    )

    symbol = signal.symbol.removesuffix(".IS")

    timeframe = format_timeframe(
        signal.timeframe
    )

    candle_date = format_candle_date(
        signal
    )

    signal_status = SIGNAL_STATUS_LABELS[
        signal.signal_status
    ]

    candle_status = CANDLE_STATUS_LABELS[
        signal.signal_status
    ]

    signal_validity = format_signal_validity(
        signal.is_valid
    )

    signal_age = format_signal_age(
        signal.signal_age
    )

    age_label = (
        "Sinyal yaşı"
        if signal.signal_status
            == SignalStatus.INVALIDATED
        else "Kesişim"
    )

    price_details = format_price_details(
        signal
    )

    message = (
        f"🚨 {title}\n"
        f"#{symbol} | {timeframe}\n\n"

        f"{signal_status}\n"
        f"{candle_status}\n"
        f"{signal_validity}\n\n"

        f"⏳ {age_label}: {signal_age}\n\n"

        "📊 MTF RSI (14)\n"

        f"Günlük: {format_rsi(signal.rsi_daily)}\n"

        f"Haftalık: {format_rsi(signal.rsi_weekly)}\n"

        f"Aylık: {format_rsi(signal.rsi_monthly)}\n\n"

        "📈 MTF MACD (12,26,9)\n"

        f"Günlük: {format_macd(signal.macd_daily)}\n"

        f"Haftalık: {format_macd(signal.macd_weekly)}\n"

        f"Aylık: {format_macd(signal.macd_monthly)}\n\n"

        f"{price_details}\n\n"

        "ℹ️ Yaş, tarama fiyatı ve geçerlilik bilgileri "
        "kayıtlı değerlendirmeye aittir.\n"

        f"📅 Mum başlangıcı: {candle_date}"
    )

    return message