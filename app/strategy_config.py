from dataclasses import dataclass


@dataclass(frozen=True)
class StrategyConfig:

    timeframe: str

    closed_lookback: int = 3

    detect_intrabar: bool = True

    require_continuous_validity: bool = True

    enabled: bool = True

    def __post_init__(self):

        if self.closed_lookback < 1:

            raise ValueError(
                "Lookback must be at least one candle."
            )


STRATEGY_CONFIGS = {

    "EMA_5_21_CROSSOVER": StrategyConfig(
        timeframe="1D",
        closed_lookback=3,
        detect_intrabar=True,
        require_continuous_validity=True,
        enabled=True
    ),

    "WMA_20_CROSSOVER": StrategyConfig(
        timeframe="1W",
        closed_lookback=2,
        detect_intrabar=True,
        require_continuous_validity=True,
        enabled=True
    )

}