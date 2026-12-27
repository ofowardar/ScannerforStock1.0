import yfinance as yf
import pandas as pd

#YFinance Data Option
def fetch_yfinance_data(
    symbol: str,
    period: str = "1y",
    interval: str = "1d"
) -> pd.DataFrame:
    """Fetch historical OHLCV data from Yahoo Finance."""

    data = yf.download(
        tickers=symbol,
        period=period,
        interval=interval,
        auto_adjust=False,
        progress=False,
        multi_level_index=False
    )
    if not validate_market_data(data):
        raise ValueError(f"Invalid market data for {symbol}")
    
    data = data[["Open", "High", "Low", "Close", "Volume"]]

    return data


def validate_market_data(data: pd.DataFrame) -> bool:
    """Validate historical OHLCV data."""
    required_columns = {"Open","High","Low","Close","Volume"}

    if data is None or data.empty:
        return False

    if not required_columns.issubset(data.columns):
        return False

    if data[list(required_columns)].isna().any().any():
        return False

    return True

