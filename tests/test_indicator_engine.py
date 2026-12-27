import pandas as pd
import pytest

from app.indicator_engine import (
    calculate_ema,
    calculate_wma,
    calculate_rsi,
    calculate_macd
)


def test_ema():
    prices = pd.Series([10, 20, 30, 40, 50])

    result = calculate_ema(prices, 3)

    assert result.iloc[-1] == pytest.approx(40.625)


def test_wma():
    prices = pd.Series([10, 20, 30, 40, 50])

    result = calculate_wma(prices, 5)

    assert result.iloc[-1] == pytest.approx(36.666667)


def test_rsi():
    prices = pd.Series(range(1, 31))

    result = calculate_rsi(prices, 14)

    assert result.iloc[-1] == pytest.approx(100)


def test_macd():
    prices = pd.Series([100.0] * 100)

    result = calculate_macd(prices)

    assert result["MACD"].iloc[-1] == pytest.approx(0)
    assert result["MACD_SIGNAL"].iloc[-1] == pytest.approx(0)
    assert result["MACD_HISTOGRAM"].iloc[-1] == pytest.approx(0)