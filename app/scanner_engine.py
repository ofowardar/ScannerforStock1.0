import pandas as pd

from app.symbol_provider import get_index_symbols
from app.indicator_engine import calculate_rsi, calculate_macd
from app.market_data_provider import fetch_yfinance_data

from app.candle_utils import (
    filter_closed_candles,
    get_open_candle
)

from app.strategy_engine import (
    check_daily_ema_crossover,
    check_weekly_wma_crossover,
    recheck_early_signal
)

from app.models import Signal, MACDValues, SignalStatus


def get_latest_rsi(
    data: pd.DataFrame,
    period: int = 14
) -> float | None:

    if data.empty:
        return None

    rsi = calculate_rsi(data["Close"], period)

    latest_rsi = rsi.iloc[-1]

    if pd.isna(latest_rsi):
        return None

    return float(latest_rsi)


def calculate_mtf_rsi(
    daily_data: pd.DataFrame,
    weekly_data: pd.DataFrame,
    monthly_data: pd.DataFrame
) -> dict[str, float | None]:

    return {
        "1D": get_latest_rsi(daily_data),
        "1W": get_latest_rsi(weekly_data),
        "1M": get_latest_rsi(monthly_data)
    }


def get_latest_macd(
    data: pd.DataFrame
) -> MACDValues:

    if data.empty:
        return MACDValues()

    macd_data = calculate_macd(data["Close"])

    latest = macd_data.iloc[-1]

    return MACDValues(
        macd=(
            float(latest["MACD"])
            if pd.notna(latest["MACD"])
            else None
        ),
        signal=(
            float(latest["MACD_SIGNAL"])
            if pd.notna(latest["MACD_SIGNAL"])
            else None
        ),
        histogram=(
            float(latest["MACD_HISTOGRAM"])
            if pd.notna(latest["MACD_HISTOGRAM"])
            else None
        )
    )


def calculate_mtf_macd(
    daily_data: pd.DataFrame,
    weekly_data: pd.DataFrame,
    monthly_data: pd.DataFrame
) -> dict[str, MACDValues]:

    return {
        "1D": get_latest_macd(daily_data),
        "1W": get_latest_macd(weekly_data),
        "1M": get_latest_macd(monthly_data)
    }


def enrich_signals(
    signals: list[Signal],
    daily_data: pd.DataFrame,
    weekly_data: pd.DataFrame,
    monthly_data: pd.DataFrame
) -> list[Signal]:

    if not signals:
        return signals

    mtf_rsi = calculate_mtf_rsi(
        daily_data,
        weekly_data,
        monthly_data
    )

    mtf_macd = calculate_mtf_macd(
        daily_data,
        weekly_data,
        monthly_data
    )

    for signal in signals:

        signal.rsi_daily = mtf_rsi["1D"]
        signal.rsi_weekly = mtf_rsi["1W"]
        signal.rsi_monthly = mtf_rsi["1M"]

        signal.macd_daily = mtf_macd["1D"]
        signal.macd_weekly = mtf_macd["1W"]
        signal.macd_monthly = mtf_macd["1M"]

    return signals


def fetch_candle_snapshot(
    symbol: str,
    period: str,
    interval: str,
    timeframe: str,
    now: pd.Timestamp,
    daily_data: pd.DataFrame | None = None
) -> tuple[
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame
]:
    """Return closed, intrabar and unfiltered market data."""

    try:

        data = fetch_yfinance_data(
            symbol=symbol,
            period=period,
            interval=interval,
            now=now,
            daily_data=daily_data
        )

        if data.empty:
            raise ValueError(
                "No market data available."
            )

        data = data.sort_index()

        if data.index.has_duplicates:
            raise ValueError(
                "Duplicate candle timestamps."
            )

        closed_data = filter_closed_candles(
            data,
            timeframe=timeframe,
            now=now
        )

        open_candle = get_open_candle(
            data,
            timeframe=timeframe,
            now=now
        )

        if open_candle.empty:

            intrabar_data = data.iloc[:0].copy()

        else:

            intrabar_data = data.copy()

        return (
            closed_data,
            intrabar_data,
            data.copy()
        )

    except Exception as exc:

        print(
            f"[ERROR] {symbol} | {timeframe}: {exc}"
        )

        return (
            pd.DataFrame(),
            pd.DataFrame(),
            pd.DataFrame()
        )


