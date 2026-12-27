from time import perf_counter

from app.scanner_engine import scan_index


def main():

    index = "XU030"

    start_time = perf_counter()

    signals = scan_index(index)

    elapsed_time = perf_counter() - start_time

    print("\n" + "=" * 50)
    print("SCAN COMPLETED")
    print("=" * 50)

    print(f"Index: {index}")
    print(f"Total signals: {len(signals)}")
    print(f"Elapsed time: {elapsed_time:.2f} seconds")

    for signal in signals:
        print("\n", signal)


if __name__ == "__main__":
    main()