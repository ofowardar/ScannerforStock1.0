
from unittest.mock import Mock

import pytest
import requests

from app import telegram_notifier

@pytest.fixture(autouse=True)
def telegram_environment(
    monkeypatch,
    tmp_path
):

    monkeypatch.setenv(
        "TELEGRAM_BOT_TOKEN",
        "123456:TEST_TOKEN"
    )

    monkeypatch.setenv(
        "TELEGRAM_CHAT_ID",
        "-123456789"
    )

    monkeypatch.setattr(
        telegram_notifier,
        "MEDIA_CACHE_PATH",
        tmp_path / "telegram_media_cache.db"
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


@pytest.fixture
def animation_path(tmp_path):

    path = tmp_path / "test_animation.gif"

    path.write_bytes(b"GIF89a")

    return path


def test_send_animation_success(
    monkeypatch,
    animation_path
):

    response = Mock()

    response.ok = True

    response.json.return_value = {
        "ok": True
    }

    def mock_post(
        url,
        data,
        files,
        timeout
    ):

        assert url.endswith("/sendAnimation")

        assert data == {
            "chat_id": "-123456789",
            "caption": "Test animation"
        }

        filename, file_object, mime_type = (
            files["animation"]
        )

        assert filename == animation_path.name

        assert mime_type == "image/gif"

        assert file_object.read() == b"GIF89a"

        assert timeout == 30

        return response

    notifier = Mock(
        side_effect=mock_post
    )

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        notifier
    )

    result = (
        telegram_notifier.send_telegram_animation(
            "Test animation",
            animation_path
        )
    )

    assert result == (
        telegram_notifier.AnimationDelivery.SENT
    )

    notifier.assert_called_once()


@pytest.mark.parametrize(
    "message",
    [
        "A" * 1025,
        "🚨" * 513
    ]
)
def test_animation_caption_too_long(
    monkeypatch,
    animation_path,
    message
):

    notifier = Mock()

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        notifier
    )

    result = (
        telegram_notifier.send_telegram_animation(
            message,
            animation_path
        )
    )

    assert result == (
        telegram_notifier.AnimationDelivery.FALLBACK
    )

    notifier.assert_not_called()


def test_animation_file_missing(
    monkeypatch,
    tmp_path
):

    notifier = Mock()

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        notifier
    )

    result = (
        telegram_notifier.send_telegram_animation(
            "Test",
            tmp_path / "missing.gif"
        )
    )

    assert result == (
        telegram_notifier.AnimationDelivery.FALLBACK
    )

    notifier.assert_not_called()


@pytest.mark.parametrize(
    "error",
    [
        requests.Timeout,
        requests.ConnectionError
    ]
)
def test_animation_ambiguous_failure(
    monkeypatch,
    animation_path,
    error
):

    notifier = Mock(
        side_effect=error
    )

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        notifier
    )

    result = (
        telegram_notifier.send_telegram_animation(
            "Test",
            animation_path
        )
    )

    assert result == (
        telegram_notifier.AnimationDelivery.FAILED
    )

    notifier.assert_called_once()


@pytest.mark.parametrize(
    "http_status, description, expected",
    [
        (
            400,
            "Bad Request: wrong file identifier",
            telegram_notifier.AnimationDelivery.FALLBACK
        ),
        (
            400,
            "Bad Request: chat not found",
            telegram_notifier.AnimationDelivery.FAILED
        ),
        (
            500,
            "Internal Server Error",
            telegram_notifier.AnimationDelivery.FAILED
        )
    ]
)
def test_animation_http_failure(
    monkeypatch,
    animation_path,
    http_status,
    description,
    expected
):

    response = Mock()

    response.ok = False

    response.status_code = http_status

    response.json.return_value = {
        "ok": False,
        "description": description
    }

    notifier = Mock(
        return_value=response
    )

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        notifier
    )

    result = (
        telegram_notifier.send_telegram_animation(
            "Test",
            animation_path
        )
    )

    assert result == expected

    notifier.assert_called_once()


