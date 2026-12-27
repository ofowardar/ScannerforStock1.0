# from app.symbol_provider import normalize_symbols,get_index_symbols
# import yfinance as yf
# from app.market_data_provider import fetch_yfinance_data
# import pandas as pd

# from app.market_data_provider import fetch_yfinance_data

# symbols = ["THYAO.IS", "INVALID.IS"]

# for symbol in symbols:
#     try:
#         data = fetch_yfinance_data(symbol)
#         print(f"{symbol}: {len(data)} candles fetched.")

#     except ValueError as e:
#         print(f"Error: {e}")

from app.market_data_provider import fetch_yfinance_data
from app.indicator_engine import calculate_ema

data = fetch_yfinance_data("THYAO.IS")

data["EMA_5"] = calculate_ema(data["Close"], 5)
data["EMA_21"] = calculate_ema(data["Close"], 21)

print(data[["Close", "EMA_5", "EMA_21"]].tail(10))


from app.market_data_provider import fetch_yfinance_data
from app.indicator_engine import calculate_wma

data = fetch_yfinance_data(
    symbol="THYAO.IS",
    period="1y",
    interval="1wk"
)

data["WMA_20"] = calculate_wma(data["Close"], 20)

print(data[["Close", "WMA_20"]].tail(10))


from app.market_data_provider import fetch_yfinance_data
from app.indicator_engine import calculate_rsi

data = fetch_yfinance_data("THYAO.IS")

data["RSI_14"] = calculate_rsi(data["Close"], 14)

print(data[["Close", "RSI_14"]].tail(10))

from app.market_data_provider import fetch_yfinance_data
from app.indicator_engine import calculate_macd

data = fetch_yfinance_data("THYAO.IS")

macd_data = calculate_macd(data["Close"])

data = data.join(macd_data)

print(
    data[
        ["Close", "MACD", "MACD_SIGNAL", "MACD_HISTOGRAM"]
    ].tail(10)
)