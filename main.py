from app.symbol_provider import normalize_symbols,get_index_symbols

# symbols = [
#     "thyao",
#     " ASELS ",
#     "AKBNK",
#     "THYAO",
#     "sise.IS",
#     "",
#     "   "
# ]

# expected = [
#     "THYAO.IS",
#     "ASELS.IS",
#     "AKBNK.IS",
#     "SISE.IS"
# ]

# assert normalize_symbols(symbols) == expected
# print("All tests passed.")

indexes = ["INVALID", "xu030 ", " "]

for index in indexes:
    try:
        symbols = get_index_symbols(index)
        print(f"{index.strip().upper()}: {len(symbols)} symbols found.")
    except ValueError as e:
        print(f"Error: {e}")
