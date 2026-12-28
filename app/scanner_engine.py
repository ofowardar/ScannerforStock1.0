import pandas as pd

from app.symbol_provider import get_index_symbols
from app.indicator_engine import calculate_rsi, calculate_macd
from app.market_data_provider import fetch_yfinance_data

from app.candle_utils import (
    filter_closed_candles,
    get_open_candle,
    has_current_candle_sequence
)

from app.strategy_engine import (
    check_latest_crossover,
    find_recent_confirmed_signal,
    recheck_early_signal,
    resolve_strategy_series,
    get_valid_close_series,
    check_signal_validity
)

from app.strategy_config import STRATEGY_CONFIGS

from app.models import (
    Signal,
    MACDValues,
    SignalStatus
)


def get_latest_rsi(
    data: pd.DataFrame,
    period: int = 14
) -> float | None:

    if data.empty:
        return None

    rsi = calculate_rsi(
        data["Close"],
        period
    )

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

    macd_data = calculate_macd(
        data["Close"]
    )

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


def evaluate_strategy(
    symbol: str,
    strategy: str,
    closed_data: pd.DataFrame,
    intrabar_data: pd.DataFrame,
    now: pd.Timestamp
) -> tuple[Signal | None, Signal | None]:
    """Evaluate historical and open-candle signals."""

    config = STRATEGY_CONFIGS.get(strategy)

    if config is None or not config.enabled:

        return None, None

    timeframe = config.timeframe

    latest_data = (
        intrabar_data
        if not intrabar_data.empty
        else closed_data
    )

    if latest_data.empty:

        return None, None

    confirmed_signal = None
    early_signal = None

    # Include the candle before the lookback window,
    # plus the current open candle when available.
    required_periods = (
        config.closed_lookback + 1
        + int(not intrabar_data.empty)
    )

    try:

        if has_current_candle_sequence(
            data=latest_data,
            timeframe=timeframe,
            now=now,
            required_periods=required_periods
        ):

            confirmed_signal = (
                find_recent_confirmed_signal(
                    symbol=symbol,
                    strategy=strategy,
                    closed_data=closed_data,
                    latest_data=latest_data
                )
            )

        if (
            config.detect_intrabar
            and not intrabar_data.empty
            and has_current_candle_sequence(
                data=intrabar_data,
                timeframe=timeframe,
                now=now,
                required_periods=2
            )
        ):

            early_signal = check_latest_crossover(
                symbol=symbol,
                strategy=strategy,
                data=intrabar_data,
                signal_status=SignalStatus.EARLY
            )

    except Exception as exc:

        print(
            f"[STRATEGY ERROR] "
            f"{symbol} | {strategy}: {exc}"
        )

    return confirmed_signal, early_signal


def update_final_signal_context(
    signal: Signal,
    latest_data: pd.DataFrame,
    now: pd.Timestamp
) -> Signal:
    """Attach current context to a finalized signal."""

    close = get_valid_close_series(
        latest_data
    )

    if close is None:

        return signal

    candle_date = pd.Timestamp(
        signal.candle_date
    )

    if (
        (close.index.tz is None)
        != (candle_date.tzinfo is None)
    ):

        return signal

    if candle_date not in close.index:

        return signal

    position = close.index.get_loc(
        candle_date
    )

    signal_age = len(close) - 1 - position

    try:

        if not has_current_candle_sequence(
            data=latest_data,
            timeframe=signal.timeframe,
            now=now,
            required_periods=signal_age + 1
        ):

            return signal

        if (
            signal.signal_status
            == SignalStatus.INVALIDATED
        ):

            is_valid = False

        else:

            config = STRATEGY_CONFIGS.get(
                signal.strategy
            )

            if config is None:

                return signal

            series_a, series_b = (
                resolve_strategy_series(
                    signal.strategy,
                    close
                )
            )

            is_valid = check_signal_validity(
                series_a=series_a,
                series_b=series_b,
                crossover_position=position,
                require_continuous_validity=(
                    config.require_continuous_validity
                )
            )

        signal.signal_age = signal_age

        signal.current_price = float(
            close.iloc[-1]
        )

        signal.is_valid = is_valid

    except Exception as exc:

        print(
            f"[CONTEXT ERROR] "
            f"{signal.symbol}: {exc}"
        )

    return signal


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

    # Fetch daily data once.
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

    closed_data_map = {
        "1D": daily_closed,
        "1W": weekly_closed
    }

    intrabar_data_map = {
        "1D": daily_intrabar,
        "1W": weekly_intrabar
    }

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

    latest_data_map = {
        "1D": daily_latest,
        "1W": weekly_latest
    }

    # Evaluate all configured strategies.
    for strategy, config in STRATEGY_CONFIGS.items():

        if not config.enabled:

            continue

        closed_data = closed_data_map.get(
            config.timeframe
        )

        intrabar_data = intrabar_data_map.get(
            config.timeframe
        )

        if (
            closed_data is None
            or intrabar_data is None
        ):

            continue

        confirmed_signal, early_signal = (
            evaluate_strategy(
                symbol=symbol,
                strategy=strategy,
                closed_data=closed_data,
                intrabar_data=intrabar_data,
                now=now
            )
        )

        if confirmed_signal is not None:

            final_signals.append(
                confirmed_signal
            )

        if early_signal is not None:

            early_signals.append(
                early_signal
            )

    pending_keys = {
        (
            signal.strategy,
            signal.timeframe,
            signal.candle_date.isoformat()
        )
        for signal in pending_signals
    }

    # Existing early signals must be finalized
    # through their dedicated lifecycle process.
    final_signals = [
        signal for signal in final_signals
        if (
            signal.strategy,
            signal.timeframe,
            signal.candle_date.isoformat()
        ) not in pending_keys
    ]

    # Pending rechecks are independent of lookback
    # and strategy enabled/disabled settings.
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

            latest_data = latest_data_map.get(
                pending_signal.timeframe
            )

            if latest_data is not None:

                result = update_final_signal_context(
                    signal=result,
                    latest_data=latest_data,
                    now=now
                )

            final_signals.append(result)

    if not final_signals and not early_signals:

        return []

    # Fetch monthly data only when required.
    monthly_closed, monthly_intrabar = (
        fetch_candle_data(
            symbol=symbol,
            period="5y",
            interval="1mo",
            timeframe="1M",
            now=now,
            daily_data=daily_snapshot
        )
    )

    monthly_latest = (
        monthly_intrabar
        if not monthly_intrabar.empty
        else monthly_closed
    )

    # Confirmed signals retain closed-candle indicators.
    final_signals = enrich_signals(
        final_signals,
        daily_closed,
        weekly_closed,
        monthly_closed
    )

    # Early signals use the latest evaluable indicators.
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

    print(
        f"Failed scans: {len(failed_symbols)}"
    )

    print(
        f"Total signals: {len(all_signals)}"
    )

    if failed_symbols:

        print("\nFailed symbols:")

        for symbol, error in failed_symbols.items():

            print(f"- {symbol}: {error}")

    return all_signals