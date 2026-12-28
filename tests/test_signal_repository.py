
from datetime import datetime
from dataclasses import replace

import pytest

from app.database import initialize_database
from app.models import Signal, MACDValues, SignalStatus

from app.signal_repository import (
    get_signal_identity,
    save_signal,
    get_signal,
    is_signal_sent,
    mark_signal_sent,
    mark_signal_failed,
    finalize_signal,
    get_early_signals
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


@pytest.mark.parametrize(
    "final_status",
    [
        SignalStatus.CONFIRMED,
        SignalStatus.INVALIDATED
    ]
)
@pytest.mark.parametrize(
    "notification_status",
    [
        "PENDING",
        "SENT",
        "FAILED"
    ]
)
def test_finalize_early_signal(
    db_path,
    sample_signal,
    final_status,
    notification_status
):
    early_signal = replace(
        sample_signal,
        signal_status=SignalStatus.EARLY
    )

    assert save_signal(early_signal, db_path) is True

    if notification_status == "SENT":
        mark_signal_sent(early_signal, db_path)

    elif notification_status == "FAILED":
        mark_signal_failed(early_signal, db_path)

    original_record = get_signal(
        early_signal,
        db_path
    )

    final_signal = replace(
        early_signal,
        price=14.20,
        rsi_daily=75.0,
        signal_status=final_status
    )

    assert finalize_signal(final_signal, db_path) is True

    record = get_signal(final_signal, db_path)

    assert record["signal_status"] == final_status.value
    assert record["price"] == pytest.approx(14.20)
    assert record["rsi_daily"] == pytest.approx(75.0)

    assert record["status"] == "PENDING"
    assert record["sent_at"] is None

    assert record["id"] == original_record["id"]
    assert record["created_at"] == original_record["created_at"]

    assert is_signal_sent(final_signal, db_path) is False


@pytest.mark.parametrize(
    "first_status, second_status",
    [
        (
            SignalStatus.CONFIRMED,
            SignalStatus.INVALIDATED
        ),
        (
            SignalStatus.INVALIDATED,
            SignalStatus.CONFIRMED
        )
    ]
)
def test_finalized_signal_cannot_be_changed(
    db_path,
    sample_signal,
    first_status,
    second_status
):
    early_signal = replace(
        sample_signal,
        signal_status=SignalStatus.EARLY
    )

    save_signal(early_signal, db_path)

    final_signal = replace(
        early_signal,
        signal_status=first_status
    )

    assert finalize_signal(final_signal, db_path) is True

    mark_signal_sent(final_signal, db_path)

    original_record = get_signal(
        final_signal,
        db_path
    )

    # Repeated finalization must be ignored
    assert finalize_signal(final_signal, db_path) is False

    conflicting_signal = replace(
        final_signal,
        signal_status=second_status
    )

    assert finalize_signal(
        conflicting_signal,
        db_path
    ) is False

    record = get_signal(final_signal, db_path)

    assert record["signal_status"] == first_status.value
    assert record["status"] == "SENT"
    assert record["sent_at"] == original_record["sent_at"]


def test_finalize_signal_with_early_status(
    db_path,
    sample_signal
):
    early_signal = replace(
        sample_signal,
        signal_status=SignalStatus.EARLY
    )

    save_signal(early_signal, db_path)

    with pytest.raises(ValueError):
        finalize_signal(early_signal, db_path)


def test_finalize_nonexistent_signal(
    db_path,
    sample_signal
):
    assert finalize_signal(sample_signal, db_path) is False



def test_get_early_signals(
    db_path,
    sample_signal
):
    early_signal = replace(
        sample_signal,
        signal_status=SignalStatus.EARLY
    )

    second_early_signal = replace(
        early_signal,
        symbol="THYAO.IS"
    )

    confirmed_signal = replace(
        sample_signal,
        symbol="ASELS.IS",
        signal_status=SignalStatus.CONFIRMED
    )

    save_signal(early_signal, db_path)
    save_signal(second_early_signal, db_path)
    save_signal(confirmed_signal, db_path)

    records = get_early_signals(db_path=db_path)

    assert len(records) == 2

    assert {
        record["symbol"] for record in records
    } == {
        "ISCTR.IS",
        "THYAO.IS"
    }

    filtered_records = get_early_signals(
        symbol="THYAO.IS",
        db_path=db_path
    )

    assert len(filtered_records) == 1
    assert filtered_records[0]["symbol"] == "THYAO.IS"

    final_signal = replace(
        early_signal,
        signal_status=SignalStatus.CONFIRMED
    )

    finalize_signal(final_signal, db_path)

    remaining_records = get_early_signals(
        db_path=db_path
    )

    assert len(remaining_records) == 1
    assert remaining_records[0]["symbol"] == "THYAO.IS"

@pytest.mark.parametrize(
    "final_status",
    [
        SignalStatus.CONFIRMED,
        SignalStatus.INVALIDATED
    ]
)
def test_outdated_notification_cannot_update_final_signal(
    db_path,
    sample_signal,
    final_status
):
    early_signal = replace(
        sample_signal,
        signal_status=SignalStatus.EARLY
    )

    save_signal(early_signal, db_path)

    final_signal = replace(
        early_signal,
        signal_status=final_status
    )

    finalize_signal(final_signal, db_path)

    assert mark_signal_sent(
        early_signal,
        db_path
    ) is False

    assert mark_signal_failed(
        early_signal,
        db_path
    ) is False

    record = get_signal(final_signal, db_path)

    assert record["signal_status"] == final_status.value
    assert record["status"] == "PENDING"
    assert record["sent_at"] is None
@pytest.mark.parametrize(
    "final_status",
    [
        SignalStatus.CONFIRMED,
        SignalStatus.INVALIDATED
    ]
)
def test_is_signal_sent_checks_signal_status(
    db_path,
    sample_signal,
    final_status
):
    early_signal = replace(
        sample_signal,
        signal_status=SignalStatus.EARLY
    )

    save_signal(early_signal, db_path)

    mark_signal_sent(early_signal, db_path)

    assert is_signal_sent(early_signal, db_path) is True

    final_signal = replace(
        early_signal,
        signal_status=final_status
    )

    finalize_signal(final_signal, db_path)

    mark_signal_sent(final_signal, db_path)

    assert is_signal_sent(final_signal, db_path) is True

    assert is_signal_sent(early_signal, db_path) is False


# =====================================================
# SIGNAL LOOKBACK REPOSITORY TESTS
# =====================================================


from app.signal_repository import (
    record_to_signal,
    get_pending_notifications
)


@pytest.mark.parametrize(
    "validity",
    [True, False, None]
)
def test_save_signal_lookback_metadata(
    db_path,
    sample_signal,
    validity
):

    signal = replace(
        sample_signal,
        signal_age=2,
        current_price=14.20,
        is_valid=validity
    )

    assert save_signal(signal, db_path) is True

    record = get_signal(signal, db_path)

    assert record["signal_age"] == 2

    assert record["current_price"] == pytest.approx(
        14.20
    )

    expected_validity = (
        int(validity)
        if validity is not None
        else None
    )

    assert record["is_valid"] == expected_validity

    restored_signal = record_to_signal(record)

    assert restored_signal.signal_age == 2

    assert restored_signal.current_price == pytest.approx(
        14.20
    )

    assert restored_signal.is_valid is validity

    assert restored_signal.price_change_pct == pytest.approx(
        (14.20 - sample_signal.price)
        / sample_signal.price
        * 100
    )


def test_duplicate_preserves_lookback_metadata(
    db_path,
    sample_signal
):

    original_signal = replace(
        sample_signal,
        signal_age=1,
        current_price=14.00,
        is_valid=True
    )

    assert save_signal(
        original_signal,
        db_path
    ) is True

    updated_signal = replace(
        original_signal,
        signal_age=2,
        current_price=15.00,
        is_valid=False
    )

    assert save_signal(
        updated_signal,
        db_path
    ) is False

    record = get_signal(
        original_signal,
        db_path
    )

    assert record["signal_age"] == 1

    assert record["current_price"] == pytest.approx(
        14.00
    )

    assert record["is_valid"] == 1


@pytest.mark.parametrize(
    "final_status, validity",
    [
        (SignalStatus.CONFIRMED, True),
        (SignalStatus.CONFIRMED, False),
        (SignalStatus.INVALIDATED, False)
    ]
)
def test_finalize_updates_lookback_metadata(
    db_path,
    sample_signal,
    final_status,
    validity
):

    early_signal = replace(
        sample_signal,
        signal_status=SignalStatus.EARLY,
        signal_age=0,
        current_price=13.60,
        is_valid=True
    )

    save_signal(
        early_signal,
        db_path
    )

    mark_signal_sent(
        early_signal,
        db_path
    )

    original_record = get_signal(
        early_signal,
        db_path
    )

    final_signal = replace(
        early_signal,
        signal_status=final_status,
        price=14.00,
        signal_age=1,
        current_price=14.20,
        is_valid=validity
    )

    assert finalize_signal(
        final_signal,
        db_path
    ) is True

    record = get_signal(
        final_signal,
        db_path
    )

    assert record["id"] == original_record["id"]

    assert record["created_at"] == (
        original_record["created_at"]
    )

    assert record["signal_status"] == final_status.value

    assert record["status"] == "PENDING"

    assert record["sent_at"] is None

    assert record["price"] == pytest.approx(
        14.00
    )

    assert record["signal_age"] == 1

    assert record["current_price"] == pytest.approx(
        14.20
    )

    assert record["is_valid"] == int(validity)

    restored_signal = record_to_signal(record)

    assert restored_signal.signal_status == final_status

    assert restored_signal.is_valid is validity


def test_finalize_clears_unknown_lookback_metadata(
    db_path,
    sample_signal
):

    early_signal = replace(
        sample_signal,
        signal_status=SignalStatus.EARLY,
        signal_age=0,
        current_price=13.60,
        is_valid=True
    )

    save_signal(
        early_signal,
        db_path
    )

    final_signal = replace(
        early_signal,
        signal_status=SignalStatus.CONFIRMED,
        price=14.00,
        signal_age=None,
        current_price=None,
        is_valid=None
    )

    assert finalize_signal(
        final_signal,
        db_path
    ) is True

    record = get_signal(
        final_signal,
        db_path
    )

    assert record["signal_status"] == "CONFIRMED"

    assert record["signal_age"] is None
    assert record["current_price"] is None
    assert record["is_valid"] is None


def test_notification_retry_preserves_lookback_metadata(
    db_path,
    sample_signal
):

    signal = replace(
        sample_signal,
        signal_age=2,
        current_price=14.50,
        is_valid=True
    )

    save_signal(signal, db_path)

    mark_signal_failed(
        signal,
        db_path
    )

    pending_records = get_pending_notifications(
        db_path
    )

    assert len(pending_records) == 1

    restored_signal = record_to_signal(
        pending_records[0]
    )

    assert restored_signal.signal_age == 2

    assert restored_signal.current_price == pytest.approx(
        14.50
    )

    assert restored_signal.is_valid is True

    assert mark_signal_sent(
        restored_signal,
        db_path
    ) is True

    assert get_pending_notifications(
        db_path
    ) == []


def test_record_to_signal_unknown_lookback_metadata(
    db_path,
    sample_signal
):

    save_signal(
        sample_signal,
        db_path
    )

    record = get_signal(
        sample_signal,
        db_path
    )

    restored_signal = record_to_signal(record)

    assert restored_signal.signal_age is None
    assert restored_signal.current_price is None
    assert restored_signal.is_valid is None
    assert restored_signal.price_change_pct is None