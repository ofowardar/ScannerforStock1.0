import pandas as pd
import pytest

from app import market_data_provider as provider


def create_market_data(dates, prices):

    return pd.DataFrame(
        {
            "Open": prices,
            "High": [price + 2 for price in prices],
            "Low": [price - 2 for price in prices],
            "Close": prices,
            "Volume": [1000] * len(prices)
        },
        index=pd.to_datetime(dates)
    )


@pytest.fixture
def daily_data():

    return create_market_data(
        ["2026-12-28", "2026-12-29"],
        [100.0, 110.0]
    )


@pytest.fixture
def weekly_data():

    data = create_market_data(
        ["2026-12-21", "2026-12-28"],
        [95.0, 110.0]
    )

    data.loc[
        pd.Timestamp("2026-12-28"),
        "Close"
    ] = float("nan")

    return data


@pytest.fixture
def now():

    return pd.Timestamp(
        "2026-12-29 13:00",
        tz="Europe/Istanbul"
    )


def test_validate_market_data(daily_data):

    assert provider.validate_market_data(daily_data)


def test_validate_empty_data():

    assert not provider.validate_market_data(
        pd.DataFrame()
    )


def test_validate_missing_column(daily_data):

    data = daily_data.drop(columns=["Close"])

    assert not provider.validate_market_data(data)


def test_validate_missing_value(weekly_data):

    assert not provider.validate_market_data(
        weekly_data
    )


def test_aggregate_weekly_candle(daily_data, now):

    result = provider.aggregate_daily_candles(
        daily_data,
        pd.Timestamp("2026-12-28"),
        "1W",
        now
    )

    assert result["Open"] == 100.0
    assert result["High"] == 112.0
    assert result["Low"] == 98.0
    assert result["Close"] == 110.0
    assert result["Volume"] == 2000


def test_aggregate_missing_daily_session(
    daily_data,
    now
):

    incomplete_data = daily_data.iloc[:1]

    with pytest.raises(ValueError):

        provider.aggregate_daily_candles(
            incomplete_data,
            pd.Timestamp("2026-12-28"),
            "1W",
            now
        )


def test_aggregate_duplicate_daily_candles(
    daily_data,
    now
):

    duplicate_data = pd.concat([
        daily_data,
        daily_data
    ])

    with pytest.raises(ValueError):

        provider.aggregate_daily_candles(
            duplicate_data,
            pd.Timestamp("2026-12-28"),
            "1W",
            now
        )


def test_valid_data_does_not_trigger_fallback(
    monkeypatch,
    daily_data,
    now
):

    calls = []

    def mock_download(symbol, period, interval):

        calls.append(interval)

        return daily_data

    monkeypatch.setattr(
        provider,
        "download_market_data",
        mock_download
    )

    result = provider.fetch_yfinance_data(
        "TEST.IS",
        "1y",
        "1d",
        now=now
    )

    pd.testing.assert_frame_equal(
        result,
        daily_data
    )

    assert calls == ["1d"]


def test_reconstruct_open_weekly_candle(
    monkeypatch,
    daily_data,
    weekly_data,
    now
):

    calls = []

    def mock_download(symbol, period, interval):

        calls.append(interval)

        if interval == "1wk":
            return weekly_data

        return daily_data

    monkeypatch.setattr(
        provider,
        "download_market_data",
        mock_download
    )

    result = provider.fetch_yfinance_data(
        "TEST.IS",
        "2y",
        "1wk",
        now=now
    )

    assert len(result) == 2
    assert result.iloc[-1]["Close"] == 110.0
    assert result.iloc[-1]["Volume"] == 2000
    assert result.iloc[0]["Close"] == 95.0
    assert result.index.equals(weekly_data.index)

    assert provider.validate_market_data(result)

    assert calls == ["1wk", "1d"]


def test_fallback_failure_preserves_history(
    monkeypatch,
    weekly_data,
    now
):

    def mock_download(symbol, period, interval):

        if interval == "1wk":
            return weekly_data

        raise ValueError("Daily data unavailable")

    monkeypatch.setattr(
        provider,
        "download_market_data",
        mock_download
    )

    result = provider.fetch_yfinance_data(
        "TEST.IS",
        "2y",
        "1wk",
        now=now
    )

    assert len(result) == 1
    assert result.iloc[-1]["Close"] == 95.0


def test_invalid_historical_candle_is_rejected(
    monkeypatch,
    weekly_data,
    now
):

    weekly_data.iloc[
        0,
        weekly_data.columns.get_loc("Close")
    ] = float("nan")

    monkeypatch.setattr(
        provider,
        "download_market_data",
        lambda *args: weekly_data
    )

    with pytest.raises(ValueError):

        provider.fetch_yfinance_data(
            "TEST.IS",
            "2y",
            "1wk",
            now=now
        )


def test_invalid_closed_candle_is_not_rebuilt(
    monkeypatch,
    weekly_data
):

    monkeypatch.setattr(
        provider,
        "download_market_data",
        lambda *args: weekly_data
    )

    now = pd.Timestamp(
        "2027-01-04 13:00",
        tz="Europe/Istanbul"
    )

    with pytest.raises(ValueError):

        provider.fetch_yfinance_data(
            "TEST.IS",
            "2y",
            "1wk",
            now=now
        )


def test_reconstruct_open_monthly_candle(
    monkeypatch
):

    daily_data = create_market_data(
        ["2026-12-01"],
        [120.0]
    )

    monthly_data = create_market_data(
        ["2026-11-01", "2026-12-01"],
        [115.0, 120.0]
    )

    monthly_data.loc[
        pd.Timestamp("2026-12-01"),
        "Close"
    ] = float("nan")

    def mock_download(symbol, period, interval):

        if interval == "1mo":
            return monthly_data

        return daily_data

    monkeypatch.setattr(
        provider,
        "download_market_data",
        mock_download
    )

    now = pd.Timestamp(
        "2026-12-01 13:00",
        tz="Europe/Istanbul"
    )

    result = provider.fetch_yfinance_data(
        "TEST.IS",
        "5y",
        "1mo",
        now=now
    )

    assert len(result) == 2
    assert result.iloc[-1]["Close"] == 120.0

    assert provider.validate_market_data(result)