from time import perf_counter

from app.scanner_engine import scan_index
from app.message_formatter import format_signal_message
from app.telegram_notifier import send_telegram_message


send_telegram_message("Ayıp ettin mehmet abi ayarlarız onu da")

# def main():

#     index = "XU030"

#     start_time = perf_counter()
#     send_telegram_message(f"{index} Endeksi Taraması Başlatılıyor...")
#     signals = scan_index(index)

#     scan_elapsed_time = perf_counter() - start_time

#     sent_count = 0
#     failed_count = 0

#     for signal in signals:

#         message = format_signal_message(signal)

#         try:
#             success = send_telegram_message(message)

#             if success:
#                 sent_count += 1
#                 print(f"[TELEGRAM SUCCESS] {signal.symbol}")
#             else:
#                 failed_count += 1
#                 print(f"[TELEGRAM FAILED] {signal.symbol}")

#         except ValueError as exc:
#             failed_count += 1
#             print(f"[TELEGRAM ERROR] {signal.symbol}: {exc}")

#     total_elapsed_time = perf_counter() - start_time
#     send_telegram_message(f"{index} Endeksi Taraması Başarıyla Tamamlandı...")

#     print("\n" + "=" * 50)
#     print("SCAN COMPLETED")
#     print("=" * 50)

#     print(f"Index: {index}")
#     print(f"Total signals: {len(signals)}")
#     print(f"Sent notifications: {sent_count}")
#     print(f"Failed notifications: {failed_count}")
#     print(f"Scan time: {scan_elapsed_time:.2f} seconds")
#     print(f"Total time: {total_elapsed_time:.2f} seconds")


# if __name__ == "__main__":
#     main()