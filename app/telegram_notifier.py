import os
from pathlib import Path

import requests
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def send_telegram_message(message: str) -> bool:
    """Send a message using Telegram Bot API."""

    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()

    if not token:
        raise ValueError("TELEGRAM_BOT_TOKEN is missing.")

    if not chat_id:
        raise ValueError("TELEGRAM_CHAT_ID is missing.")

    if not message.strip():
        raise ValueError("Telegram message cannot be empty.")

    url = f"https://api.telegram.org/bot{token}/sendMessage"

    payload = {
        "chat_id": chat_id,
        "text": message
    }

    try:
        response = requests.post(
            url,
            json=payload,
            timeout=15
        )

        if not response.ok:
            try:
                description = response.json().get(
                    "description","Unkown error"
                )
            except ValueError:
                description = "Invalid API Response"

            print(
                f"[TELEGRAM ERROR] "
                f"HTTP {response.status_code}: {description}"
            )
            return False

        return response.json().get("ok") is True

    except requests.Timeout:
        print("[TELEGRAM ERROR] Request timed out.")
        return False

    except requests.RequestException:
        print("[TELEGRAM ERROR] Request failed.")
        return False