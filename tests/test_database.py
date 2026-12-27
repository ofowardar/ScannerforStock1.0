from datetime import datetime

from app.models import Signal, SignalStatus
from app.signal_repository import save_signal, get_signal
import sqlite3

import pytest

from app.database import (
    initialize_database,
    get_connection
)


def test_initialize_database(tmp_path):

    db_path = tmp_path / "scanner.db"

    initialize_database(db_path)

    assert db_path.exists()

    with get_connection(db_path) as connection:

        table = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'signals'
        """).fetchone()

    assert table is not None
    assert table["name"] == "signals"


def test_initialize_database_is_idempotent(tmp_path):

    db_path = tmp_path / "scanner.db"

    initialize_database(db_path)
    initialize_database(db_path)

    with get_connection(db_path) as connection:

        result = connection.execute("""
            SELECT COUNT(*) AS count
            FROM sqlite_master
            WHERE type = 'table'
            AND name = 'signals'
        """).fetchone()

    assert result["count"] == 1


def test_connection_commits_transaction(tmp_path):

    db_path = tmp_path / "scanner.db"

    with get_connection(db_path) as connection:

        connection.execute("""
            CREATE TABLE test_table (
                value INTEGER
            )
        """)

        connection.execute("""
            INSERT INTO test_table VALUES (100)
        """)

    with get_connection(db_path) as connection:

        row = connection.execute("""
            SELECT value FROM test_table
        """).fetchone()

    assert row["value"] == 100


def test_connection_rolls_back_on_error(tmp_path):

    db_path = tmp_path / "scanner.db"

    with get_connection(db_path) as connection:

        connection.execute("""
            CREATE TABLE test_table (
                value INTEGER
            )
        """)

    with pytest.raises(RuntimeError):

        with get_connection(db_path) as connection:

            connection.execute("""
                INSERT INTO test_table VALUES (100)
            """)

            raise RuntimeError("Simulated error")

    with get_connection(db_path) as connection:

        row = connection.execute("""
            SELECT COUNT(*) AS count
            FROM test_table
        """).fetchone()

    assert row["count"] == 0


def test_connection_is_closed(tmp_path):

    db_path = tmp_path / "scanner.db"

    with get_connection(db_path) as connection:

        connection.execute("SELECT 1")

    with pytest.raises(sqlite3.ProgrammingError):

        connection.execute("SELECT 1")


@pytest.mark.parametrize(
    "notification_status",
    [
        "PENDING",
        "SENT",
        "FAILED"
    ]
)
def test_migrate_existing_database(
    tmp_path,
    notification_status
):
    db_path = tmp_path / "scanner.db"

    # Create a representative legacy database schema
    with get_connection(db_path) as connection:

        connection.execute("""
            CREATE TABLE signals (
                id INTEGER PRIMARY KEY,
                symbol TEXT NOT NULL,
                strategy TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                candle_date TEXT NOT NULL,
                price REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'PENDING',
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,
                sent_at TEXT,

                UNIQUE (
                    symbol,
                    strategy,
                    timeframe,
                    candle_date
                )
            )
        """)

        connection.execute("""
            INSERT INTO signals (
                symbol,
                strategy,
                timeframe,
                candle_date,
                price,
                status,
                sent_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            "THYAO",
            "WMA_20_CROSSOVER",
            "1W",
            "2026-12-21T00:00:00",
            305.50,
            notification_status,
            (
                "2026-12-25T18:30:00"
                if notification_status == "SENT"
                else None
            )
        ))

        old_row = connection.execute(
            "SELECT * FROM signals"
        ).fetchone()

        old_record = dict(old_row)

    # Execute migration twice
    initialize_database(db_path)
    initialize_database(db_path)

    with get_connection(db_path) as connection:

        row = connection.execute("""
            SELECT *
            FROM signals
        """).fetchone()

        columns = connection.execute(
            "PRAGMA table_info(signals)"
        ).fetchall()

        count = connection.execute("""
            SELECT COUNT(*) AS count
            FROM signals
        """).fetchone()

    assert row["signal_status"] == "CONFIRMED"

    # Verify that all existing fields remain unchanged
    for key, value in old_record.items():
        assert row[key] == value

    assert count["count"] == 1

    assert sum(
        column["name"] == "signal_status"
        for column in columns
    ) == 1


@pytest.mark.parametrize(
    "signal_status",
    [
        SignalStatus.EARLY,
        SignalStatus.CONFIRMED
    ]
)
def test_save_signal_with_signal_status(
    tmp_path,
    signal_status
):
    db_path = tmp_path / "scanner.db"

    initialize_database(db_path)

    signal = Signal(
        symbol="THYAO",
        strategy="WMA_20_CROSSOVER",
        timeframe="1W",
        price=305.50,
        candle_date=datetime(2026, 12, 21),
        signal_status=signal_status
    )

    assert save_signal(signal, db_path) is True

    record = get_signal(signal, db_path)

    assert record is not None
    assert record["signal_status"] == signal_status.value
    assert record["status"] == "PENDING"


def test_invalid_signal_status_constraint(tmp_path):

    db_path = tmp_path / "scanner.db"

    initialize_database(db_path)

    signal = Signal(
        symbol="THYAO",
        strategy="WMA_20_CROSSOVER",
        timeframe="1W",
        price=305.50,
        candle_date=datetime(2026, 12, 21)
    )

    save_signal(signal, db_path)

    with pytest.raises(sqlite3.IntegrityError):

        with get_connection(db_path) as connection:

            connection.execute("""
                UPDATE signals
                SET signal_status = 'INVALID_STATUS'
            """)

    record = get_signal(signal, db_path)

    assert record["signal_status"] == "CONFIRMED"


def test_database_default_signal_status(tmp_path):

    db_path = tmp_path / "scanner.db"

    initialize_database(db_path)

    with get_connection(db_path) as connection:

        connection.execute("""
            INSERT INTO signals (
                symbol,
                strategy,
                timeframe,
                candle_date,
                price
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            "THYAO",
            "WMA_20_CROSSOVER",
            "1W",
            "2026-12-21T00:00:00",
            305.50
        ))

        row = connection.execute("""
            SELECT signal_status, status
            FROM signals
        """).fetchone()

    assert row["signal_status"] == "CONFIRMED"
    assert row["status"] == "PENDING"