def fetch_candle_data(
    symbol: str,
    period: str,
    interval: str,
    timeframe: str,
    now: pd.Timestamp,
    daily_data: pd.DataFrame | None = None
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fetch closed and intrabar candle data."""

    closed_data, intrabar_data, _ = (
        fetch_candle_snapshot(
            symbol=symbol,
            period=period,
            interval=interval,
            timeframe=timeframe,
            now=now,
            daily_data=daily_data
        )
    )

    return closed_data, intrabar_data


def fetch_closed_data(
    symbol: str,
    period: str,
    interval: str,
    timeframe: str,
    now: pd.Timestamp
) -> pd.DataFrame:

    closed_data, _ = fetch_candle_data(
        symbol=symbol,
        period=period,
        interval=interval,
        timeframe=timeframe,
        now=now
    )

    return closed_data


def scan_symbol(
    symbol: str,
    now: pd.Timestamp | None = None,
    pending_signals: list[Signal] | None = None
) -> list[Signal]:

    if now is None:

        now = pd.Timestamp.now(tz="UTC")

    else:

        now = pd.Timestamp(now)

    if now.tzinfo is None:

        raise ValueError(
            "Current time must be timezone-aware."
        )

    now = now.tz_convert("UTC")

    pending_signals = [
        signal for signal in (pending_signals or [])
        if signal.symbol == symbol
        and signal.signal_status == SignalStatus.EARLY
    ]

    final_signals: list[Signal] = []
    early_signals: list[Signal] = []

    # Fetch daily data only once.
    (
        daily_closed,
        daily_intrabar,
        daily_snapshot
    ) = fetch_candle_snapshot(
        symbol=symbol,
        period="1y",
        interval="1d",
        timeframe="1D",
        now=now
    )

    # Reuse daily snapshot for weekly reconstruction.
    weekly_closed, weekly_intrabar = fetch_candle_data(
        symbol=symbol,
        period="2y",
        interval="1wk",
        timeframe="1W",
        now=now,
        daily_data=daily_snapshot
    )

    if (
        daily_closed.empty
        and daily_intrabar.empty
        and weekly_closed.empty
        and weekly_intrabar.empty
    ):

        raise ValueError(
            f"No daily or weekly data available for {symbol}"
        )

    # Confirmed daily signals
    if not daily_closed.empty:

        signal = check_daily_ema_crossover(
            symbol,
            daily_closed,
            signal_status=SignalStatus.CONFIRMED
        )

        if signal is not None:

            final_signals.append(signal)

    # Confirmed weekly signals
    if not weekly_closed.empty:

        signal = check_weekly_wma_crossover(
            symbol,
            weekly_closed,
            signal_status=SignalStatus.CONFIRMED
        )

        if signal is not None:

            final_signals.append(signal)

    # Early daily signals
    if not daily_intrabar.empty:

        signal = check_daily_ema_crossover(
            symbol,
            daily_intrabar,
            signal_status=SignalStatus.EARLY
        )

        if signal is not None:

            early_signals.append(signal)

    # Early weekly signals
    if not weekly_intrabar.empty:

        signal = check_weekly_wma_crossover(
            symbol,
            weekly_intrabar,
            signal_status=SignalStatus.EARLY
        )

        if signal is not None:

            early_signals.append(signal)

    pending_keys = {
        (
            signal.strategy,
            signal.timeframe,
            signal.candle_date.isoformat()
        )
        for signal in pending_signals
    }

    final_signals = [
        signal for signal in final_signals
        if (
            signal.strategy,
            signal.timeframe,
            signal.candle_date.isoformat()
        ) not in pending_keys
    ]

    closed_data_map = {
        "1D": daily_closed,
        "1W": weekly_closed
    }

    # Recheck existing early signals.
    for pending_signal in pending_signals:

        closed_data = closed_data_map.get(
            pending_signal.timeframe
        )

        if closed_data is None or closed_data.empty:

            continue

        result = recheck_early_signal(
            pending_signal,
            closed_data
        )

        if result is not None:

            final_signals.append(result)

    if not final_signals and not early_signals:

        return []

    # Reuse the same daily snapshot for monthly data.
    monthly_closed, monthly_intrabar = fetch_candle_data(
        symbol=symbol,
        period="5y",
        interval="1mo",
        timeframe="1M",
        now=now,
        daily_data=daily_snapshot
    )

    final_signals = enrich_signals(
        final_signals,
        daily_closed,
        weekly_closed,
        monthly_closed
    )

    daily_latest = (
        daily_intrabar
        if not daily_intrabar.empty
        else daily_closed
    )

    weekly_latest = (
        weekly_intrabar
        if not weekly_intrabar.empty
        else weekly_closed
    )

    monthly_latest = (
        monthly_intrabar
        if not monthly_intrabar.empty
        else monthly_closed
    )

    early_signals = enrich_signals(
        early_signals,
        daily_latest,
        weekly_latest,
        monthly_latest
    )

    return final_signals + early_signals


def scan_index(
    index: str,
    pending_signals: list[Signal] | None = None
) -> list[Signal]:

    symbols = get_index_symbols(index)

    pending_by_symbol: dict[str, list[Signal]] = {}

    for signal in pending_signals or []:

        if signal.signal_status != SignalStatus.EARLY:

            continue

        pending_by_symbol.setdefault(
            signal.symbol,
            []
        ).append(signal)

    symbols = list(
        dict.fromkeys(
            list(symbols) + list(pending_by_symbol)
        )
    )

    all_signals: list[Signal] = []
    failed_symbols: dict[str, str] = {}

    total_symbols = len(symbols)

    print(f"Scanning index: {index}")
    print(f"Total symbols: {total_symbols}")

    for i, symbol in enumerate(symbols, start=1):

        print(
            f"[{i}/{total_symbols}] Scanning {symbol}..."
        )

        try:

            symbol_pending = pending_by_symbol.get(
                symbol,
                []
            )

            if symbol_pending:

                signals = scan_symbol(
                    symbol,
                    pending_signals=symbol_pending
                )

            else:

                signals = scan_symbol(symbol)

            all_signals.extend(signals)

        except Exception as exc:

            failed_symbols[symbol] = str(exc)

            print(f"[ERROR] {symbol}: {exc}")

            continue

    print("\nScan Summary")
    print(f"Total symbols: {total_symbols}")

    print(
        f"Successful scans: "
        f"{total_symbols - len(failed_symbols)}"
    )

    print(f"Failed scans: {len(failed_symbols)}")
    print(f"Total signals: {len(all_signals)}")

    if failed_symbols:

        print("\nFailed symbols:")

        for symbol, error in failed_symbols.items():

            print(f"- {symbol}: {error}")

    return all_signals