def normalize_symbols(symbols: list[str]) -> list[str]: 
    """Normalize BIST symbols for Yahoo Finance while preserving order."""
    normalized_symbols = []
    for symbol in symbols:
        symbol = symbol.strip().upper()
        if symbol:
            if not symbol.endswith(".IS"):
                symbol = symbol + ".IS"
            normalized_symbols.append(symbol)

    clear_list = list(dict.fromkeys(normalized_symbols))
    return clear_list
        