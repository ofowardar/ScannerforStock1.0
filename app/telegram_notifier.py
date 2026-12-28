import os
import sqlite3

from io import BytesIO
from enum import Enum
from pathlib import Path

import requests
from dotenv import load_dotenv

from app.media_cache import (
    MediaCache,
    MEDIA_CACHE_PATH,
    calculate_file_hash,
    get_bot_id
)


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


CAPTION_MAX_LENGTH = 1024

MESSAGE_TIMEOUT = 15

ANIMATION_TIMEOUT = 30


class AnimationDelivery(str, Enum):

    SENT = "SENT"

    FAILED = "FAILED"

    FALLBACK = "FALLBACK"


def get_telegram_credentials() -> tuple[str, str]:
    """Retrieve Telegram configuration."""

    token = os.getenv(
        "TELEGRAM_BOT_TOKEN",
        ""
    ).strip()

    chat_id = os.getenv(
        "TELEGRAM_CHAT_ID",
        ""
    ).strip()

    if not token:

        raise ValueError(
            "TELEGRAM_BOT_TOKEN is missing."
        )

    if not chat_id:

        raise ValueError(
            "TELEGRAM_CHAT_ID is missing."
        )

    return token, chat_id


def get_response_data(
    response: requests.Response
) -> dict:
    """Safely decode the Telegram API response."""

    try:

        data = response.json()

    except ValueError:

        return {}

    if not isinstance(data, dict):

        return {}

    return data


def print_http_error(
    response: requests.Response,
    response_data: dict,
    token: str
) -> None:
    """Log HTTP errors without exposing bot credentials."""

    description = response_data.get(
        "description",
        ""
    )

    if not isinstance(description, str):

        description = ""

    description = description.replace(
        token,
        "[REDACTED]"
    )[:300]

    message = (
        f"[TELEGRAM ERROR] "
        f"HTTP {response.status_code}"
    )

    if description:

        message += f": {description}"

    print(message)


def is_media_rejection(
    response: requests.Response,
    response_data: dict
) -> bool:
    """Determine whether a media request was rejected."""

    if response.status_code != 400:

        return False

    if response_data.get("ok") is not False:

        return False

    description = response_data.get(
        "description",
        ""
    )

    if not isinstance(description, str):

        return False

    description = description.lower()

    media_errors = (
        "wrong file identifier",
        "wrong remote file identifier",
        "wrong file_id",
        "invalid file id",
        "invalid file_id",
        "file reference expired",
        "file_reference_expired",
        "file is too big",
        "file must be non-empty",
        "can't parse input media",
        "failed to process animation",
        "animation is invalid",
        "media_empty",
        "media_invalid"
    )

    return any(
        error in description
        for error in media_errors
    )


def is_cached_id_rejection(
    response: requests.Response,
    response_data: dict
) -> bool:
    """Check whether a cached file ID was explicitly rejected."""

    if response.status_code != 400:

        return False

    if response_data.get("ok") is not False:

        return False

    description = response_data.get(
        "description",
        ""
    )

    if not isinstance(description, str):

        return False

    description = description.lower()

    invalid_id_errors = (
        "wrong file identifier",
        "wrong remote file identifier",
        "wrong file_id",
        "invalid file id",
        "invalid file_id",
        "file reference expired",
        "file_reference_expired"
    )

    return any(
        error in description
        for error in invalid_id_errors
    )


def extract_animation_file_id(
    response_data: dict
) -> str | None:
    """Extract the reusable animation ID."""

    result = response_data.get(
        "result"
    )

    if not isinstance(result, dict):

        return None

    animation = result.get(
        "animation"
    )

    if not isinstance(animation, dict):

        return None

    file_id = animation.get(
        "file_id"
    )

    if (
        not isinstance(file_id, str)
        or not file_id.strip()
    ):

        return None

    return file_id


def get_cached_animation(
    cache: MediaCache,
    bot_id: str,
    file_hash: str
) -> str | None:
    """Read the media cache without blocking delivery."""

    try:

        return cache.get(
            bot_id=bot_id,
            file_hash=file_hash
        )

    except (
        sqlite3.Error,
        OSError,
        ValueError
    ):

        print(
            "[MEDIA CACHE] "
            "Cache read failed. Using direct upload."
        )

        return None


def save_cached_animation(
    cache: MediaCache,
    bot_id: str,
    file_hash: str,
    file_name: str,
    response_data: dict
) -> None:
    """Cache a successfully delivered animation."""

    file_id = extract_animation_file_id(
        response_data
    )

    if file_id is None:

        return

    try:

        cache.save(
            bot_id=bot_id,
            file_hash=file_hash,
            file_name=file_name,
            file_id=file_id
        )

        print(
            f"[MEDIA CACHE] SAVED | {file_name}"
        )

    except (
        sqlite3.Error,
        OSError,
        ValueError
    ):

        print(
            "[MEDIA CACHE] "
            "Cache write failed."
        )


def invalidate_cached_animation(
    cache: MediaCache,
    bot_id: str,
    file_hash: str,
    file_id: str
) -> None:
    """Remove a rejected cached animation."""

    try:

        cache.invalidate(
            bot_id=bot_id,
            file_hash=file_hash,
            expected_file_id=file_id
        )

    except (
        sqlite3.Error,
        OSError,
        ValueError
    ):

        print(
            "[MEDIA CACHE] "
            "Cache invalidation failed."
        )


