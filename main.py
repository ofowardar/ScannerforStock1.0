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

# from app.market_data_provider import fetch_yfinance_data
# from app.indicator_engine import calculate_ema

# data = fetch_yfinance_data("THYAO.IS")

# data["EMA_5"] = calculate_ema(data["Close"], 5)
# data["EMA_21"] = calculate_ema(data["Close"], 21)

# print(data[["Close", "EMA_5", "EMA_21"]].tail(10))


# from app.market_data_provider import fetch_yfinance_data
# from app.indicator_engine import calculate_wma

# data = fetch_yfinance_data(
#     symbol="THYAO.IS",
#     period="1y",
#     interval="1wk"
# )

# data["WMA_20"] = calculate_wma(data["Close"], 20)

# print(data[["Close", "WMA_20"]].tail(10))


# from app.market_data_provider import fetch_yfinance_data
# from app.indicator_engine import calculate_rsi

# data = fetch_yfinance_data("THYAO.IS")

# data["RSI_14"] = calculate_rsi(data["Close"], 14)

# print(data[["Close", "RSI_14"]].tail(10))

# from app.market_data_provider import fetch_yfinance_data
# from app.indicator_engine import calculate_macd

# data = fetch_yfinance_data("THYAO.IS")

# macd_data = calculate_macd(data["Close"])

# data = data.join(macd_data)

# print(
#     data[
#         ["Close", "MACD", "MACD_SIGNAL", "MACD_HISTOGRAM"]
#     ].tail(10)
# )


from app.market_data_provider import fetch_yfinance_data
from app.indicator_engine import calculate_ema, calculate_wma
from app.strategy_engine import detect_crossover


# symbol = "THYAO.IS"

# # Daily EMA crossover
# daily_data = fetch_yfinance_data(
#     symbol,
#     period="1y",
#     interval="1d"
# )

# ema_5 = calculate_ema(daily_data["Close"], 5)
# ema_21 = calculate_ema(daily_data["Close"], 21)

# ema_signal = detect_crossover(ema_5, ema_21)

# print(f"Daily EMA crossover: {ema_signal}")


# # Weekly WMA crossover
# weekly_data = fetch_yfinance_data(
#     symbol,
#     period="2y",
#     interval="1wk"
# )

# wma_20 = calculate_wma(weekly_data["Close"], 20)

# wma_signal = detect_crossover(
#     weekly_data["Close"],
#     wma_20
# )

# print(f"Weekly WMA crossover: {wma_signal}")

from app.market_data_provider import fetch_yfinance_data
from app.strategy_engine import check_daily_ema_crossover


symbol = "THYAO.IS"

data = fetch_yfinance_data(
    symbol=symbol,
    period="1y",
    interval="1d"
)

signal = check_daily_ema_crossover(symbol, data)

if signal is not None:
    print(signal)
else:
    print(f"{symbol}: No daily EMA crossover found.")


print("\nHistorical EMA crossover signals:\n")

for i in range(22, len(data) + 1):

    historical_data = data.iloc[:i]

    signal = check_daily_ema_crossover(
        symbol,
        historical_data
    )

    if signal is not None:
        print(signal)