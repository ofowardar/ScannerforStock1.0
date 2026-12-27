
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