def test_animation_malformed_response(
    monkeypatch,
    animation_path
):

    response = Mock()

    response.ok = True

    response.json.side_effect = ValueError(
        "Invalid JSON"
    )

    notifier = Mock(
        return_value=response
    )

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        notifier
    )

    result = (
        telegram_notifier.send_telegram_animation(
            "Test",
            animation_path
        )
    )

    assert result == (
        telegram_notifier.AnimationDelivery.FAILED
    )

    notifier.assert_called_once()

import sqlite3


def make_media_response(
    file_id=None,
    status_code=200,
    description=None
):

    response = Mock()

    response.status_code = status_code

    response.ok = status_code < 400

    data = {
        "ok": response.ok
    }

    if file_id is not None:

        data["result"] = {
            "animation": {
                "file_id": file_id
            }
        }

    if description is not None:

        data["description"] = description

    response.json.return_value = data

    return response


def test_animation_cache_reuse(
    monkeypatch,
    animation_path
):

    notifier = Mock(
        return_value=make_media_response(
            file_id="CACHED_FILE_ID"
        )
    )

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        notifier
    )

    first = (
        telegram_notifier.send_telegram_animation(
            "First signal",
            animation_path
        )
    )

    second = (
        telegram_notifier.send_telegram_animation(
            "Second signal",
            animation_path
        )
    )

    assert first == (
        telegram_notifier.AnimationDelivery.SENT
    )

    assert second == (
        telegram_notifier.AnimationDelivery.SENT
    )

    assert notifier.call_count == 2

    first_call = notifier.call_args_list[0]

    second_call = notifier.call_args_list[1]

    # First request uploads the animation.
    assert "files" in first_call.kwargs

    assert first_call.kwargs["data"]["caption"] == (
        "First signal"
    )

    # Second request uses the Telegram file ID.
    assert "files" not in second_call.kwargs

    assert second_call.kwargs["json"] == {
        "chat_id": "-123456789",
        "caption": "Second signal",
        "animation": "CACHED_FILE_ID"
    }


def test_changed_animation_requires_upload(
    monkeypatch,
    animation_path
):

    notifier = Mock(
        side_effect=[
            make_media_response("OLD_FILE_ID"),
            make_media_response("NEW_FILE_ID")
        ]
    )

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        notifier
    )

    first = telegram_notifier.send_telegram_animation(
        "Old animation",
        animation_path
    )

    animation_path.write_bytes(
        b"GIF89a-updated"
    )

    second = telegram_notifier.send_telegram_animation(
        "Updated animation",
        animation_path
    )

    assert first == (
        telegram_notifier.AnimationDelivery.SENT
    )

    assert second == (
        telegram_notifier.AnimationDelivery.SENT
    )

    assert notifier.call_count == 2

    for call in notifier.call_args_list:

        assert "files" in call.kwargs


def test_different_bot_requires_upload(
    monkeypatch,
    animation_path
):

    notifier = Mock(
        side_effect=[
            make_media_response("BOT_A_FILE_ID"),
            make_media_response("BOT_B_FILE_ID")
        ]
    )

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        notifier
    )

    first = telegram_notifier.send_telegram_animation(
        "First bot",
        animation_path
    )

    monkeypatch.setenv(
        "TELEGRAM_BOT_TOKEN",
        "654321:SECOND_TOKEN"
    )

    second = telegram_notifier.send_telegram_animation(
        "Second bot",
        animation_path
    )

    assert first == (
        telegram_notifier.AnimationDelivery.SENT
    )

    assert second == (
        telegram_notifier.AnimationDelivery.SENT
    )

    assert notifier.call_count == 2

    for call in notifier.call_args_list:

        assert "files" in call.kwargs


