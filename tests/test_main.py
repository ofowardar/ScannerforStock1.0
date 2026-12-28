from datetime import datetime
from dataclasses import replace
from functools import partial
from unittest.mock import Mock

import pandas as pd
import pytest

import main as app_main

from app import scanner_engine
from app.database import initialize_database
from app.models import Signal, SignalStatus

from app.signal_repository import (
    save_signal,
    get_signal,
    is_signal_sent,
    mark_signal_sent,
    mark_signal_failed,
    finalize_signal,
    get_early_signals,
    get_pending_notifications
)


@pytest.fixture
def db_path(tmp_path, monkeypatch):

    monkeypatch.setenv("BIST_INDEX", "XU030")
    monkeypatch.setenv(
    "TELEGRAM_ANIMATIONS_ENABLED",
    "false"
)

    path = tmp_path / "scanner.db"

    initialize_database(path)

    repository_functions = {
        "initialize_database": initialize_database,
        "save_signal": save_signal,
        "get_signal": get_signal,
        "finalize_signal": finalize_signal,
        "get_early_signals": get_early_signals,
        "get_pending_notifications": get_pending_notifications,
        "mark_signal_sent": mark_signal_sent,
        "mark_signal_failed": mark_signal_failed
    }

    for name, function in repository_functions.items():

        monkeypatch.setattr(
            app_main,
            name,
            partial(function, db_path=path)
        )

    return path


@pytest.fixture
def sample_signal():

    return Signal(
        symbol="ISCTR.IS",
        strategy="WMA_20_CROSSOVER",
        timeframe="1W",
        price=13.60,
        candle_date=datetime(2026, 12, 21)
    )


def test_new_signal_is_saved_and_sent(
    db_path,
    sample_signal,
    monkeypatch
):

    scanner = Mock(return_value=[sample_signal])
    notifier = Mock(return_value=True)

    monkeypatch.setattr(app_main, "scan_index", scanner)
    monkeypatch.setattr(
        app_main, "send_telegram_message", notifier
    )

    app_main.main()

    scanner.assert_called_once_with("XU030")
    notifier.assert_called_once()

    record = get_signal(sample_signal, db_path)

    assert record is not None
    assert record["status"] == "SENT"
    assert record["sent_at"] is not None


def test_duplicate_signal_is_not_sent(
    db_path,
    sample_signal,
    monkeypatch
):

    scanner = Mock(return_value=[sample_signal])
    notifier = Mock(return_value=True)

    monkeypatch.setattr(app_main, "scan_index", scanner)
    monkeypatch.setattr(
        app_main, "send_telegram_message", notifier
    )

    app_main.main()
    app_main.main()

    assert scanner.call_count == 2

    notifier.assert_called_once()

    assert is_signal_sent(sample_signal, db_path)


def test_failed_notification_is_recorded(
    db_path,
    sample_signal,
    monkeypatch
):

    scanner = Mock(return_value=[sample_signal])
    notifier = Mock(return_value=False)

    monkeypatch.setattr(app_main, "scan_index", scanner)
    monkeypatch.setattr(
        app_main, "send_telegram_message", notifier
    )

    app_main.main()

    record = get_signal(sample_signal, db_path)

    assert record["status"] == "FAILED"
    assert record["sent_at"] is None

    notifier.assert_called_once()


def test_failed_notification_is_retried(
    db_path,
    sample_signal,
    monkeypatch
):

    scanner = Mock(return_value=[sample_signal])

    notifier = Mock(
        side_effect=[False, True]
    )

    monkeypatch.setattr(app_main, "scan_index", scanner)
    monkeypatch.setattr(
        app_main, "send_telegram_message", notifier
    )

    app_main.main()

    assert get_signal(
        sample_signal, db_path
    )["status"] == "FAILED"

    app_main.main()

    assert get_signal(
        sample_signal, db_path
    )["status"] == "SENT"

    app_main.main()

    assert notifier.call_count == 2


