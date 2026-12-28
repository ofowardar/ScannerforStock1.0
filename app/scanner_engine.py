import pandas as pd

from app.symbol_provider import get_index_symbols

from app.indicator_engine import (
    calculate_rsi,
    calculate_macd
)

from app.market_data_provider import (
    fetch_yfinance_data
)

from app.candle_utils import (
    filter_closed_candles,
    get_open_candle,
    has_current_candle_sequence
)

from app.strategy_engine import (
    check_latest_crossover,
    find_recent_confirmed_signal,
    recheck_early_signal,
    get_valid_close_series,
    evaluate_strategy_conditions,
    check_evaluation_validity
)

from app.strategy_config import STRATEGY_CONFIGS

from app.timeframe_config import TIMEFRAME_CONFIGS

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

            evaluation = evaluate_strategy_conditions(
                strategy=signal.strategy,
                data=latest_data
            )

            is_valid = check_evaluation_validity(
                evaluation=evaluation,
                signal_position=position,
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
    """Scan configured strategies using shared market data."""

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
        signal
        for signal in (pending_signals or [])
        if signal.symbol == symbol
        and signal.signal_status == SignalStatus.EARLY
    ]

    final_signals: list[Signal] = []

    early_signals: list[Signal] = []

    closed_data_map: dict[
        str, pd.DataFrame
    ] = {}

    intrabar_data_map: dict[
        str, pd.DataFrame
    ] = {}

    latest_data_map: dict[
        str, pd.DataFrame
    ] = {}

    attempted_timeframes: set[str] = set()

    daily_snapshot = pd.DataFrame()

    # Capture enabled strategy configurations.
    active_strategies = {
        strategy: config
        for strategy, config in STRATEGY_CONFIGS.items()
        if config.enabled
    }

    def load_timeframe(
        timeframe: str
    ) -> None:
        """Fetch and cache a timeframe at most once."""

        nonlocal daily_snapshot

        if timeframe in attempted_timeframes:

            return

        attempted_timeframes.add(timeframe)

        timeframe_config = TIMEFRAME_CONFIGS.get(
            timeframe
        )

        if timeframe_config is None:

            print(
                f"[TIMEFRAME ERROR] "
                f"{symbol} | Unsupported timeframe: "
                f"{timeframe}"
            )

            return

        # Daily data must be loaded before timeframe
        # reconstruction requests.
        if (
            timeframe_config.requires_daily_snapshot
            and timeframe != "1D"
        ):

            load_timeframe("1D")

        if timeframe == "1D":

            (
                closed_data,
                intrabar_data,
                daily_snapshot
            ) = fetch_candle_snapshot(
                symbol=symbol,
                period=timeframe_config.period,
                interval=timeframe_config.interval,
                timeframe=timeframe,
                now=now
            )

        else:

            closed_data, intrabar_data = (
                fetch_candle_data(
                    symbol=symbol,
                    period=timeframe_config.period,
                    interval=timeframe_config.interval,
                    timeframe=timeframe,
                    now=now,
                    daily_data=(
                        daily_snapshot
                        if timeframe_config.requires_daily_snapshot
                        else None
                    )
                )
            )

        closed_data_map[timeframe] = closed_data

        intrabar_data_map[timeframe] = intrabar_data

        latest_data_map[timeframe] = (
            intrabar_data
            if not intrabar_data.empty
            else closed_data
        )

    # Daily and weekly data are also needed
    # for multi-timeframe enrichment.
    required_timeframes = list(
        dict.fromkeys(
            ["1D", "1W"]
            + [
                config.timeframe
                for config in active_strategies.values()
            ]
            + [
                signal.timeframe
                for signal in pending_signals
            ]
        )
    )

    # Load required data once per timeframe.
    for timeframe in required_timeframes:

        load_timeframe(timeframe)

    if not any(
        not data.empty
        for data in latest_data_map.values()
    ):

        raise ValueError(
            f"No daily or weekly data available for {symbol}"
        )

    # Evaluate enabled strategies dynamically.
    for strategy, config in active_strategies.items():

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
    # through their dedicated lifecycle.
    final_signals = [
        signal
        for signal in final_signals
        if (
            signal.strategy,
            signal.timeframe,
            signal.candle_date.isoformat()
        ) not in pending_keys
    ]

    # Pending signals are independent of the
    # enabled/disabled strategy settings.
    for pending_signal in pending_signals:

        closed_data = closed_data_map.get(
            pending_signal.timeframe
        )

        if (
            closed_data is None
            or closed_data.empty
        ):

            continue

        try:

            result = recheck_early_signal(
                pending_signal,
                closed_data
            )

        except Exception as exc:

            print(
                f"[RECHECK ERROR] "
                f"{symbol} | "
                f"{pending_signal.strategy}: {exc}"
            )

            continue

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

    # Monthly data is fetched only when required,
    # unless already loaded by a strategy.
    load_timeframe("1M")

    # Confirmed signals use closed-candle indicators.
    final_signals = enrich_signals(
        final_signals,
        closed_data_map.get(
            "1D", pd.DataFrame()
        ),
        closed_data_map.get(
            "1W", pd.DataFrame()
        ),
        closed_data_map.get(
            "1M", pd.DataFrame()
        )
    )

    # Early signals use the latest evaluable indicators.
    early_signals = enrich_signals(
        early_signals,
        latest_data_map.get(
            "1D", pd.DataFrame()
        ),
        latest_data_map.get(
            "1W", pd.DataFrame()
        ),
        latest_data_map.get(
            "1M", pd.DataFrame()
        )
    )

    return final_signals + early_signals


def scan_index(
    index: str,
    pending_signals: list[Signal] | None = None
) -> list[Signal]:

    symbols = get_index_symbols(index)

    pending_by_symbol: dict[
        str, list[Signal]
    ] = {}

    for signal in pending_signals or []:

        if signal.signal_status != SignalStatus.EARLY:

            continue

        pending_by_symbol.setdefault(
            signal.symbol,
            []
        ).append(signal)

    symbols = list(
        dict.fromkeys(
            list(symbols)
            + list(pending_by_symbol)
        )
    )

    all_signals: list[Signal] = []

    failed_symbols: dict[str, str] = {}

    total_symbols = len(symbols)

    print(f"Scanning index: {index}")

    print(f"Total symbols: {total_symbols}")

    for i, symbol in enumerate(
        symbols,
        start=1
    ):

        print(
            f"[{i}/{total_symbols}] "
            f"Scanning {symbol}..."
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

            print(
                f"[ERROR] {symbol}: {exc}"
            )

            continue

    print("\nScan Summary")

    print(
        f"Total symbols: {total_symbols}"
    )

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