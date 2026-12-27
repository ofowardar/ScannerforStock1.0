import borsapy as bp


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


#Index options
xu30 = bp.Index("XU030")
xu100 = bp.Index("XU100")
xktum = bp.Index("XKTUM")

def get_index_symbols(index: str) -> list[str]:
    index = index.strip().upper()
    
    if not index:
        raise ValueError("Index code cannot be empty!")
    
    index_obj = bp.Index(index)

    symbols = index_obj.component_symbols

    if not symbols:
        raise ValueError(f"No symbols found for index:{index}")
    
    symbol_normalized = normalize_symbols(symbols=symbols)
    
    return symbol_normalized