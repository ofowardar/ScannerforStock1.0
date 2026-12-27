
from datetime import datetime
from dataclasses import replace
from functools import partial
from unittest.mock import Mock

import pytest

import main as app_main

from app.database import initialize_database
from app.models import Signal

from app.signal_repository import (
    save_signal,
    get_signal,
    is_signal_sent,
    mark_signal_sent,
    mark_signal_failed
)


@pytest.fixture
def db_path(tmp_path, monkeypatch):

    path = tmp_path / "scanner.db"

    initialize_database(path)

    repository_functions = {
        "initialize_database": initialize_database,
        "save_signal": save_signal,
        "is_signal_sent": is_signal_sent,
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