def test_invalid_cached_file_id_is_refreshed(
    monkeypatch,
    animation_path
):

    notifier = Mock(
        side_effect=[
            make_media_response("OLD_FILE_ID"),

            make_media_response(
                status_code=400,
                description=(
                    "Bad Request: wrong file identifier"
                )
            ),

            make_media_response("NEW_FILE_ID"),

            make_media_response("NEW_FILE_ID")
        ]
    )

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        notifier
    )

    first = telegram_notifier.send_telegram_animation(
        "First signal",
        animation_path
    )

    refreshed = (
        telegram_notifier.send_telegram_animation(
            "Refresh signal",
            animation_path
        )
    )

    third = telegram_notifier.send_telegram_animation(
        "Third signal",
        animation_path
    )

    assert first == (
        telegram_notifier.AnimationDelivery.SENT
    )

    assert refreshed == (
        telegram_notifier.AnimationDelivery.SENT
    )

    assert third == (
        telegram_notifier.AnimationDelivery.SENT
    )

    assert notifier.call_count == 4

    calls = notifier.call_args_list

    assert "files" in calls[0].kwargs

    assert calls[1].kwargs["json"]["animation"] == (
        "OLD_FILE_ID"
    )

    assert "files" in calls[2].kwargs

    assert calls[3].kwargs["json"]["animation"] == (
        "NEW_FILE_ID"
    )


@pytest.mark.parametrize(
    "failure",
    [
        "timeout",
        "connection",
        "chat_not_found",
        "server_error"
    ]
)
def test_cached_delivery_failure_does_not_reupload(
    monkeypatch,
    animation_path,
    failure
):

    if failure == "timeout":

        failure_result = requests.Timeout()

    elif failure == "connection":

        failure_result = requests.ConnectionError()

    elif failure == "chat_not_found":

        failure_result = make_media_response(
            status_code=400,
            description="Bad Request: chat not found"
        )

    else:

        failure_result = make_media_response(
            status_code=500,
            description="Internal Server Error"
        )

    notifier = Mock(
        side_effect=[
            make_media_response("FILE_ID"),
            failure_result
        ]
    )

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        notifier
    )

    first = telegram_notifier.send_telegram_animation(
        "First signal",
        animation_path
    )

    second = telegram_notifier.send_telegram_animation(
        "Second signal",
        animation_path
    )

    assert first == (
        telegram_notifier.AnimationDelivery.SENT
    )

    assert second == (
        telegram_notifier.AnimationDelivery.FAILED
    )

    assert notifier.call_count == 2

    assert "json" in (
        notifier.call_args_list[1].kwargs
    )

    assert "files" not in (
        notifier.call_args_list[1].kwargs
    )


def test_cache_read_failure_allows_upload(
    monkeypatch,
    animation_path
):

    def broken_cache(*args, **kwargs):

        raise sqlite3.OperationalError(
            "Cache database unavailable"
        )

    monkeypatch.setattr(
        telegram_notifier.MediaCache,
        "get",
        broken_cache
    )

    notifier = Mock(
        return_value=make_media_response(
            "FILE_ID"
        )
    )

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        notifier
    )

    result = telegram_notifier.send_telegram_animation(
        "Test",
        animation_path
    )

    assert result == (
        telegram_notifier.AnimationDelivery.SENT
    )

    notifier.assert_called_once()

    assert "files" in notifier.call_args.kwargs


def test_cache_write_failure_does_not_fail_delivery(
    monkeypatch,
    animation_path
):

    def broken_cache(*args, **kwargs):

        raise sqlite3.OperationalError(
            "Cache write failed"
        )

    monkeypatch.setattr(
        telegram_notifier.MediaCache,
        "save",
        broken_cache
    )

    notifier = Mock(
        return_value=make_media_response(
            "FILE_ID"
        )
    )

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        notifier
    )

    result = telegram_notifier.send_telegram_animation(
        "Test",
        animation_path
    )

    assert result == (
        telegram_notifier.AnimationDelivery.SENT
    )

    notifier.assert_called_once()


def test_success_without_file_id_is_not_cached(
    monkeypatch,
    animation_path
):

    notifier = Mock(
        return_value=make_media_response()
    )

    monkeypatch.setattr(
        telegram_notifier.requests,
        "post",
        notifier
    )

    first = telegram_notifier.send_telegram_animation(
        "First",
        animation_path
    )

    second = telegram_notifier.send_telegram_animation(
        "Second",
        animation_path
    )

    assert first == (
        telegram_notifier.AnimationDelivery.SENT
    )

    assert second == (
        telegram_notifier.AnimationDelivery.SENT
    )

    assert notifier.call_count == 2

    for call in notifier.call_args_list:

        assert "files" in call.kwargs