
from datetime import datetime
from dataclasses import replace

import pytest

from app.database import initialize_database
from app.models import Signal, MACDValues

from app.signal_repository import (
    get_signal_identity,
    save_signal,
    get_signal,
    is_signal_sent,
    mark_signal_sent,
    mark_signal_failed
)


@pytest.fixture
def db_path(tmp_path):

    path = tmp_path / "scanner.db"

    initialize_database(path)

    return path


@pytest.fixture
def sample_signal():

    return Signal(
        symbol="ISCTR.IS",
        strategy="WMA_20_CROSSOVER",
        timeframe="1W",
        price=13.60,
        candle_date=datetime(2026, 12, 21),

        rsi_daily=73.35,
        rsi_weekly=54.82,
        rsi_monthly=46.94,

        macd_daily=MACDValues(
            macd=0.045,
            signal=-0.236,
            histogram=0.281
        ),

        macd_weekly=MACDValues(
            macd=-0.388,
            signal=-0.408,
            histogram=0.020
        ),

        macd_monthly=MACDValues(
            macd=0.196,
            signal=0.732,
            histogram=-0.536
        )
    )


def test_get_signal_identity(sample_signal):

    identity = get_signal_identity(sample_signal)

    assert identity == (
        "ISCTR.IS",
        "WMA_20_CROSSOVER",
        "1W",
        "2026-12-21T00:00:00"
    )


def test_save_signal(db_path, sample_signal):

    assert save_signal(sample_signal, db_path) is True

    record = get_signal(sample_signal, db_path)

    assert record is not None
    assert record["symbol"] == sample_signal.symbol
    assert record["strategy"] == sample_signal.strategy
    assert record["timeframe"] == sample_signal.timeframe
    assert record["price"] == pytest.approx(13.60)

    assert record["rsi_daily"] == pytest.approx(73.35)
    assert record["rsi_weekly"] == pytest.approx(54.82)
    assert record["rsi_monthly"] == pytest.approx(46.94)

    assert record["macd_daily"] == pytest.approx(0.045)
    assert record["macd_weekly"] == pytest.approx(-0.388)
    assert record["macd_monthly"] == pytest.approx(0.196)

    assert record["histogram_daily"] == pytest.approx(0.281)
    assert record["histogram_weekly"] == pytest.approx(0.020)
    assert record["histogram_monthly"] == pytest.approx(-0.536)

    assert record["status"] == "PENDING"
    assert record["created_at"] is not None
    assert record["sent_at"] is None


def test_duplicate_signal(db_path, sample_signal):

    assert save_signal(sample_signal, db_path) is True

    assert save_signal(sample_signal, db_path) is False


def test_duplicate_preserves_original_data(
    db_path,
    sample_signal
):

    save_signal(sample_signal, db_path)

    updated_signal = replace(
        sample_signal,
        price=15.00,
        rsi_daily=80.0
    )

    assert save_signal(updated_signal, db_path) is False

    record = get_signal(sample_signal, db_path)

    assert record["price"] == pytest.approx(13.60)
    assert record["rsi_daily"] == pytest.approx(73.35)


@pytest.mark.parametrize("changes", [
    {"symbol": "THYAO.IS"},
    {"strategy": "EMA_5_21_CROSSOVER"},
    {"timeframe": "1D"},
    {"candle_date": datetime(2026, 12, 28)}
])
def test_different_signal_identity(
    db_path,
    sample_signal,
    changes
):

    save_signal(sample_signal, db_path)

    new_signal = replace(sample_signal, **changes)

    assert save_signal(new_signal, db_path) is True


def test_get_nonexistent_signal(db_path, sample_signal):

    assert get_signal(sample_signal, db_path) is None


def test_nonexistent_signal_is_not_sent(
    db_path,
    sample_signal
):

    assert is_signal_sent(sample_signal, db_path) is False


def test_pending_signal_is_not_sent(
    db_path,
    sample_signal
):

    save_signal(sample_signal, db_path)

    assert is_signal_sent(sample_signal, db_path) is False


def test_mark_signal_sent(db_path, sample_signal):

    save_signal(sample_signal, db_path)

    assert mark_signal_sent(sample_signal, db_path) is True

    record = get_signal(sample_signal, db_path)

    assert record["status"] == "SENT"
    assert record["sent_at"] is not None

    assert is_signal_sent(sample_signal, db_path) is True


def test_mark_signal_failed(db_path, sample_signal):

    save_signal(sample_signal, db_path)

    assert mark_signal_failed(sample_signal, db_path) is True

    record = get_signal(sample_signal, db_path)

    assert record["status"] == "FAILED"
    assert record["sent_at"] is None

    assert is_signal_sent(sample_signal, db_path) is False


def test_failed_signal_can_be_sent(
    db_path,
    sample_signal
):

    save_signal(sample_signal, db_path)

    mark_signal_failed(sample_signal, db_path)

    assert mark_signal_sent(sample_signal, db_path) is True

    assert is_signal_sent(sample_signal, db_path) is True


def test_sent_signal_cannot_be_marked_failed(
    db_path,
    sample_signal
):

    save_signal(sample_signal, db_path)

    mark_signal_sent(sample_signal, db_path)

    assert mark_signal_failed(sample_signal, db_path) is False

    assert is_signal_sent(sample_signal, db_path) is True


def test_sent_signal_cannot_be_marked_sent_again(
    db_path,
    sample_signal
):

    save_signal(sample_signal, db_path)

    mark_signal_sent(sample_signal, db_path)

    original_record = get_signal(sample_signal, db_path)

    assert mark_signal_sent(sample_signal, db_path) is False

    current_record = get_signal(sample_signal, db_path)

    assert current_record["sent_at"] == original_record["sent_at"]


def test_update_nonexistent_signal(
    db_path,
    sample_signal
):

    assert mark_signal_sent(sample_signal, db_path) is False

    assert mark_signal_failed(sample_signal, db_path) is False


def test_save_signal_with_missing_indicators(
    db_path,
    sample_signal
):

    signal = replace(
        sample_signal,
        rsi_daily=None,
        rsi_weekly=None,
        rsi_monthly=None,
        macd_daily=None,
        macd_weekly=None,
        macd_monthly=None
    )

    assert save_signal(signal, db_path) is True

    record = get_signal(signal, db_path)

    indicator_columns = [
        "rsi_daily",
        "rsi_weekly",
        "rsi_monthly",
        "macd_daily",
        "macd_weekly",
        "macd_monthly",
        "histogram_daily",
        "histogram_weekly",
        "histogram_monthly"
    ]

    for column in indicator_columns:

        assert record[column] is None


def test_signal_persists_after_database_initialization(
    db_path,
    sample_signal
):

    save_signal(sample_signal, db_path)

    mark_signal_sent(sample_signal, db_path)

    initialize_database(db_path)

    assert is_signal_sent(sample_signal, db_path) is True
