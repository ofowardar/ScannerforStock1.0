import sqlite3

from pathlib import Path
from contextlib import contextmanager
from typing import Iterator


BASE_DIR = Path(__file__).resolve().parent.parent

DATABASE_DIR = BASE_DIR / "data"

DATABASE_PATH = DATABASE_DIR / "scanner.db"


@contextmanager
def get_connection(
    db_path: Path = DATABASE_PATH
) -> Iterator[sqlite3.Connection]:
    """Create and manage a SQLite database connection."""

    db_path = Path(db_path)

    db_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = sqlite3.connect(
        db_path,
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    try:

        yield connection

        connection.commit()

    except Exception:

        connection.rollback()

        raise

    finally:

        connection.close()


def migrate_signal_status(
    connection: sqlite3.Connection
) -> None:
    """Add signal_status to existing signals tables."""

    columns = connection.execute(
        "PRAGMA table_info(signals)"
    ).fetchall()

    column_names = {
        column["name"]
        for column in columns
    }

    if "signal_status" not in column_names:

        connection.execute("""
            ALTER TABLE signals

            ADD COLUMN signal_status TEXT NOT NULL

            DEFAULT 'CONFIRMED'

            CHECK (
                signal_status IN (
                    'EARLY',
                    'CONFIRMED',
                    'INVALIDATED'
                )
            )
        """)


def migrate_signal_lookback(
    connection: sqlite3.Connection
) -> None:
    """Add signal lookback and validity fields."""

    columns = connection.execute(
        "PRAGMA table_info(signals)"
    ).fetchall()

    column_names = {
        column["name"]
        for column in columns
    }

    if "signal_age" not in column_names:

        connection.execute("""
            ALTER TABLE signals

            ADD COLUMN signal_age INTEGER

            CHECK (
                signal_age IS NULL
                OR (
                    typeof(signal_age) = 'integer'
                    AND signal_age >= 0
                )
            )
        """)

    if "current_price" not in column_names:

        connection.execute("""
            ALTER TABLE signals

            ADD COLUMN current_price REAL

            CHECK (
                current_price IS NULL
                OR (
                    typeof(current_price) IN (
                        'integer',
                        'real'
                    )
                    AND current_price > 0
                    AND (current_price - current_price) IS NOT NULL
                )
            )
        """)

    if "is_valid" not in column_names:

        connection.execute("""
            ALTER TABLE signals

            ADD COLUMN is_valid INTEGER

            CHECK (
                is_valid IS NULL
                OR is_valid IN (0, 1)
            )
        """)


def initialize_database(
    db_path: Path = DATABASE_PATH
) -> None:
    """Initialize and migrate the database schema."""

    with get_connection(db_path) as connection:

        connection.execute("BEGIN IMMEDIATE")

        connection.execute("""
            CREATE TABLE IF NOT EXISTS signals (

                id INTEGER PRIMARY KEY,

                symbol TEXT NOT NULL,
                strategy TEXT NOT NULL,
                timeframe TEXT NOT NULL,
                candle_date TEXT NOT NULL,

                price REAL NOT NULL,

                rsi_daily REAL,
                rsi_weekly REAL,
                rsi_monthly REAL,

                macd_daily REAL,
                macd_weekly REAL,
                macd_monthly REAL,

                histogram_daily REAL,
                histogram_weekly REAL,
                histogram_monthly REAL,

                status TEXT NOT NULL DEFAULT 'PENDING'
                    CHECK (
                        status IN (
                            'PENDING',
                            'SENT',
                            'FAILED'
                        )
                    ),

                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                sent_at TEXT,

                signal_status TEXT NOT NULL
                    DEFAULT 'CONFIRMED'
                    CHECK (
                        signal_status IN (
                            'EARLY',
                            'CONFIRMED',
                            'INVALIDATED'
                        )
                    ),

                signal_age INTEGER
                    CHECK (
                        signal_age IS NULL
                        OR (
                            typeof(signal_age) = 'integer'
                            AND signal_age >= 0
                        )
                    ),

                current_price REAL
                    CHECK (
                        current_price IS NULL
                        OR (
                            typeof(current_price) IN (
                                'integer',
                                'real'
                            )
                            AND current_price > 0
                            AND (current_price - current_price) IS NOT NULL
                        )
                    ),

                is_valid INTEGER
                    CHECK (
                        is_valid IS NULL
                        OR is_valid IN (0, 1)
                    ),

                UNIQUE (
                    symbol,
                    strategy,
                    timeframe,
                    candle_date
                )
            )
        """)

        migrate_signal_status(connection)

        migrate_signal_lookback(connection)