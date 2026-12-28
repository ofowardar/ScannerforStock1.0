# BIST Scanner

![Version](https://img.shields.io/badge/version-v1.2.0-blue)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB)
![Tests](https://img.shields.io/badge/tests-428%20passed-brightgreen)
![Database](https://img.shields.io/badge/database-SQLite-003B57)
![Telegram](https://img.shields.io/badge/Telegram-Bot%20API-26A5E4)

A modular Python-based stock market scanning and technical signal
detection system designed for Borsa Istanbul (BIST).

BIST Scanner automatically evaluates configurable technical trading
strategies across selected BIST indices, detects signals on both
open and closed candles, evaluates their ongoing validity, and
delivers animated notifications through Telegram.

## Features

### Market Data and Scanning

- Automated BIST stock scanning
- Configurable stock index selection
- Daily and weekly technical signal detection
- Intrabar signal detection before candle close
- Recent crossover detection using configurable lookback windows
- Continuous signal validity evaluation
- Exchange calendar and timezone-aware candle management
- Open weekly and monthly candle reconstruction from daily data
- Market data validation and snapshot reuse
- Multi-timeframe RSI and MACD analysis

### Strategy Architecture

- Modular and extensible strategy architecture
- Abstract base strategy interface
- Reusable crossover strategy implementation
- Centralized strategy registry
- Centralized strategy configuration
- Configurable strategy activation
- Dynamic timeframe management
- Independent strategy evaluation

### Signal Management

- Signal lifecycle management
- Signal age calculation
- Crossover price and latest evaluated price tracking
- Percentage price change since crossover
- Persistent SQLite signal storage
- Automatic database schema migration
- Notification deduplication and retry mechanism

### Telegram Notifications

- Turkish Telegram notifications
- Strategy-specific animated GIF notifications
- Status-specific animations
- Persistent Telegram media caching
- SHA-256-based animation identification
- Bot-specific media cache isolation
- Automatic recovery from invalid cached file IDs
- Text notification fallback for supported failure cases

### Automation and Testing

- Automated scheduled scanning
- Unit and integration testing
- End-to-end signal lifecycle testing
- 428 passing automated tests

## Supported Strategies

| Strategy | Timeframe | Signal Condition |
|---|---|---|
| WMA(20) Crossover | Weekly (1W) | Price crosses above WMA(20) |
| EMA(5/21) Crossover | Daily (1D) | EMA(5) crosses above EMA(21) |

Daily, weekly, and monthly RSI and MACD values are provided
as additional analytical information.

Monthly data is used for indicator enrichment,
not as an independent signal-generating strategy.

## Strategy Configuration

Strategies are configured centrally in:

```text
app/strategy_config.py
```

Default strategy settings:

| Setting | EMA(5/21) | WMA(20) |
|---|---|---|
| Timeframe | 1D | 1W |
| Closed Candle Lookback | 3 | 2 |
| Intrabar Detection | Enabled | Enabled |
| Continuous Validity | Enabled | Enabled |
| Strategy Enabled | Yes | Yes |

Strategies can be enabled, disabled, or configured without
modifying the main scanning workflow.

Timeframe-specific settings are maintained in:

```text
app/timeframe_config.py
```

The current implementation supports daily, weekly,
and monthly market data processing.

## Signal Lookback and Validity

BIST Scanner evaluates recent closed candles instead of
restricting signal detection to the latest candle.

A recent crossover can generate a confirmed signal when
the configured validity condition remains satisfied.

By default, continuous validity is required from the
original crossover candle to the latest evaluable candle.

The application provides:

- Original crossover candle date
- Signal age in timeframe-specific candles
- Original crossover price
- Latest evaluated price
- Percentage price change since crossover
- Signal validity status

The original crossover candle remains part of the signal
identity, preventing duplicate notifications on subsequent scans.

Signal age includes the current open candle when it is
available and included in the evaluation.

## Signal Lifecycle

BIST Scanner supports three technical signal states:

| Status | Description |
|---|---|
| EARLY | A signal detected before candle closure |
| CONFIRMED | A crossover confirmed at candle closure |
| INVALIDATED | An early signal whose crossover condition is not satisfied at candle closure |

An early signal is stored and monitored until its original
candle can be evaluated after the closing time and
confirmation buffer.

```mermaid
flowchart TD
    A[Strategy Condition Detected] --> B{Candle State}
    B -->|Open| C[EARLY]
    B -->|Closed and Buffer Completed| D[CONFIRMED]
    C --> E[Wait for Candle Close]
    E --> F{Evaluate Original Candle}
    F -->|Crossover Valid| D
    F -->|Crossover Invalid| G[INVALIDATED]
    F -->|Insufficient Data| E
```

Technical confirmation and ongoing signal validity
are evaluated separately.

A historically confirmed crossover does not necessarily
remain technically valid in subsequent candles.

Repeated notifications for the same signal state are suppressed.

Technical signal states are managed independently from
notification delivery states:

- PENDING
- SENT
- FAILED

## System Architecture

```mermaid
flowchart TD
    A[Scheduler or Manual Execution] --> B[Main Application]
    B --> C[Scanner Engine]

    C --> D[Symbol Provider]
    C --> E[Market Data Provider]
    E --> F[Candle Management]

    C --> G[Strategy Engine]
    G --> H[Strategy Registry]
    H --> I[EMA Crossover Strategy]
    H --> J[WMA Crossover Strategy]

    I --> K[Indicator Engine]
    J --> K

    L[Strategy Configuration] --> G
    M[Timeframe Configuration] --> C

    G --> C
    C --> B

    B --> N[Signal Repository]
    N <--> O[(Signal Database)]

    N --> P[Notification Queue]
    P --> Q[Message Formatter]
    Q --> R[Telegram Notifier]

    S[Animation Configuration] --> R
    T[Animation Assets] --> R

    R <--> U[(Media Cache)]
    R --> V[Telegram Bot API]
```

The application separates market data retrieval, technical
analysis, strategy evaluation, signal persistence, scheduling,
and notification processing into independent components.

## Modular Strategy Architecture

Strategies are implemented using a common abstraction
and registered through a centralized strategy registry.

```mermaid
classDiagram
    BaseStrategy <|-- CrossoverStrategy
    CrossoverStrategy <|-- EMACrossoverStrategy
    CrossoverStrategy <|-- WMACrossoverStrategy

    StrategyRegistry --> BaseStrategy
    StrategyEngine --> StrategyRegistry
    ScannerEngine --> StrategyEngine
```

The architecture is designed to simplify the addition of
new technical strategies without restructuring the
entire scanner.

Future timeframe support may still require additional
market data handling and candle management implementation.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application development |
| Pandas | Financial time-series processing |
| NumPy | Numerical computing |
| yfinance | OHLCV market data retrieval |
| borsapy | BIST index constituent retrieval |
| exchange_calendars | Trading calendar management |
| SQLite | Persistent signal storage and media caching |
| APScheduler | Automated scan scheduling |
| Requests | Telegram Bot API integration |
| python-dotenv | Environment configuration |
| SHA-256 | Animation content identification |
| Pytest | Automated testing |

## Installation

### Requirements

- Python 3.10 or later-compatible environment
- Internet connection
- Telegram bot token
- Telegram chat ID

The application has been developed and tested on Windows
using Python 3.10.10.

Compatibility with other Python versions and operating
systems has not yet been independently verified.

### Clone the Repository

```bash
git clone https://github.com/ofowardar/ScannerforStock1.0.git
cd ScannerforStock1.0
```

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
been independently validated.

## Configuration

Create a `.env` file in the project root using
`.env.example` as a template.

```env
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id

BIST_INDEX=XU030

TELEGRAM_ANIMATIONS_ENABLED=false
```

### Index Selection

| Index Code | Description |
|---|---|
| XU030 | BIST 30 |
| XU100 | BIST 100 |
| XKTUM | BIST All |

The application defaults to XU030 if BIST_INDEX
is not specified.

Change BIST_INDEX to configure the scan universe
without modifying the application source code.

Index availability depends on the underlying
data provider.

### Animation Configuration

Enable animated Telegram notifications:

```env
TELEGRAM_ANIMATIONS_ENABLED=true
```

Disable animated notifications:

```env
TELEGRAM_ANIMATIONS_ENABLED=false
```

Animations are disabled by default.

Never commit your actual `.env` file or Telegram
credentials to version control.

## Usage

### Manual Scan

Run a single scan:

```bash
python main.py
```

The application retrieves market data, evaluates
registered strategies, updates the signal database,
and processes pending Telegram notifications.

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

A 15-minute confirmation buffer is used after the
scheduled candle closing time before final evaluation.

The application must remain running for scheduled scans.

Press Ctrl+C to stop the scheduler.

## Telegram Notifications

Example notification using illustrative market values:

```text
🚨 EMA(5/21) YUKARI KESİŞİM
#TEST | 1D (GÜNLÜK)

🟢 ONAYLANMIŞ SİNYAL
✓ KAPANIŞ ONAYLANDI
🟢 SİNYAL KOŞULU DEVAM EDİYOR

⏳ Kesişim: 2 mum önce

📊 MTF RSI (14)
Günlük: 🟢 53.20
Haftalık: 🔴 30.81
Aylık: 🔴 37.50

📈 MTF MACD (12,26,9)
Günlük: MACD 🔴 Negatif | Histogram 🟢 Pozitif
Haftalık: MACD 🔴 Negatif | Histogram 🔴 Negatif
Aylık: MACD 🟢 Pozitif | Histogram 🔴 Negatif

💰 Kesişim fiyatı: 4.26 TL
💰 Tarama fiyatı: 4.22 TL
📉 Kesişimden itibaren değişim: -%0.94

ℹ️ Yaş, tarama fiyatı ve geçerlilik bilgileri
kayıtlı değerlendirmeye aittir.

📅 Mum başlangıcı: 24.12.2026
```

## Animated Strategy Notifications

Each supported strategy has a dedicated animation
for every technical signal status.

### EMA(5/21) Crossover

| EARLY | CONFIRMED | INVALIDATED |
|---|---|---|
| ![EMA Early](assets/animations/ema_5_21_crossover_early.gif) | ![EMA Confirmed](assets/animations/ema_5_21_crossover_confirmed.gif) | ![EMA Invalidated](assets/animations/ema_5_21_crossover_invalidated.gif) |

### WMA(20) Crossover

| EARLY | CONFIRMED | INVALIDATED |
|---|---|---|
| ![WMA Early](assets/animations/wma_20_crossover_early.gif) | ![WMA Confirmed](assets/animations/wma_20_crossover_confirmed.gif) | ![WMA Invalidated](assets/animations/wma_20_crossover_invalidated.gif) |

Animations are illustrative visual representations
of technical strategies.

They do not display actual historical or
real-time stock price charts.

When animations are enabled, the notification text
is attached to the corresponding animation.

The application supports text-only fallback when
animation delivery is explicitly determined to be unsuitable.

## Telegram Media Cache

BIST Scanner uses a persistent media cache to avoid
repeated uploads of identical animation files.

The cache is stored independently from the signal database:

```text
data/telegram_media_cache.db
```

Each cached animation is identified by:

```text
bot_id + SHA-256 file hash
```

The bot token itself is not stored in the media cache.

### Cache Workflow

```mermaid
flowchart TD
    A[Animation Notification] --> B[Calculate SHA-256 Hash]
    B --> C{Cached File ID Available?}

    C -->|No| D[Upload Animation]
    D --> E{Upload Successful?}
    E -->|Yes| F[Store Returned File ID]
    F --> G[Notification Delivered]
    E -->|No| H[Evaluate Failure]

    C -->|Yes| I[Send Using Cached File ID]
    I --> J{Telegram Response}
    J -->|Success| G
    J -->|Explicit Invalid File ID| K[Invalidate Cache Entry]
    K --> D
    J -->|Other Failure| H

    H -->|Explicit Media Rejection| L[Text Fallback]
    H -->|Ambiguous Delivery Failure| M[Retry on Subsequent Run]
```

Benefits:

- Reduced repeated file uploads
- Lower network bandwidth usage
- Potentially faster notification delivery
- Persistent cache across application restarts
- Automatic cache miss when animation content changes
- Isolation between different Telegram bots
- Recovery from explicitly rejected cached file IDs

### Live Cache Validation

The media cache was successfully tested using
actual Telegram animation notifications.

First delivery:

```text
[MEDIA CACHE] MISS | ema_5_21_crossover_early.gif
[MEDIA CACHE] SAVED | ema_5_21_crossover_early.gif
AnimationDelivery.SENT
```

Subsequent delivery:

```text
[MEDIA CACHE] HIT | ema_5_21_crossover_early.gif
[MEDIA CACHE] SAVED | ema_5_21_crossover_early.gif
AnimationDelivery.SENT
```

The second delivery reused the stored Telegram file ID
instead of uploading the GIF file again.

## Database

The application automatically creates the signal
database at:

```text
data/scanner.db
```

The database stores:

- Signal identity
- Symbol and strategy
- Timeframe and candle timestamp
- Crossover price
- Latest evaluated price
- Signal age
- Signal validity
- RSI and MACD indicator values
- Technical signal status
- Notification delivery status
- Creation and notification timestamps

Each signal is uniquely identified by:

```text
symbol + strategy + timeframe + candle_date
```

Failed and pending notifications are retried during
subsequent application runs.

Existing early signals are updated in place when
their final technical state is determined.

Database schema migrations preserve existing
signal records.

Runtime databases are excluded from version control.

## Project Structure

```text
BIST Scanner/
├── app/
│   ├── strategies/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── crossover.py
│   │   ├── defaults.py
│   │   ├── ema_crossover.py
│   │   ├── registry.py
│   │   └── wma_crossover.py
│   ├── __init__.py
│   ├── animation_config.py
│   ├── candle_utils.py
│   ├── database.py
│   ├── indicator_engine.py
│   ├── market_data_provider.py
│   ├── media_cache.py
│   ├── message_formatter.py
│   ├── models.py
│   ├── scanner_engine.py
│   ├── scheduler.py
│   ├── signal_repository.py
│   ├── strategy_config.py
│   ├── strategy_engine.py
│   ├── symbol_provider.py
│   ├── telegram_notifier.py
│   └── timeframe_config.py
├── assets/
│   └── animations/
│       ├── tools/
│       │   └── generate_strategy_animations.py
│       ├── ema_5_21_crossover_confirmed.gif
│       ├── ema_5_21_crossover_early.gif
│       ├── ema_5_21_crossover_invalidated.gif
│       ├── wma_20_crossover_confirmed.gif
│       ├── wma_20_crossover_early.gif
│       └── wma_20_crossover_invalidated.gif
├── data/
│   ├── scanner.db
│   └── telegram_media_cache.db
├── tests/
│   ├── test_animation_config.py
│   ├── test_candle_utils.py
│   ├── test_database.py
│   ├── test_dynamic_scanner.py
│   ├── test_indicator_engine.py
│   ├── test_main.py
│   ├── test_market_data_provider.py
│   ├── test_media_cache.py
│   ├── test_message_formatter.py
│   ├── test_models.py
│   ├── test_modular_strategies.py
│   ├── test_scanner_engine.py
│   ├── test_scheduler.py
│   ├── test_signal_repository.py
│   ├── test_strategy_base.py
│   ├── test_strategy_engine.py
│   ├── test_strategy_integration.py
│   ├── test_strategy_registry.py
│   └── test_telegram_notifier.py
├── .env.example
├── .gitignore
├── main.py
├── pytest.ini
├── README.md
├── requirements.txt
└── run_scheduler.py
```

The data directory contains runtime-generated
databases and is illustrated for architectural clarity.

## Testing

Run the complete automated test suite:

```bash
python -m pytest -v
```

For a compact summary:

```bash
python -m pytest -q
```

Current test status:

```text
428 passed in 5.67s
```

### Test Coverage Areas

- Technical indicator calculations
- Strategy and crossover detection
- Abstract strategy interface
- Modular strategy evaluation
- Strategy registry management
- Dynamic scanner integration
- Signal lookback and continuous validity
- Open and closed candle management
- Trading calendar integration
- Market data validation and reconstruction
- SQLite schema migration
- Signal lifecycle transitions
- Notification deduplication and retry
- Telegram message formatting
- Animation selection
- Animation delivery and fallback
- Media cache persistence
- Bot-specific cache isolation
- Cache invalidation
- Cache failure handling
- End-to-end application integration

External services are mocked in automated integration tests.

Live market data and Telegram connectivity
are validated separately.

The test count represents passing automated
test cases, not a code coverage percentage.

## Live Validation

### BIST 30 Scan

A previously observed BIST 30 market data scan
produced the following results:

| Metric | Result |
|---|---|
| Scanned symbols | 30 |
| Successful scans | 30 |
| Failed scans | 0 |
| Scan duration | 24.09 seconds |
| Average time per symbol | 0.80 seconds |
| Duplicate signal suppression | Verified |

### BIST All Lookback Validation

A broader market scan produced:

| Metric | Result |
|---|---|
| Scanned symbols | 236 |
| Successful scans | 236 |
| Failed scans | 0 |
| Total detected signals | 42 |

Observed signal distribution:

| Timeframe | Signal Age | Status | Count |
|---|---|---|---|
| 1D | 0 | CONFIRMED | 11 |
| 1D | 1 | CONFIRMED | 9 |
| 1D | 2 | CONFIRMED | 5 |
| 1W | 0 | EARLY | 5 |
| 1W | 1 | CONFIRMED | 9 |
| 1W | 2 | CONFIRMED | 3 |

### Telegram Validation

- Live text notification delivery verified
- Live animation delivery verified
- Media cache MISS behavior verified
- Media cache HIT behavior verified
- Signal lifecycle notification updates observed
- Failed notification retry behavior observed

Market scan results represent previously observed
executions and are not guaranteed performance benchmarks.

## Known Limitations

- Current signal-generating strategies support daily
  and weekly timeframes.

- Hourly and four-hour candle scanning are not
  yet implemented.

- Yahoo Finance data may be delayed, incomplete,
  or temporarily unavailable.

- Candle reconstruction depends on the quality and
  availability of the underlying daily market data.

- The confirmation buffer does not independently
  guarantee final market data freshness.

- Intrabar signals are detected at scan times,
  not through continuous real-time streaming.

- Stored notification data represents the recorded
  evaluation snapshot rather than a continuously
  updated market view.

- Strategy animations are illustrative and do not
  represent actual stock price charts.

- Notification processing assumes a single
  scanner instance.

- Exactly-once Telegram delivery is not guaranteed
  in ambiguous network failure scenarios.

- Historical signal and notification event tracking
  remains limited.

- Strategy profitability has not been established
  through a dedicated backtesting engine.

## Version History

| Version | Description |
|---|---|
| v1.0.0 | Initial functional MVP |
| v1.0.1 | Market data reliability improvements |
| v1.1.0 | Signal lookback and validity tracking |
| v1.2.0 | Modular strategy architecture, animated notifications, and persistent media caching |

## Roadmap

### Core Infrastructure

- [x] Market data provider
- [x] BIST symbol provider
- [x] Technical indicator engine
- [x] Strategy engine
- [x] Scanner engine
- [x] Telegram integration
- [x] Signal persistence and deduplication
- [x] Automated scheduling
- [x] Intrabar signal detection
- [x] Market data reliability improvements

### Strategy and Notification Architecture

- [x] Configurable strategy registry
- [x] Centralized strategy configuration
- [x] Abstract base strategy interface
- [x] Modular strategy architecture
- [x] Dynamic timeframe configuration
- [x] Signal lookback detection
- [x] Continuous validity evaluation
- [x] Signal age tracking
- [x] Price change tracking
- [x] Animated strategy notifications
- [x] Persistent Telegram media caching

### Planned Improvements

- [ ] Hourly (1H) timeframe support
- [ ] Four-hour (4H) timeframe support
- [ ] Strategy-specific scheduling
- [ ] Multi-timeframe setup engine
- [ ] Market data caching
- [ ] Concurrent stock scanning
- [ ] Windows service deployment
- [ ] Structured application logging
- [ ] Backtesting engine
- [ ] Signal performance analytics
- [ ] Web dashboard

## Disclaimer

BIST Scanner is developed for educational, research,
and technical market analysis purposes.

Generated signals do not constitute investment advice
or guarantee profitable trading outcomes.

The application does not execute financial transactions.

## Author

**Ömer Faruk Özvardar**

Computer Engineer

GitHub: https://github.com/ofowardar