def test_telegram_value_error(
    db_path,
    sample_signal,
    monkeypatch
):

    scanner = Mock(return_value=[sample_signal])

    notifier = Mock(
        side_effect=ValueError("Missing Telegram token")
    )

    monkeypatch.setattr(app_main, "scan_index", scanner)
    monkeypatch.setattr(
        app_main, "send_telegram_message", notifier
    )

    app_main.main()

    record = get_signal(sample_signal, db_path)

    assert record["status"] == "FAILED"
    assert record["sent_at"] is None


def test_no_signals_no_notification(
    db_path,
    monkeypatch
):

    scanner = Mock(return_value=[])
    notifier = Mock(return_value=True)

    monkeypatch.setattr(app_main, "scan_index", scanner)
    monkeypatch.setattr(
        app_main, "send_telegram_message", notifier
    )

    app_main.main()

    notifier.assert_not_called()


def test_multiple_signals_processed_independently(
    db_path,
    sample_signal,
    monkeypatch
):

    second_signal = replace(
        sample_signal,
        symbol="THYAO.IS"
    )

    scanner = Mock(
        return_value=[sample_signal, second_signal]
    )

    notifier = Mock(
        side_effect=[False, True]
    )

    monkeypatch.setattr(app_main, "scan_index", scanner)
    monkeypatch.setattr(
        app_main, "send_telegram_message", notifier
    )

    app_main.main()

    assert get_signal(
        sample_signal, db_path
    )["status"] == "FAILED"

    assert get_signal(
        second_signal, db_path
    )["status"] == "SENT"

    assert notifier.call_count == 2


@pytest.mark.parametrize(
    "final_status",
    [
        SignalStatus.CONFIRMED,
        SignalStatus.INVALIDATED
    ]
)
def test_early_signal_lifecycle(
    db_path,
    sample_signal,
    monkeypatch,
    final_status
):

    early_signal = replace(
        sample_signal,
        signal_status=SignalStatus.EARLY
    )

    final_signal = replace(
        early_signal,
        price=14.20,
        signal_status=final_status
    )

    scanner = Mock(
        side_effect=[
            [early_signal],
            [early_signal],
            [final_signal],
            [final_signal]
        ]
    )

    notifier = Mock(return_value=True)
    formatter = Mock(return_value="Test message")

    monkeypatch.setattr(
        app_main,
        "scan_index",
        scanner
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_message",
        notifier
    )

    monkeypatch.setattr(
        app_main,
        "format_signal_message",
        formatter
    )

    # First early signal
    app_main.main()

    first_record = get_signal(
        early_signal,
        db_path
    )

    assert first_record["signal_status"] == "EARLY"
    assert first_record["status"] == "SENT"
    assert notifier.call_count == 1

    # Duplicate early signal
    app_main.main()

    assert notifier.call_count == 1

    pending_signals = scanner.call_args.kwargs[
        "pending_signals"
    ]

    assert len(pending_signals) == 1

    assert pending_signals[0].signal_status == (
        SignalStatus.EARLY
    )

    # Final evaluation
    app_main.main()

    final_record = get_signal(
        final_signal,
        db_path
    )

    assert final_record["signal_status"] == final_status.value
    assert final_record["status"] == "SENT"
    assert final_record["id"] == first_record["id"]
    assert notifier.call_count == 2

    # Duplicate final evaluation
    app_main.main()

    assert notifier.call_count == 2

    formatted_statuses = [
        call.args[0].signal_status
        for call in formatter.call_args_list
    ]

    assert formatted_statuses == [
        SignalStatus.EARLY,
        final_status
    ]


def test_failed_final_notification_retried_without_new_signal(
    db_path,
    sample_signal,
    monkeypatch
):

    early_signal = replace(
        sample_signal,
        signal_status=SignalStatus.EARLY
    )

    save_signal(early_signal, db_path)
    mark_signal_sent(early_signal, db_path)

    final_signal = replace(
        early_signal,
        signal_status=SignalStatus.INVALIDATED
    )

    scanner = Mock(
        side_effect=[
            [final_signal],
            []
        ]
    )

    notifier = Mock(
        side_effect=[False, True]
    )

    monkeypatch.setattr(
        app_main,
        "scan_index",
        scanner
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_message",
        notifier
    )

    app_main.main()

    record = get_signal(final_signal, db_path)

    assert record["signal_status"] == "INVALIDATED"
    assert record["status"] == "FAILED"

    # No newly detected signal
    app_main.main()

    record = get_signal(final_signal, db_path)

    assert record["signal_status"] == "INVALIDATED"
    assert record["status"] == "SENT"
    assert notifier.call_count == 2


