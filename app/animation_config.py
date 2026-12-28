import os
from pathlib import Path

from app.models import Signal, SignalStatus


BASE_DIR = Path(__file__).resolve().parent.parent

ANIMATION_DIR = BASE_DIR / "assets" / "animations"


STRATEGY_ANIMATIONS = {

    "EMA_5_21_CROSSOVER": "ema_5_21_crossover",

    "WMA_20_CROSSOVER": "wma_20_crossover"

}


STATUS_SUFFIXES = {

    SignalStatus.EARLY: "early",

    SignalStatus.CONFIRMED: "confirmed",

    SignalStatus.INVALIDATED: "invalidated"

}


def animations_enabled() -> bool:
    """Check whether animated notifications are enabled."""

    value = os.getenv(
        "TELEGRAM_ANIMATIONS_ENABLED",
        "false"
    )

    return value.strip().lower() in (
        "true",
        "1",
        "yes",
        "on"
    )


def get_animation_path(
    signal: Signal,
    animation_dir: Path | None = None
) -> Path | None:
    """Resolve the animation for a strategy and status."""

    if animation_dir is None:

        animation_dir = ANIMATION_DIR

    animation_dir = Path(animation_dir)

    strategy_name = STRATEGY_ANIMATIONS.get(
        signal.strategy
    )

    if strategy_name is None:

        return None

    status_suffix = STATUS_SUFFIXES.get(
        signal.signal_status
    )

    if status_suffix is None:

        return None

    filename = (
        f"{strategy_name}_{status_suffix}.gif"
    )

    animation_path = animation_dir / filename

    if not animation_path.is_file():

        return None

    return animation_path