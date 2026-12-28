from dataclasses import dataclass


@dataclass(frozen=True)
class TimeframeConfig:

    period: str

    interval: str

    requires_daily_snapshot: bool = False


TIMEFRAME_CONFIGS = {

    "1D": TimeframeConfig(
        period="1y",
        interval="1d"
    ),

    "1W": TimeframeConfig(
        period="2y",
        interval="1wk",
        requires_daily_snapshot=True
    ),

    "1M": TimeframeConfig(
        period="5y",
        interval="1mo",
        requires_daily_snapshot=True
    )

}