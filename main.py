from time import perf_counter
import os
from dotenv import load_dotenv
from app.scanner_engine import scan_index
from app.message_formatter import format_signal_message
from app.telegram_notifier import send_telegram_message
from app.database import BASE_DIR, initialize_database
from app.models import SignalStatus

from app.signal_repository import (
    save_signal,
    get_signal,
    finalize_signal,
    get_early_signals,
    get_pending_notifications,
    record_to_signal,
    mark_signal_sent,
    mark_signal_failed
)


def main():

    load_dotenv(BASE_DIR / ".env")

    index = (
        os.getenv("BIST_INDEX", "XU030")
        .strip()
        .upper()
    ) or "XU030"

    start_time = perf_counter()

    initialize_database()

    print("[DATABASE] Database initialized.")

    # Retrieve pending early signals
    pending_records = get_early_signals()

    pending_signals = [
        record_to_signal(record)
        for record in pending_records
    ]

    print(
        f"[DATABASE] Pending early signals: "
        f"{len(pending_signals)}"
    )

    scan_start_time = perf_counter()

    # Scan index with pending signals
    if pending_signals:

        signals = scan_index(
            index,
            pending_signals=pending_signals
        )

    else:

        signals = scan_index(index)

    scan_elapsed_time = perf_counter() - scan_start_time

    sent_count = 0
    failed_count = 0
    duplicate_count = 0
    new_signal_count = 0
    confirmed_count = 0
    invalidated_count = 0

    # Process detected and re-evaluated signals
    for signal in signals:

        record = get_signal(signal)

        # New signal
        if record is None:

            # Invalidated signals require an existing early record
            if signal.signal_status == SignalStatus.INVALIDATED:

                print(
                    f"[IGNORED] No early signal found: "
                    f"{signal.symbol} | {signal.strategy}"
                )

                continue

            if save_signal(signal):

                new_signal_count += 1

                print(
                    f"[DATABASE] New signal saved: "
                    f"{signal.symbol} | "
                    f"{signal.strategy} | "
                    f"{signal.signal_status.value}"
                )

                continue

            # Another insert may already have created the record
            record = get_signal(signal)

            if record is None:
                continue

        # Existing signal status
        current_status = SignalStatus(
            record["signal_status"]
        )

        # Finalize an existing early signal
        if (
            current_status == SignalStatus.EARLY
            and signal.signal_status in (
                SignalStatus.CONFIRMED,
                SignalStatus.INVALIDATED
            )
        ):

            if finalize_signal(signal):

                if signal.signal_status == SignalStatus.CONFIRMED:

                    confirmed_count += 1

                else:

                    invalidated_count += 1

                print(
                    f"[STATUS UPDATED] "
                    f"{signal.symbol} | "
                    f"{signal.strategy} | "
                    f"EARLY -> {signal.signal_status.value}"
                )

                continue

        # Existing or already finalized signal
        duplicate_count += 1

        print(
            f"[DUPLICATE] "
            f"{signal.symbol} | "
            f"{signal.strategy} | "
            f"{signal.timeframe}"
        )

    # Retrieve the notification queue
    notification_records = get_pending_notifications()

    print(
        f"[TELEGRAM] Pending notifications: "
        f"{len(notification_records)}"
    )

    # Process notifications independently from the scan
    for record in notification_records:

        signal = record_to_signal(record)

        # Retrieve the latest database record
        current_record = get_signal(signal)

        # Skip records that no longer exist
        if current_record is None:
            continue

        # Skip outdated signal notifications
        if (
            current_record["signal_status"]
            != signal.signal_status.value
        ):
            continue

        # Skip already sent notifications
        if current_record["status"] not in (
            "PENDING",
            "FAILED"
        ):
            continue

        # Use the latest stored signal data
        signal = record_to_signal(current_record)

        message = format_signal_message(signal)

        try:

            success = send_telegram_message(message)

        except ValueError as exc:

            print(
                f"[TELEGRAM ERROR] "
                f"{signal.symbol}: {exc}"
            )

            success = False

        if success:

            mark_signal_sent(signal)

            sent_count += 1

            print(
                f"[TELEGRAM SUCCESS] "
                f"{signal.symbol} | "
                f"{signal.signal_status.value}"
            )

        else:

            mark_signal_failed(signal)

            failed_count += 1

            print(
                f"[TELEGRAM FAILED] "
                f"{signal.symbol} | "
                f"{signal.signal_status.value}"
            )

    total_elapsed_time = perf_counter() - start_time

    print("\n" + "=" * 50)
    print("SCAN COMPLETED")
    print("=" * 50)

    print(f"Index: {index}")
    print(f"Total signals: {len(signals)}")
    print(f"New signals: {new_signal_count}")
    print(f"Confirmed early signals: {confirmed_count}")
    print(f"Invalidated early signals: {invalidated_count}")
    print(f"Duplicate signals: {duplicate_count}")
    print(f"Sent notifications: {sent_count}")
    print(f"Failed notifications: {failed_count}")
    print(f"Scan time: {scan_elapsed_time:.2f} seconds")
    print(f"Total time: {total_elapsed_time:.2f} seconds")


if __name__ == "__main__":
    main()