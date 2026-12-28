import hashlib

import pytest

from app.media_cache import (
    MediaCache,
    calculate_file_hash,
    get_bot_id
)


@pytest.fixture
def cache(tmp_path):

    return MediaCache(
        tmp_path / "telegram_media_cache.db"
    )


@pytest.fixture
def file_hash():

    return calculate_file_hash(
        b"GIF89a-test-animation"
    )


def test_calculate_file_hash():

    content = b"GIF89a-test-animation"

    expected = hashlib.sha256(
        content
    ).hexdigest()

    assert calculate_file_hash(
        content
    ) == expected

    assert calculate_file_hash(
        b"different-animation"
    ) != expected


@pytest.mark.parametrize(
    "token, expected",
    [
        ("123456:SECRET_TOKEN", "123456"),
        ("123456:ROTATED_TOKEN", "123456"),
        ("123456", None),
        ("INVALID:SECRET", None),
        ("123456:", None)
    ]
)
def test_get_bot_id(token, expected):

    assert get_bot_id(token) == expected


def test_cache_miss(cache, file_hash):

    assert cache.get(
        bot_id="123456",
        file_hash=file_hash
    ) is None


def test_cache_persistence(
    tmp_path,
    file_hash
):

    db_path = (
        tmp_path / "telegram_media_cache.db"
    )

    first_cache = MediaCache(db_path)

    first_cache.save(
        bot_id="123456",
        file_hash=file_hash,
        file_name="test.gif",
        file_id="TEST_FILE_ID"
    )

    second_cache = MediaCache(db_path)

    assert second_cache.get(
        bot_id="123456",
        file_hash=file_hash
    ) == "TEST_FILE_ID"


def test_cache_isolated_by_bot(
    cache,
    file_hash
):

    cache.save(
        bot_id="123456",
        file_hash=file_hash,
        file_name="test.gif",
        file_id="FIRST_BOT_FILE_ID"
    )

    cache.save(
        bot_id="654321",
        file_hash=file_hash,
        file_name="test.gif",
        file_id="SECOND_BOT_FILE_ID"
    )

    assert cache.get(
        bot_id="123456",
        file_hash=file_hash
    ) == "FIRST_BOT_FILE_ID"

    assert cache.get(
        bot_id="654321",
        file_hash=file_hash
    ) == "SECOND_BOT_FILE_ID"


def test_changed_content_causes_cache_miss(
    cache,
    file_hash
):

    cache.save(
        bot_id="123456",
        file_hash=file_hash,
        file_name="test.gif",
        file_id="OLD_FILE_ID"
    )

    new_hash = calculate_file_hash(
        b"updated-animation"
    )

    assert cache.get(
        bot_id="123456",
        file_hash=new_hash
    ) is None


def test_cache_updates_existing_file_id(
    cache,
    file_hash
):

    cache.save(
        bot_id="123456",
        file_hash=file_hash,
        file_name="test.gif",
        file_id="OLD_FILE_ID"
    )

    cache.save(
        bot_id="123456",
        file_hash=file_hash,
        file_name="test.gif",
        file_id="NEW_FILE_ID"
    )

    assert cache.get(
        bot_id="123456",
        file_hash=file_hash
    ) == "NEW_FILE_ID"


def test_invalidate_file_id(
    cache,
    file_hash
):

    cache.save(
        bot_id="123456",
        file_hash=file_hash,
        file_name="test.gif",
        file_id="INVALID_FILE_ID"
    )

    assert cache.invalidate(
        bot_id="123456",
        file_hash=file_hash,
        expected_file_id="INVALID_FILE_ID"
    ) is True

    assert cache.get(
        bot_id="123456",
        file_hash=file_hash
    ) is None


def test_stale_invalidation_preserves_new_file_id(
    cache,
    file_hash
):

    cache.save(
        bot_id="123456",
        file_hash=file_hash,
        file_name="test.gif",
        file_id="NEW_FILE_ID"
    )

    assert cache.invalidate(
        bot_id="123456",
        file_hash=file_hash,
        expected_file_id="OLD_FILE_ID"
    ) is False

    assert cache.get(
        bot_id="123456",
        file_hash=file_hash
    ) == "NEW_FILE_ID"


@pytest.mark.parametrize(
    "invalid_field, invalid_value",
    [
        ("bot_id", ""),
        ("file_hash", "invalid-hash"),
        ("file_id", "")
    ]
)
def test_invalid_cache_values(
    cache,
    file_hash,
    invalid_field,
    invalid_value
):

    values = {
        "bot_id": "123456",
        "file_hash": file_hash,
        "file_name": "test.gif",
        "file_id": "TEST_FILE_ID"
    }

    values[invalid_field] = invalid_value

    with pytest.raises(ValueError):

        cache.save(**values)