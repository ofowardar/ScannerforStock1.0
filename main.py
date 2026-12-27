
from time import perf_counter

from app.scanner_engine import scan_index
from app.message_formatter import format_signal_message
from app.telegram_notifier import send_telegram_message

from app.database import initialize_database
from app.signal_repository import (
    save_signal,
    is_signal_sent,
    mark_signal_sent,
    mark_signal_failed
)


def main():

    index = "XU030"

    start_time = perf_counter()

    initialize_database()

    print("[DATABASE] Database initialized.")

    scan_start_time = perf_counter()

    signals = scan_index(index)

    scan_elapsed_time = perf_counter() - scan_start_time

    sent_count = 0
    failed_count = 0
    duplicate_count = 0
    new_signal_count = 0

    for signal in signals:

        is_new = save_signal(signal)

        if is_new:
            new_signal_count += 1

            print(
                f"[DATABASE] New signal saved: "
                f"{signal.symbol} | {signal.strategy}"
            )

        if is_signal_sent(signal):

            duplicate_count += 1

            print(
                f"[DUPLICATE] {signal.symbol} | "
                f"{signal.strategy} | "
                f"{signal.timeframe}"
            )

            continue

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
                f"{signal.symbol}"
            )

        else:

            mark_signal_failed(signal)

            failed_count += 1

            print(
                f"[TELEGRAM FAILED] "
                f"{signal.symbol}"
            )

    total_elapsed_time = perf_counter() - start_time

    print("\n" + "=" * 50)
    print("SCAN COMPLETED")
    print("=" * 50)

    print(f"Index: {index}")
    print(f"Total signals: {len(signals)}")
    print(f"New signals: {new_signal_count}")
    print(f"Duplicate signals: {duplicate_count}")
    print(f"Sent notifications: {sent_count}")
    print(f"Failed notifications: {failed_count}")
    print(f"Scan time: {scan_elapsed_time:.2f} seconds")
    print(f"Total time: {total_elapsed_time:.2f} seconds")


if __name__ == "__main__":
    main()
