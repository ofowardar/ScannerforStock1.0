from app.symbol_provider import normalize_symbols

symbols = [
    "thyao",
    " ASELS ",
    "AKBNK",
    "THYAO",
    "sise.IS",
    "",
    "   "
]

expected = [
    "THYAO.IS",
    "ASELS.IS",
    "AKBNK.IS",
    "SISE.IS"
]

assert normalize_symbols(symbols) == expected
print("All tests passed.")


print(normalize_symbols(symbols=symbols))
