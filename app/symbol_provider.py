import borsapy as bp


def normalize_symbols(symbols: list[str]) -> list[str]:
    """Normalize BIST symbols for Yahoo Finance while preserving order."""

    normalized_symbols = []

    for symbol in symbols:

        symbol = symbol.strip().upper()

        if symbol:

            if not symbol.endswith(".IS"):
                symbol += ".IS"

            normalized_symbols.append(symbol)

    return list(dict.fromkeys(normalized_symbols))


def get_index_symbols(index: str) -> list[str]:
    """Retrieve and normalize constituent symbols of a BIST index."""

    index = index.strip().upper()

    if not index:
        raise ValueError("Index code cannot be empty.")

    index_obj = bp.Index(index)

    symbols = index_obj.component_symbols

    if not symbols:
        raise ValueError(
            f"No symbols found for index: {index}"
        )

    return normalize_symbols(symbols)