def test_orphan_invalidated_signal_is_ignored(
    db_path,
    sample_signal,
    monkeypatch
):

    signal = replace(
        sample_signal,
        signal_status=SignalStatus.INVALIDATED
    )

    scanner = Mock(return_value=[signal])
    notifier = Mock(return_value=True)

    monkeypatch.setattr(
        app_main,
        "scan_index",
        scanner
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_message",
        notifier
    )

    app_main.main()

    assert get_signal(signal, db_path) is None

    notifier.assert_not_called()


@pytest.mark.parametrize(
    "final_status",
    [
        SignalStatus.CONFIRMED,
        SignalStatus.INVALIDATED
    ]
)
def test_finalized_signal_cannot_return_to_early(
    db_path,
    sample_signal,
    monkeypatch,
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
    mark_signal_sent(final_signal, db_path)

    scanner = Mock(return_value=[early_signal])
    notifier = Mock(return_value=True)

    monkeypatch.setattr(
        app_main,
        "scan_index",
        scanner
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_message",
        notifier
    )

    app_main.main()

    record = get_signal(final_signal, db_path)

    assert record["signal_status"] == final_status.value
    assert record["status"] == "SENT"

    notifier.assert_not_called()


def test_pending_notification_sent_without_new_signal(
    db_path,
    sample_signal,
    monkeypatch
):

    save_signal(sample_signal, db_path)

    scanner = Mock(return_value=[])
    notifier = Mock(return_value=True)

    monkeypatch.setattr(
        app_main,
        "scan_index",
        scanner
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_message",
        notifier
    )

    app_main.main()

    record = get_signal(sample_signal, db_path)

    assert record["status"] == "SENT"

    notifier.assert_called_once()


def test_outdated_notification_is_skipped(
    db_path,
    sample_signal,
    monkeypatch
):

    early_signal = replace(
        sample_signal,
        signal_status=SignalStatus.EARLY
    )

    save_signal(early_signal, db_path)

    outdated_record = get_signal(
        early_signal,
        db_path
    )

    final_signal = replace(
        early_signal,
        signal_status=SignalStatus.CONFIRMED
    )

    finalize_signal(final_signal, db_path)

    current_record = get_signal(
        final_signal,
        db_path
    )

    scanner = Mock(return_value=[])
    notifier = Mock(return_value=True)

    notification_queue = Mock(
        side_effect=[
            [outdated_record],
            [current_record]
        ]
    )

    monkeypatch.setattr(
        app_main,
        "scan_index",
        scanner
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_message",
        notifier
    )

    monkeypatch.setattr(
        app_main,
        "get_pending_notifications",
        notification_queue
    )

    # The outdated early notification must be skipped.
    app_main.main()

    notifier.assert_not_called()

    record = get_signal(final_signal, db_path)

    assert record["status"] == "PENDING"

    # Send the current finalized notification.
    app_main.main()

    notifier.assert_called_once()

    record = get_signal(final_signal, db_path)

    assert record["status"] == "SENT"
    assert record["signal_status"] == "CONFIRMED"


@pytest.mark.parametrize(
    "strategy, timeframe, target_interval",
    [
        ("EMA_5_21_CROSSOVER", "1D", "1d"),
        ("WMA_20_CROSSOVER", "1W", "1wk")
    ]
)
@pytest.mark.parametrize(
    "final_price, expected_status",
    [
        (120.0, SignalStatus.CONFIRMED),
        (100.0, SignalStatus.INVALIDATED)
    ]
)
def test_intrabar_end_to_end(
    db_path,
    monkeypatch,
    strategy,
    timeframe,
    target_interval,
    final_price,
    expected_status
):

    symbol = "TEST.IS"

    simulation = {
        "now": pd.Timestamp(
            "2026-12-25 10:15",
            tz="Europe/Istanbul"
        ),
        "price": 120.0,
        "data_available": True
    }

    frequencies = {
        "1d": "B",
        "1wk": "W-MON",
        "1mo": "MS"
    }

    end_dates = {
        "1d": "2026-12-25",
        "1wk": "2026-12-21",
        "1mo": "2026-12-01"
    }

    # Updated mock signature for Market Data Optimization.
    def mock_fetch(
        symbol,
        period,
        interval,
        *,
        now=None,
        daily_data=None
    ):

        if (
            interval == target_interval
            and not simulation["data_available"]
        ):

            raise ValueError(
                "Simulated market data failure"
            )

        prices = [100.0] * 60

        if interval == target_interval:

            prices[-1] = simulation["price"]

        return pd.DataFrame(
            {
                "Open": prices,
                "High": prices,
                "Low": prices,
                "Close": prices,
                "Volume": [1000] * 60
            },
            index=pd.date_range(
                end=end_dates[interval],
                periods=60,
                freq=frequencies[interval]
            )
        )

    def mock_get_index_symbols(index):

        return [symbol]

    # Preserve the real scanner implementation.
    original_scan_symbol = scanner_engine.scan_symbol

    def scan_symbol_at_test_time(
        symbol,
        pending_signals=None
    ):

        return original_scan_symbol(
            symbol,
            now=simulation["now"],
            pending_signals=pending_signals
        )

    notifier = Mock(return_value=True)

    monkeypatch.setattr(
        scanner_engine,
        "fetch_yfinance_data",
        mock_fetch
    )

    monkeypatch.setattr(
        scanner_engine,
        "get_index_symbols",
        mock_get_index_symbols
    )

    monkeypatch.setattr(
        scanner_engine,
        "scan_symbol",
        scan_symbol_at_test_time
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_message",
        notifier
    )

    identity = Signal(
        symbol=symbol,
        strategy=strategy,
        timeframe=timeframe,
        price=120.0,
        candle_date=pd.Timestamp(
            end_dates[target_interval]
        ).to_pydatetime(),
        signal_status=SignalStatus.EARLY
    )

    # 1. First early signal
    app_main.main()

    record = get_signal(identity, db_path)

    assert record is not None
    assert record["signal_status"] == "EARLY"
    assert record["status"] == "SENT"
    assert notifier.call_count == 1

    original_id = record["id"]

    first_message = notifier.call_args_list[0].args[0]

    assert "ERKEN SİNYAL" in first_message

    assert (
        "MUM KAPANIŞI BEKLENİYOR"
        in first_message
    )

    assert "Tarama fiyatı: 120.00 TL" in first_message

    # 2. Duplicate early signal
    simulation["now"] = pd.Timestamp(
        "2026-12-25 13:00",
        tz="Europe/Istanbul"
    )

    app_main.main()

    assert notifier.call_count == 1

    # 3. Candle closed, but buffer not completed
    simulation["now"] = pd.Timestamp(
        "2026-12-25 18:10",
        tz="Europe/Istanbul"
    )

    app_main.main()

    record = get_signal(identity, db_path)

    assert record["signal_status"] == "EARLY"
    assert notifier.call_count == 1

    # 4. Market data failure after candle close
    simulation["now"] = pd.Timestamp(
        "2026-12-25 18:30",
        tz="Europe/Istanbul"
    )

    simulation["data_available"] = False

    app_main.main()

    record = get_signal(identity, db_path)

    assert record["signal_status"] == "EARLY"
    assert notifier.call_count == 1

    # 5. Final data arrives
    simulation["now"] = pd.Timestamp(
        "2026-12-25 18:35",
        tz="Europe/Istanbul"
    )

    simulation["data_available"] = True
    simulation["price"] = final_price

    app_main.main()

    record = get_signal(identity, db_path)

    assert record["id"] == original_id

    assert record["signal_status"] == (
        expected_status.value
    )

    assert record["status"] == "SENT"

    assert record["price"] == pytest.approx(
        final_price
    )

    assert notifier.call_count == 2

    final_message = notifier.call_args_list[1].args[0]

    if expected_status == SignalStatus.CONFIRMED:

        assert "ONAYLANMIŞ SİNYAL" in final_message
        assert "KAPANIŞ ONAYLANDI" in final_message

    else:

        assert "GEÇERSİZ SİNYAL" in final_message
        assert "KAPANIŞ ONAYLANDI" not in final_message

    assert (
        f"Kapanış fiyatı: {final_price:.2f} TL"
        in final_message
    )

    # 6. Duplicate final evaluation
    simulation["now"] = pd.Timestamp(
        "2026-12-25 18:45",
        tz="Europe/Istanbul"
    )

    app_main.main()

    assert notifier.call_count == 2


@pytest.mark.parametrize(
    "configured_index, expected_index",
    [
        ("XU030", "XU030"),
        ("XU100", "XU100"),
        ("XKTUM", "XKTUM"),
        (" xu100 ", "XU100"),
        ("", "XU030")
    ]
)
def test_main_uses_configured_index(
    db_path,
    monkeypatch,
    configured_index,
    expected_index
):

    monkeypatch.setenv(
        "BIST_INDEX",
        configured_index
    )

    scanner = Mock(return_value=[])
    notifier = Mock(return_value=True)

    monkeypatch.setattr(
        app_main,
        "scan_index",
        scanner
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_message",
        notifier
    )

    app_main.main()

    scanner.assert_called_once_with(expected_index)

    notifier.assert_not_called()

def test_animated_notification_deduplication(
    db_path,
    sample_signal,
    tmp_path,
    monkeypatch
):

    monkeypatch.setenv(
        "TELEGRAM_ANIMATIONS_ENABLED",
        "true"
    )

    animation_path = (
        tmp_path / "test.gif"
    )

    animation_path.write_bytes(b"GIF89a")

    scanner = Mock(
        return_value=[sample_signal]
    )

    animation_notifier = Mock(
        return_value=(
            app_main.AnimationDelivery.SENT
        )
    )

    text_notifier = Mock(
        return_value=True
    )

    monkeypatch.setattr(
        app_main,
        "scan_index",
        scanner
    )

    monkeypatch.setattr(
        app_main,
        "get_animation_path",
        Mock(return_value=animation_path)
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_animation",
        animation_notifier
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_message",
        text_notifier
    )

    app_main.main()

    app_main.main()

    animation_notifier.assert_called_once()

    text_notifier.assert_not_called()

    record = get_signal(
        sample_signal,
        db_path
    )

    assert record["status"] == "SENT"


def test_missing_animation_uses_text(
    db_path,
    sample_signal,
    monkeypatch
):

    monkeypatch.setenv(
        "TELEGRAM_ANIMATIONS_ENABLED",
        "true"
    )

    animation_notifier = Mock()

    text_notifier = Mock(return_value=True)

    monkeypatch.setattr(
        app_main,
        "scan_index",
        Mock(return_value=[sample_signal])
    )

    monkeypatch.setattr(
        app_main,
        "get_animation_path",
        Mock(return_value=None)
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_animation",
        animation_notifier
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_message",
        text_notifier
    )

    app_main.main()

    animation_notifier.assert_not_called()

    text_notifier.assert_called_once()

    assert get_signal(
        sample_signal,
        db_path
    )["status"] == "SENT"


@pytest.mark.parametrize(
    "animation_result, expected_status, expected_text_calls",
    [
        (
            app_main.AnimationDelivery.FALLBACK,
            "SENT",
            1
        ),
        (
            app_main.AnimationDelivery.FAILED,
            "FAILED",
            0
        )
    ]
)
def test_animation_delivery_policy(
    db_path,
    sample_signal,
    tmp_path,
    monkeypatch,
    animation_result,
    expected_status,
    expected_text_calls
):

    monkeypatch.setenv(
        "TELEGRAM_ANIMATIONS_ENABLED",
        "true"
    )

    animation_path = tmp_path / "test.gif"

    animation_path.write_bytes(b"GIF89a")

    animation_notifier = Mock(
        return_value=animation_result
    )

    text_notifier = Mock(
        return_value=True
    )

    monkeypatch.setattr(
        app_main,
        "scan_index",
        Mock(return_value=[sample_signal])
    )

    monkeypatch.setattr(
        app_main,
        "get_animation_path",
        Mock(return_value=animation_path)
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_animation",
        animation_notifier
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_message",
        text_notifier
    )

    app_main.main()

    animation_notifier.assert_called_once()

    assert text_notifier.call_count == (
        expected_text_calls
    )

    record = get_signal(
        sample_signal,
        db_path
    )

    assert record["status"] == expected_status


@pytest.mark.parametrize(
    "final_status",
    [
        SignalStatus.CONFIRMED,
        SignalStatus.INVALIDATED
    ]
)
def test_animated_signal_lifecycle(
    db_path,
    sample_signal,
    tmp_path,
    monkeypatch,
    final_status
):

    monkeypatch.setenv(
        "TELEGRAM_ANIMATIONS_ENABLED",
        "true"
    )

    early_signal = replace(
        sample_signal,
        signal_status=SignalStatus.EARLY
    )

    final_signal = replace(
        early_signal,
        price=14.20,
        signal_status=final_status
    )

    early_path = (
        tmp_path / "early.gif"
    )

    final_path = (
        tmp_path
        / f"{final_status.value.lower()}.gif"
    )

    early_path.write_bytes(b"GIF89a")

    final_path.write_bytes(b"GIF89a")

    scanner = Mock(
        side_effect=[
            [early_signal],
            [early_signal],
            [final_signal],
            [final_signal]
        ]
    )

    def mock_get_animation(signal):

        if signal.signal_status == SignalStatus.EARLY:

            return early_path

        return final_path

    animation_notifier = Mock(
        return_value=(
            app_main.AnimationDelivery.SENT
        )
    )

    text_notifier = Mock(
        return_value=True
    )

    monkeypatch.setattr(
        app_main,
        "scan_index",
        scanner
    )

    monkeypatch.setattr(
        app_main,
        "get_animation_path",
        mock_get_animation
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_animation",
        animation_notifier
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_message",
        text_notifier
    )

    # First early notification.
    app_main.main()

    first_record = get_signal(
        early_signal,
        db_path
    )

    assert first_record["status"] == "SENT"

    # Duplicate early notification.
    app_main.main()

    assert animation_notifier.call_count == 1

    # Final confirmation or invalidation.
    app_main.main()

    final_record = get_signal(
        final_signal,
        db_path
    )

    assert final_record["signal_status"] == (
        final_status.value
    )

    assert final_record["status"] == "SENT"

    assert final_record["id"] == first_record["id"]

    # Duplicate final notification.
    app_main.main()

    assert animation_notifier.call_count == 2

    text_notifier.assert_not_called()

    sent_paths = [
        call.kwargs["animation_path"]
        for call in animation_notifier.call_args_list
    ]

    assert sent_paths == [
        early_path,
        final_path
    ]


def test_animation_disabled(
    db_path,
    sample_signal,
    monkeypatch
):

    monkeypatch.setenv(
        "TELEGRAM_ANIMATIONS_ENABLED",
        "false"
    )

    resolver = Mock()

    animation_notifier = Mock()

    text_notifier = Mock(return_value=True)

    monkeypatch.setattr(
        app_main,
        "scan_index",
        Mock(return_value=[sample_signal])
    )

    monkeypatch.setattr(
        app_main,
        "get_animation_path",
        resolver
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_animation",
        animation_notifier
    )

    monkeypatch.setattr(
        app_main,
        "send_telegram_message",
        text_notifier
    )

    app_main.main()

    resolver.assert_not_called()

    animation_notifier.assert_not_called()

    text_notifier.assert_called_once()

    assert get_signal(
        sample_signal,
        db_path
    )["status"] == "SENT"