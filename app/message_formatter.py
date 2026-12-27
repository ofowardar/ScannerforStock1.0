from app.models import Signal, MACDValues, SignalStatus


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


def format_macd(values: MACDValues | None) -> str:
    """Format MACD line and histogram."""

    if values is None:
        values = MACDValues()

    macd = format_macd_status(values.macd)

    histogram = format_macd_status(
        values.histogram
    )

    return f"MACD {macd} | Histogram {histogram}"


def format_timeframe(timeframe: str) -> str:
    """Format timeframe with its Turkish label."""

    label = TIMEFRAME_LABELS.get(timeframe)

    if label is None:
        return timeframe

    return f"{timeframe} ({label})"


def format_candle_date(signal: Signal) -> str:
    """Format candle date according to its timeframe."""

    if signal.timeframe in ("1H", "4H"):

        return signal.candle_date.strftime(
            "%d.%m.%Y %H:%M"
        )

    return signal.candle_date.strftime(
        "%d.%m.%Y"
    )


def format_signal_message(signal: Signal) -> str:
    """Convert a trading signal into a Telegram message."""

    title = STRATEGY_TITLES.get(
        signal.strategy,
        signal.strategy
    )

    symbol = signal.symbol.removesuffix(".IS")

    timeframe = format_timeframe(
        signal.timeframe
    )

    candle_date = format_candle_date(signal)

    signal_status = SIGNAL_STATUS_LABELS[
        signal.signal_status
    ]

    candle_status = CANDLE_STATUS_LABELS[
        signal.signal_status
    ]

    price_label = (
        "Tarama fiyatı"
        if signal.signal_status == SignalStatus.EARLY
        else "Kapanış fiyatı"
    )

    message = (
        f"🚨 {title}\n"
        f"#{symbol} | {timeframe}\n\n"

        f"{signal_status}\n"
        f"{candle_status}\n\n"

        "📊 MTF RSI (14)\n"
        f"Günlük: {format_rsi(signal.rsi_daily)}\n"
        f"Haftalık: {format_rsi(signal.rsi_weekly)}\n"
        f"Aylık: {format_rsi(signal.rsi_monthly)}\n\n"

        "📈 MTF MACD (12,26,9)\n"
        f"Günlük: {format_macd(signal.macd_daily)}\n"
        f"Haftalık: {format_macd(signal.macd_weekly)}\n"
        f"Aylık: {format_macd(signal.macd_monthly)}\n\n"

        f"💰 {price_label}: {signal.price:.2f} TL\n"
        f"📅 Mum başlangıcı: {candle_date}"
    )

    return message