# BIST Scanner

A Python-based stock market scanning and technical signal detection
system designed for Borsa Istanbul (BIST).

BIST Scanner automatically evaluates technical trading strategies
across selected BIST indices, detects signals on both open and closed
candles, and delivers notifications through Telegram.

## Features

- Automated BIST stock scanning
- Configurable stock index selection
- Daily and weekly technical signal detection
- Intrabar signal detection before candle close
- Exchange calendar and timezone-aware candle management
- Multi-timeframe RSI and MACD analysis
- Signal lifecycle management
- Persistent SQLite signal storage
- Notification deduplication and retry mechanism
- Turkish Telegram notifications
- Automated scheduled scanning
- Unit and integration testing

## Supported Strategies

| Strategy | Timeframe | Signal Condition |
|---|---|---|
| WMA(20) Crossover | Weekly (1W) | Price crosses above WMA(20) |
| EMA(5/21) Crossover | Daily (1D) | EMA(5) crosses above EMA(21) |

Daily, weekly, and monthly RSI and MACD values are provided
as additional analytical information.

Monthly data is used for indicator enrichment,
not as an independent signal-generating strategy.

## Signal Lifecycle

BIST Scanner supports three technical signal states:

| Status | Description |
|---|---|
| EARLY | A signal detected before the candle closes |
| CONFIRMED | A signal whose condition remains valid after candle closure |
| INVALIDATED | An early signal whose condition is no longer valid at candle closure |

An early signal is stored and monitored until its original candle
can be evaluated after the closing time and confirmation buffer.

```mermaid
flowchart TD
    A[Strategy Condition Detected] --> B{Candle State}
    B -->|Open| C[EARLY]
    B -->|Closed and Buffer Completed| D[CONFIRMED]
    C --> E[Wait for Candle Close]
    E --> F{Evaluate Original Candle}
    F -->|Condition Valid| D
    F -->|Condition Invalid| G[INVALIDATED]
    F -->|Insufficient Data| E
```

Repeated notifications for the same signal state are suppressed.

Technical signal states are managed independently from notification
states: PENDING, SENT, and FAILED.

## System Architecture

```mermaid
flowchart TD
    A[Scheduler or Manual Execution] --> B[Main Application]
    B --> C[Scanner Engine]
    C --> D[Symbol Provider]
    C --> E[Market Data Provider]
    E --> F[Candle Management]
    F --> G[Indicator Engine]
    G --> H[Strategy Engine]
    H --> C
    C --> B
    B --> I[Signal Repository]
    I <--> J[(SQLite Database)]
    I --> K[Notification Queue]
    K --> L[Message Formatter]
    L --> M[Telegram Bot]
```

The application uses a modular architecture to separate
market data retrieval, technical analysis, strategy evaluation,
signal persistence, scheduling, and notification processing.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application development |
| Pandas | Financial time-series processing |
| NumPy | Numerical computing |
| yfinance | OHLCV market data retrieval |
| borsapy | BIST index constituent retrieval |
| exchange_calendars | Trading calendar management |
| SQLite | Persistent signal storage |
| APScheduler | Automated scan scheduling |
| Requests | Telegram Bot API integration |
| python-dotenv | Environment configuration |
| Pytest | Automated testing |

## Installation

### Requirements

- Python 3.10 or later-compatible environment
- Internet connection
- Telegram bot token
- Telegram chat ID

The application has been developed and tested on Windows
using Python 3.10.10.

Compatibility with other Python versions and operating systems
has not yet been verified.

### Create a Virtual Environment

```bash
python -m venv .venv
```

Select the virtual environment interpreter in your IDE
or activate the environment.

### Install Dependencies

```bash
python -m pip install -r requirements.txt
```

The dependency versions are provided in requirements.txt.

A completely fresh environment installation has not yet
been independently validated for the initial MVP.

## Configuration

Create a `.env` file in the project root using `.env.example`
as a template.

```env
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id

BIST_INDEX=XU030
```

### Index Selection

| Index Code | Description |
|---|---|
| XU030 | BIST 30 |
| XU100 | BIST 100 |
| XKTUM | BIST All |

The application defaults to XU030 if BIST_INDEX is not specified.

Change BIST_INDEX to configure the scan universe without
modifying the application source code.

Index availability depends on the underlying data provider.

Never commit your actual `.env` file or Telegram credentials
to version control.

## Usage

### Manual Scan

Run a single scan:

```bash
python main.py
```

The application retrieves market data, evaluates strategies,
updates the signal database, and processes pending Telegram
notifications.

### Automated Scanning

Start the scheduler:

```bash
python run_scheduler.py
```

The scheduler runs scans at the following times:

| Scan | Time |
|---|---|
| Morning Scan | 10:15 |
| Midday Scan | 13:00 |
| Closing Scan | 18:30 |

Timezone: Europe/Istanbul

