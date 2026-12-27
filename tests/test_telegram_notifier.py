
from unittest.mock import Mock

import pytest
import requests

from app import telegram_notifier


@pytest.fixture(autouse=True)
def telegram_environment(monkeypatch):

    monkeypatch.setenv(
        "TELEGRAM_BOT_TOKEN",
        "123456:TEST_TOKEN"
    )

    monkeypatch.setenv(
        "TELEGRAM_CHAT_ID",
        "-123456789"
    )


def test_send_telegram_message_success(monkeypatch):

    response = Mock()
    response.ok = True
    response.json.return_value = {"ok": True}

    mock_post = Mock(return_value=response)

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        mock_post
    )

    result = telegram_notifier.send_telegram_message(
        "Test message"
    )

    assert result is True

    mock_post.assert_called_once_with(
        "https://api.telegram.org/bot123456:TEST_TOKEN/sendMessage",
        json={
            "chat_id": "-123456789",
            "text": "Test message"
        },
        timeout=15
    )


def test_send_telegram_message_http_error(
    monkeypatch, capsys
):

    response = Mock()
    response.ok = False
    response.status_code = 400
    response.json.return_value = {
        "ok": False,
        "description": "Bad Request: chat not found"
    }

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        Mock(return_value=response)
    )

    result = telegram_notifier.send_telegram_message(
        "Test message"
    )

    assert result is False

    captured = capsys.readouterr()

    assert "HTTP 400" in captured.out
    assert "chat not found" in captured.out


def test_send_telegram_message_api_failure(monkeypatch):

    response = Mock()
    response.ok = True
    response.json.return_value = {"ok": False}

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        Mock(return_value=response)
    )

    result = telegram_notifier.send_telegram_message(
        "Test message"
    )

    assert result is False


def test_send_telegram_message_timeout(monkeypatch):

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        Mock(side_effect=requests.Timeout)
    )

    result = telegram_notifier.send_telegram_message(
        "Test message"
    )

    assert result is False


def test_send_telegram_message_connection_error(
    monkeypatch
):

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        Mock(side_effect=requests.ConnectionError)
    )

    result = telegram_notifier.send_telegram_message(
        "Test message"
    )

    assert result is False


def test_missing_token(monkeypatch):

    monkeypatch.delenv("TELEGRAM_BOT_TOKEN")

    with pytest.raises(
        ValueError,
        match="TELEGRAM_BOT_TOKEN is missing"
    ):
        telegram_notifier.send_telegram_message(
            "Test message"
        )


def test_missing_chat_id(monkeypatch):

    monkeypatch.delenv("TELEGRAM_CHAT_ID")

    with pytest.raises(
        ValueError,
        match="TELEGRAM_CHAT_ID is missing"
    ):
        telegram_notifier.send_telegram_message(
            "Test message"
        )


def test_empty_message():

    with pytest.raises(
        ValueError,
        match="Telegram message cannot be empty"
    ):
        telegram_notifier.send_telegram_message("   ")
