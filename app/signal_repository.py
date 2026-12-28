import sqlite3

from pathlib import Path
from datetime import datetime

from app.database import (
    DATABASE_PATH,
    get_connection
)

from app.models import (
    Signal,
    MACDValues,
    SignalStatus
)


def get_signal_identity(
    signal: Signal
) -> tuple[str, str, str, str]:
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
                histogram_monthly,

                signal_status,

                signal_age,
                current_price,
                is_valid
            )

            VALUES (
                ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?,
                ?, ?, ?
            )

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
            monthly.histogram,

            signal.signal_status.value,

            signal.signal_age,
            signal.current_price,
            signal.is_valid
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
    """Check whether the current signal status was sent."""

    record = get_signal(
        signal,
        db_path
    )

    return (
        record is not None
        and record["signal_status"]
            == signal.signal_status.value
        and record["status"] == "SENT"
    )


def mark_signal_sent(
    signal: Signal,
    db_path: Path = DATABASE_PATH
) -> bool:
    """Mark the specified signal status as sent."""

    with get_connection(db_path) as connection:

        cursor = connection.execute("""
            UPDATE signals

            SET status = 'SENT',
                sent_at = CURRENT_TIMESTAMP

            WHERE symbol = ?
                AND strategy = ?
                AND timeframe = ?
                AND candle_date = ?

                AND signal_status = ?

                AND status IN (
                    'PENDING',
                    'FAILED'
                )

        """, (
            *get_signal_identity(signal),
            signal.signal_status.value
        ))

        return cursor.rowcount == 1


def mark_signal_failed(
    signal: Signal,
    db_path: Path = DATABASE_PATH
) -> bool:
    """Mark a failed notification attempt."""

    with get_connection(db_path) as connection:

        cursor = connection.execute("""
            UPDATE signals

            SET status = 'FAILED',
                sent_at = NULL

            WHERE symbol = ?
                AND strategy = ?
                AND timeframe = ?
                AND candle_date = ?

                AND signal_status = ?

                AND status IN (
                    'PENDING',
                    'FAILED'
                )

        """, (
            *get_signal_identity(signal),
            signal.signal_status.value
        ))

        return cursor.rowcount == 1


def finalize_signal(
    signal: Signal,
    db_path: Path = DATABASE_PATH
) -> bool:
    """Finalize an existing early signal."""

    if signal.signal_status not in (
        SignalStatus.CONFIRMED,
        SignalStatus.INVALIDATED
    ):

        raise ValueError(
            "Final signal status must be "
            "CONFIRMED or INVALIDATED."
        )

    daily = signal.macd_daily or MACDValues()
    weekly = signal.macd_weekly or MACDValues()
    monthly = signal.macd_monthly or MACDValues()

    with get_connection(db_path) as connection:

        cursor = connection.execute("""
            UPDATE signals

            SET

                signal_status = ?,
                price = ?,

                rsi_daily = ?,
                rsi_weekly = ?,
                rsi_monthly = ?,

                macd_daily = ?,
                macd_weekly = ?,
                macd_monthly = ?,

                histogram_daily = ?,
                histogram_weekly = ?,
                histogram_monthly = ?,

                signal_age = ?,
                current_price = ?,
                is_valid = ?,

                status = 'PENDING',
                sent_at = NULL

            WHERE symbol = ?
                AND strategy = ?
                AND timeframe = ?
                AND candle_date = ?

                AND signal_status = 'EARLY'

        """, (
            signal.signal_status.value,
            signal.price,

            signal.rsi_daily,
            signal.rsi_weekly,
            signal.rsi_monthly,

            daily.macd,
            weekly.macd,
            monthly.macd,

            daily.histogram,
            weekly.histogram,
            monthly.histogram,

            signal.signal_age,
            signal.current_price,
            signal.is_valid,

            *get_signal_identity(signal)
        ))

        return cursor.rowcount == 1


def get_early_signals(
    symbol: str | None = None,
    db_path: Path = DATABASE_PATH
) -> list[sqlite3.Row]:
    """Retrieve signals waiting for final confirmation."""

    with get_connection(db_path) as connection:

        if symbol is not None:

            return connection.execute("""
                SELECT *
                FROM signals

                WHERE signal_status = 'EARLY'

                    AND symbol = ?

                ORDER BY id

            """, (symbol,)).fetchall()

        return connection.execute("""
            SELECT *
            FROM signals

            WHERE signal_status = 'EARLY'

            ORDER BY id

        """).fetchall()


def get_pending_notifications(
    db_path: Path = DATABASE_PATH
) -> list[sqlite3.Row]:
    """Retrieve notifications waiting to be sent or retried."""

    with get_connection(db_path) as connection:

        return connection.execute("""
            SELECT *
            FROM signals

            WHERE status IN (
                'PENDING',
                'FAILED'
            )

            ORDER BY id

        """).fetchall()


def record_to_signal(
    record: sqlite3.Row
) -> Signal:
    """Convert a database record into a Signal object."""

    def build_macd(
        timeframe: str
    ) -> MACDValues:

        macd = record[
            f"macd_{timeframe}"
        ]

        histogram = record[
            f"histogram_{timeframe}"
        ]

        signal_line = (
            macd - histogram
            if macd is not None
            and histogram is not None
            else None
        )

        return MACDValues(
            macd=macd,
            signal=signal_line,
            histogram=histogram
        )

    return Signal(
        symbol=record["symbol"],

        strategy=record["strategy"],

        timeframe=record["timeframe"],

        price=record["price"],

        candle_date=datetime.fromisoformat(
            record["candle_date"]
        ),

        rsi_daily=record["rsi_daily"],
        rsi_weekly=record["rsi_weekly"],
        rsi_monthly=record["rsi_monthly"],

        macd_daily=build_macd("daily"),
        macd_weekly=build_macd("weekly"),
        macd_monthly=build_macd("monthly"),

        signal_status=SignalStatus(
            record["signal_status"]
        ),

        signal_age=record["signal_age"],

        current_price=record["current_price"],

        is_valid=(
            bool(record["is_valid"])
            if record["is_valid"] is not None
            else None
        )
    )