Scans are scheduled on weekdays, with an additional
exchange calendar check for trading days and holidays.

A 15-minute confirmation buffer is used after the scheduled
candle closing time before final evaluation.

The application must remain running for scheduled scans.

Press Ctrl+C to stop the scheduler.

## Telegram Notifications

Example notification using illustrative market values:

```text
🚨 WMA(20) YUKARI KESİŞİM
#TEST | 1W (HAFTALIK)

🟡 ERKEN SİNYAL
⏳ MUM KAPANIŞI BEKLENİYOR

📊 MTF RSI (14)
Günlük: 🟢 73.35
Haftalık: 🟢 54.82
Aylık: 🔴 46.94

📈 MTF MACD (12,26,9)
Günlük: MACD 🟢 Pozitif | Histogram 🟢 Pozitif
Haftalık: MACD 🔴 Negatif | Histogram 🟢 Pozitif
Aylık: MACD 🟢 Pozitif | Histogram 🔴 Negatif

💰 Tarama fiyatı: 13.60 TL
📅 Mum başlangıcı: 28.12.2026
```

## Database

The application automatically creates an SQLite database at:

```text
data/scanner.db
```

The database stores:

- Signal identity
- Symbol and strategy
- Timeframe and candle timestamp
- Price and indicator values
- Technical signal status
- Notification delivery status
- Creation and notification timestamps

Each signal is uniquely identified by:

```text
symbol + strategy + timeframe + candle_date
```

Failed and pending notifications are retried during
subsequent application runs.

Existing early signals are updated in place when their
final technical state is determined.

## Project Structure

```text
BIST Scanner/
├── app/
│   ├── __init__.py
│   ├── candle_utils.py
│   ├── database.py
│   ├── indicator_engine.py
│   ├── market_data_provider.py
│   ├── message_formatter.py
│   ├── models.py
│   ├── scanner_engine.py
│   ├── scheduler.py
│   ├── signal_repository.py
│   ├── strategy_engine.py
│   ├── symbol_provider.py
│   └── telegram_notifier.py
├── tests/
│   ├── test_candle_utils.py
│   ├── test_database.py
│   ├── test_indicator_engine.py
│   ├── test_main.py
│   ├── test_message_formatter.py
│   ├── test_models.py
│   ├── test_scanner_engine.py
│   ├── test_scheduler.py
│   ├── test_signal_repository.py
│   ├── test_strategy_engine.py
│   └── test_telegram_notifier.py
├── .env.example
├── .gitignore
├── main.py
├── pytest.ini
├── README.md
├── requirements.txt
└── run_scheduler.py
```

## Testing

Run the complete automated test suite:

```bash
python -m pytest -v
```

Current test status:

```text
223 passed
```

The test suite covers:

- Technical indicator calculations
- Strategy and crossover detection
- Open and closed candle management
- Trading calendar integration
- SQLite schema migration
- Signal lifecycle transitions
- Notification deduplication and retry
- Telegram message formatting
- End-to-end application integration

External services are mocked in automated integration tests.

## Live Validation

A live BIST 30 market data scan produced the following results:

| Metric | Result |
|---|---|
| Scanned symbols | 30 |
| Successful scans | 30 |
| Failed scans | 0 |
| Scan duration | 24.09 seconds |
| Average time per symbol | 0.80 seconds |
| Duplicate signal suppression | Verified |

These results represent a single observed scan
and are not a guaranteed performance benchmark.

Live Telegram connectivity was also tested successfully.

## Known Limitations

- Current signal-generating strategies support daily
  and weekly timeframes.
- Hourly and four-hour candle scanning are not yet implemented.
- Yahoo Finance data may be delayed or incomplete.
- The confirmation buffer does not independently guarantee
  final market data freshness.
- Intrabar signals are detected at scheduled scan times,
  not through continuous real-time streaming.
- Notification processing assumes a single scanner instance.
- Exactly-once Telegram delivery is not guaranteed.
- Real market early-to-final signal transitions require
  further observation.
- Historical signal and notification event tracking
  is limited in the initial MVP.

## Roadmap

- [x] Market data provider
- [x] BIST symbol provider
- [x] Technical indicator engine
- [x] Strategy engine
- [x] Scanner engine
- [x] Telegram integration
- [x] Signal persistence and deduplication
- [x] Automated scheduling
- [x] Intrabar signal detection
- [ ] Hourly and four-hour timeframe support
- [ ] Configurable strategy registry
- [ ] Multi-timeframe setup engine
- [ ] Strategy-specific scheduling
- [ ] Backtesting engine
- [ ] Signal performance analytics
- [ ] Web dashboard

## Disclaimer

BIST Scanner is developed for educational, research,
and technical market analysis purposes.

Generated signals do not constitute investment advice
or guarantee profitable trading outcomes.

## Author

Ömer Faruk Özvardar

Computer Engineer