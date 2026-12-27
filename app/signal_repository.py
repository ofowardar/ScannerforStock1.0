
import sqlite3
from pathlib import Path

from app.database import DATABASE_PATH, get_connection
from app.models import Signal, MACDValues


def get_signal_identity(signal: Signal) -> tuple[str, str, str, str]:
    """Return the unique identity of a signal."""

    return (
        signal.symbol,
        signal.strategy,
        signal.timeframe,
        signal.candle_date.isoformat()
    )


def save_signal(
    signal: Signal,
    db_path: Path = DATABASE_PATH
) -> bool:
    """Save a signal if it does not already exist."""

    daily = signal.macd_daily or MACDValues()
    weekly = signal.macd_weekly or MACDValues()
    monthly = signal.macd_monthly or MACDValues()

    with get_connection(db_path) as connection:

        cursor = connection.execute("""
            INSERT INTO signals (
                symbol,
                strategy,
                timeframe,
                candle_date,
                price,
                rsi_daily,
                rsi_weekly,
                rsi_monthly,
                macd_daily,
                macd_weekly,
                macd_monthly,
                histogram_daily,
                histogram_weekly,
                histogram_monthly
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT (
                symbol,
                strategy,
                timeframe,
                candle_date
            )
            DO NOTHING
        """, (
            *get_signal_identity(signal),
            signal.price,
            signal.rsi_daily,
            signal.rsi_weekly,
            signal.rsi_monthly,
            daily.macd,
            weekly.macd,
            monthly.macd,
            daily.histogram,
            weekly.histogram,
            monthly.histogram
        ))

        return cursor.rowcount == 1


def get_signal(
    signal: Signal,
    db_path: Path = DATABASE_PATH
) -> sqlite3.Row | None:
    """Retrieve a signal by its unique identity."""

    with get_connection(db_path) as connection:

        return connection.execute("""
            SELECT *
            FROM signals
            WHERE symbol = ?
                AND strategy = ?
                AND timeframe = ?
                AND candle_date = ?
        """, get_signal_identity(signal)).fetchone()


def is_signal_sent(
    signal: Signal,
    db_path: Path = DATABASE_PATH
) -> bool:
    """Check whether a signal has already been sent."""

    record = get_signal(signal, db_path)

    return record is not None and record["status"] == "SENT"


def mark_signal_sent(
    signal: Signal,
    db_path: Path = DATABASE_PATH
) -> bool:
    """Mark a signal as successfully sent."""

    with get_connection(db_path) as connection:

        cursor = connection.execute("""
            UPDATE signals
            SET status = 'SENT',
                sent_at = CURRENT_TIMESTAMP
            WHERE symbol = ?
                AND strategy = ?
                AND timeframe = ?
                AND candle_date = ?
                AND status IN ('PENDING', 'FAILED')
        """, get_signal_identity(signal))

        return cursor.rowcount == 1


def mark_signal_failed(
    signal: Signal,
    db_path: Path = DATABASE_PATH
) -> bool:
    """Mark an unsuccessful notification attempt."""

    with get_connection(db_path) as connection:

        cursor = connection.execute("""
            UPDATE signals
            SET status = 'FAILED',
                sent_at = NULL
            WHERE symbol = ?
                AND strategy = ?
                AND timeframe = ?
                AND candle_date = ?
                AND status IN ('PENDING', 'FAILED')
        """, get_signal_identity(signal))

        return cursor.rowcount == 1
