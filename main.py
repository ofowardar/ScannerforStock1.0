from app.symbol_provider import normalize_symbols,get_index_symbols
import yfinance as yf
from app.market_data_provider import fetch_yfinance_data
import pandas as pd

from app.market_data_provider import fetch_yfinance_data

symbols = ["THYAO.IS", "INVALID.IS"]

for symbol in symbols:
    try:
        data = fetch_yfinance_data(symbol)
        print(f"{symbol}: {len(data)} candles fetched.")

    except ValueError as e:
        print(f"Error: {e}")