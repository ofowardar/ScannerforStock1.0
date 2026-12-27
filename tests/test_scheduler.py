
from datetime import datetime
from unittest.mock import Mock
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

import app.scheduler as scheduler_module

from app.scheduler import (
    is_trading_day,
    run_scan_job,
    create_scheduler
)


# Trading Calendar Tests

@pytest.mark.parametrize(
    "date, expected",
    [
        ("2026-12-25", True),
        ("2026-12-26", False),
        ("2026-12-27", False),
        ("2026-12-28", True),
        ("2027-01-01", False)
    ]
)
def test_is_trading_day(date, expected):
    timestamp = pd.Timestamp(date, tz="Europe/Istanbul")

    assert is_trading_day(timestamp) == expected


def test_is_trading_day_rejects_naive_timestamp():
    timestamp = pd.Timestamp("2026-12-28")

    with pytest.raises(ValueError):
        is_trading_day(timestamp)


def test_is_trading_day_timezone_conversion():
    timestamp = pd.Timestamp(
        "2026-12-27 22:00:00",
        tz="UTC"
    )

    assert is_trading_day(timestamp) is True


# Scheduled Job Tests

def test_run_scan_job_on_trading_day(monkeypatch):
    mock_main = Mock()

    monkeypatch.setattr(
        scheduler_module, "is_trading_day", lambda: True
    )

    monkeypatch.setattr(
        scheduler_module, "main", mock_main
    )

    run_scan_job()

    mock_main.assert_called_once()


def test_run_scan_job_on_non_trading_day(monkeypatch):
    mock_main = Mock()

    monkeypatch.setattr(
        scheduler_module, "is_trading_day", lambda: False
    )

    monkeypatch.setattr(
        scheduler_module, "main", mock_main
    )

    run_scan_job()

    mock_main.assert_not_called()


def test_run_scan_job_handles_exception(monkeypatch, caplog):
    mock_main = Mock(
        side_effect=RuntimeError("Scan failed")
    )

    monkeypatch.setattr(
        scheduler_module, "is_trading_day", lambda: True
    )

    monkeypatch.setattr(
        scheduler_module, "main", mock_main
    )

    run_scan_job()

    mock_main.assert_called_once()

    assert "Scheduled scan failed." in caplog.text


# Scheduler Configuration Tests

def test_create_scheduler_job():
    scheduler = create_scheduler()

    jobs = scheduler.get_jobs()

    assert len(jobs) == 1

    job = jobs[0]

    assert job.id == "bist_scan"
    assert job.func == run_scan_job


def test_scheduler_timezone():
    scheduler = create_scheduler()

    assert str(scheduler.timezone) == "Europe/Istanbul"


def test_scheduler_job_configuration():
    scheduler = create_scheduler()

    job = scheduler.get_job("bist_scan")

    assert job.max_instances == 1
    assert job.coalesce is True
    assert job.misfire_grace_time == 900


# Cron Trigger Tests

@pytest.mark.parametrize(
    "current_time, expected_time",
    [
        ("2026-12-28 09:00:00", "2026-12-28 10:15:00"),
        ("2026-12-28 11:00:00", "2026-12-28 13:00:00"),
        ("2026-12-28 14:00:00", "2026-12-28 18:30:00"),
        ("2026-12-28 19:00:00", "2026-12-29 10:15:00"),
        ("2026-12-25 21:00:00", "2026-12-28 10:15:00"),
        ("2026-12-27 12:00:00", "2026-12-28 10:15:00")
    ]
)
def test_scheduler_next_fire_time(current_time, expected_time):
    scheduler = create_scheduler()

    job = scheduler.get_job("bist_scan")

    timezone = ZoneInfo("Europe/Istanbul")

    now = datetime.fromisoformat(
        current_time
    ).replace(tzinfo=timezone)

    expected = datetime.fromisoformat(
        expected_time
    ).replace(tzinfo=timezone)

    next_fire_time = job.trigger.get_next_fire_time(
        previous_fire_time=None,
        now=now
    )

    assert next_fire_time == expected


def test_scheduler_consecutive_fire_times():
    scheduler = create_scheduler()

    trigger = scheduler.get_job("bist_scan").trigger

    timezone = ZoneInfo("Europe/Istanbul")

    now = datetime(2026, 12, 28, 10, 0, tzinfo=timezone)

    expected_times = [
        datetime(2026, 12, 28, 10, 15, tzinfo=timezone),
        datetime(2026, 12, 28, 13, 0, tzinfo=timezone),
        datetime(2026, 12, 28, 18, 30, tzinfo=timezone),
        datetime(2026, 12, 29, 10, 15, tzinfo=timezone)
    ]

    previous = None

    for expected in expected_times:

        next_fire = trigger.get_next_fire_time(
            previous_fire_time=previous,
            now=now
        )

        assert next_fire == expected

        previous = next_fire
        now = next_fire