def send_telegram_message(
    message: str
) -> bool:
    """Send a text message using Telegram Bot API."""

    token, chat_id = get_telegram_credentials()

    if not message.strip():

        raise ValueError(
            "Telegram message cannot be empty."
        )

    url = (
        f"https://api.telegram.org/"
        f"bot{token}/sendMessage"
    )

    payload = {
        "chat_id": chat_id,
        "text": message
    }

    try:

        response = requests.post(
            url,
            json=payload,
            timeout=MESSAGE_TIMEOUT
        )

        response_data = get_response_data(
            response
        )

        if not response.ok:

            print_http_error(
                response,
                response_data,
                token
            )

            return False

        return response_data.get("ok") is True

    except requests.Timeout:

        print(
            "[TELEGRAM ERROR] Request timed out."
        )

        return False

    except requests.RequestException:

        print(
            "[TELEGRAM ERROR] Request failed."
        )

        return False


def send_telegram_animation(
    message: str,
    animation_path: Path
) -> AnimationDelivery:
    """Send an animation using the persistent media cache."""

    token, chat_id = get_telegram_credentials()

    if not message.strip():

        raise ValueError(
            "Telegram message cannot be empty."
        )

    caption_length = (
        len(message.encode("utf-16-le")) // 2
    )

    if caption_length > CAPTION_MAX_LENGTH:

        print(
            "[TELEGRAM MEDIA] "
            "Caption too long. Text fallback required."
        )

        return AnimationDelivery.FALLBACK

    animation_path = Path(
        animation_path
    )

    try:

        animation_content = (
            animation_path.read_bytes()
        )

    except OSError:

        print(
            "[TELEGRAM MEDIA] "
            "Animation unavailable. Text fallback required."
        )

        return AnimationDelivery.FALLBACK

    if not animation_content:

        print(
            "[TELEGRAM MEDIA] "
            "Animation is empty. Text fallback required."
        )

        return AnimationDelivery.FALLBACK

    # Hash the exact bytes that will be uploaded.
    file_hash = calculate_file_hash(
        animation_content
    )

    bot_id = get_bot_id(token)

    cache = MediaCache(
        MEDIA_CACHE_PATH
    )

    cached_file_id = None

    if bot_id is not None:

        cached_file_id = get_cached_animation(
            cache=cache,
            bot_id=bot_id,
            file_hash=file_hash
        )

    url = (
        f"https://api.telegram.org/"
        f"bot{token}/sendAnimation"
    )

    try:

        # Attempt delivery using the cached file ID.
        if cached_file_id is not None:

            print(
                f"[MEDIA CACHE] HIT | "
                f"{animation_path.name}"
            )

            response = requests.post(
                url,
                json={
                    "chat_id": chat_id,
                    "caption": message,
                    "animation": cached_file_id
                },
                timeout=ANIMATION_TIMEOUT
            )

            response_data = get_response_data(
                response
            )

            if (
                response.ok
                and response_data.get("ok") is True
            ):

                save_cached_animation(
                    cache=cache,
                    bot_id=bot_id,
                    file_hash=file_hash,
                    file_name=animation_path.name,
                    response_data=response_data
                )

                return AnimationDelivery.SENT

            if not response.ok:

                print_http_error(
                    response,
                    response_data,
                    token
                )

            if is_cached_id_rejection(
                response,
                response_data
            ):

                print(
                    f"[MEDIA CACHE] INVALID ID | "
                    f"{animation_path.name}"
                )

                invalidate_cached_animation(
                    cache=cache,
                    bot_id=bot_id,
                    file_hash=file_hash,
                    file_id=cached_file_id
                )

                # Continue to a single direct upload
                # only after an explicit ID rejection.

            elif is_media_rejection(
                response,
                response_data
            ):

                return AnimationDelivery.FALLBACK

            else:

                return AnimationDelivery.FAILED

        else:

            print(
                f"[MEDIA CACHE] MISS | "
                f"{animation_path.name}"
            )

        # Upload the exact bytes used for hashing.
        with BytesIO(animation_content) as animation_file:

            response = requests.post(
                url,
                data={
                    "chat_id": chat_id,
                    "caption": message
                },
                files={
                    "animation": (
                        animation_path.name,
                        animation_file,
                        "image/gif"
                    )
                },
                timeout=ANIMATION_TIMEOUT
            )

        response_data = get_response_data(
            response
        )

        if not response.ok:

            print_http_error(
                response,
                response_data,
                token
            )

            if is_media_rejection(
                response,
                response_data
            ):

                return AnimationDelivery.FALLBACK

            return AnimationDelivery.FAILED

        if response_data.get("ok") is True:

            if bot_id is not None:

                save_cached_animation(
                    cache=cache,
                    bot_id=bot_id,
                    file_hash=file_hash,
                    file_name=animation_path.name,
                    response_data=response_data
                )

            return AnimationDelivery.SENT

        return AnimationDelivery.FAILED

    except requests.Timeout:

        print(
            "[TELEGRAM ERROR] "
            "Animation request timed out."
        )

        return AnimationDelivery.FAILED

    except requests.RequestException:

        print(
            "[TELEGRAM ERROR] "
            "Animation request failed."
        )

        return AnimationDelivery.FAILED

    except OSError:

        print(
            "[TELEGRAM ERROR] "
            "Animation upload failed."
        )

        return AnimationDelivery.FAILED