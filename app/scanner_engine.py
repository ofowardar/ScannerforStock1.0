
import pandas as pd
from app.symbol_provider import get_index_symbols
from app.indicator_engine import calculate_rsi, calculate_macd
from app.market_data_provider import fetch_yfinance_data
from app.candle_utils import filter_closed_candles
from app.strategy_engine import (
    check_daily_ema_crossover,
    check_weekly_wma_crossover
)
from app.models import Signal, MACDValues


def get_latest_rsi(
    data: pd.DataFrame,
    period: int = 14
) -> float | None:
    """Return the latest valid RSI value."""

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
    """Calculate RSI across multiple timeframes."""

    return {
        "1D": get_latest_rsi(daily_data),
        "1W": get_latest_rsi(weekly_data),
        "1M": get_latest_rsi(monthly_data)
    }


def get_latest_macd(
    data: pd.DataFrame
) -> MACDValues:
    """Return the latest MACD values."""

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
    """Calculate MACD across multiple timeframes."""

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
    """Enrich signals with MTF RSI and MTF MACD."""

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

        # Multi-Timeframe RSI
        signal.rsi_daily = mtf_rsi["1D"]
        signal.rsi_weekly = mtf_rsi["1W"]
        signal.rsi_monthly = mtf_rsi["1M"]

        # Multi-Timeframe MACD
        signal.macd_daily = mtf_macd["1D"]
        signal.macd_weekly = mtf_macd["1W"]
        signal.macd_monthly = mtf_macd["1M"]

    return signals


def fetch_closed_data(
    symbol: str,
    period: str,
    interval: str,
    timeframe: str,
    now: pd.Timestamp
) -> pd.DataFrame:
    """Safely fetch and filter closed market data."""

    try:
        data = fetch_yfinance_data(
            symbol=symbol,
            period=period,
            interval=interval
        )

        data = filter_closed_candles(
            data,
            timeframe=timeframe,
            now=now
        )

        if data.empty:
            raise ValueError("No closed candles available.")

        return data

    except Exception as exc:

        print(f"[ERROR] {symbol} | {timeframe}: {exc}")

        return pd.DataFrame()





def scan_symbol(symbol: str) -> list[Signal]:
    """Scan a symbol for all supported strategies."""

    signals: list[Signal] = []

    now = pd.Timestamp.now(tz="UTC")

    # Fetch closed daily data
    daily_data = fetch_closed_data(
        symbol=symbol,
        period="1y",
        interval="1d",
        timeframe="1D",
        now=now
    )

    # Fetch closed weekly data
    weekly_data = fetch_closed_data(
        symbol=symbol,
        period="2y",
        interval="1wk",
        timeframe="1W",
        now=now
    )

    # Abort if both primary timeframes failed
    if daily_data.empty and weekly_data.empty:
        raise ValueError(
            f"No daily or weekly data available for {symbol}"
        )

    # Execute daily strategy
    if not daily_data.empty:

        daily_signal = check_daily_ema_crossover(
            symbol,
            daily_data
        )

        if daily_signal is not None:
            signals.append(daily_signal)

    # Execute weekly strategy
    if not weekly_data.empty:

        weekly_signal = check_weekly_wma_crossover(
            symbol,
            weekly_data
        )

        if weekly_signal is not None:
            signals.append(weekly_signal)

    # Skip enrichment if no signals exist
    if not signals:
        return signals

    # Fetch monthly data only when necessary
    monthly_data = fetch_closed_data(
        symbol=symbol,
        period="5y",
        interval="1mo",
        timeframe="1M",
        now=now
    )

    # Enrich generated signals
    return enrich_signals(
        signals,
        daily_data,
        weekly_data,
        monthly_data
    )



def scan_index(index: str) -> list[Signal]:
    """Scan all constituent symbols of a BIST index."""

    symbols = get_index_symbols(index)

    all_signals: list[Signal] = []
    failed_symbols: dict[str, str] = {}

    total_symbols = len(symbols)

    print(f"Scanning index: {index}")
    print(f"Total symbols: {total_symbols}")

    for i, symbol in enumerate(symbols, start=1):

        print(f"[{i}/{total_symbols}] Scanning {symbol}...")

        try:
            signals = scan_symbol(symbol)

            all_signals.extend(signals)

        except Exception as exc:
            failed_symbols[symbol] = str(exc)

            print(f"[ERROR] {symbol}: {exc}")

            continue

    print("\nScan Summary")
    print(f"Total symbols: {total_symbols}")
    print(f"Successful scans: {total_symbols - len(failed_symbols)}")
    print(f"Failed scans: {len(failed_symbols)}")
    print(f"Total signals: {len(all_signals)}")

    if failed_symbols:
        print("\nFailed symbols:")

        for symbol, error in failed_symbols.items():
            print(f"- {symbol}: {error}")

    return all_signals