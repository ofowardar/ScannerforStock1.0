import hashlib
import sqlite3

from pathlib import Path
from contextlib import contextmanager, closing
from typing import Iterator


BASE_DIR = Path(__file__).resolve().parent.parent

MEDIA_CACHE_PATH = (
    BASE_DIR
    / "data"
    / "telegram_media_cache.db"
)


def calculate_file_hash(
    content: bytes
) -> str:
    """Calculate the SHA-256 hash of file contents."""

    return hashlib.sha256(
        content
    ).hexdigest()


def get_bot_id(
    token: str
) -> str | None:
    """Extract the bot ID without storing its secret token."""

    bot_id, separator, secret = (
        token.partition(":")
    )

    if not separator:

        return None

    if not secret:

        return None

    if (
        not bot_id.isascii()
        or not bot_id.isdigit()
    ):

        return None

    return bot_id


class MediaCache:
    """Persistent Telegram animation cache."""

    def __init__(
        self,
        db_path: Path = MEDIA_CACHE_PATH
    ) -> None:

        self.db_path = Path(db_path)

    @contextmanager
    def _connection(
        self
    ) -> Iterator[sqlite3.Connection]:
        """Open and initialize the cache database."""

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with closing(
            sqlite3.connect(
                self.db_path,
                timeout=5
            )
        ) as connection:

            with connection:

                connection.execute("""
                    CREATE TABLE IF NOT EXISTS media_cache (

                        bot_id TEXT NOT NULL,

                        file_hash TEXT NOT NULL,

                        file_name TEXT NOT NULL,

                        file_id TEXT NOT NULL,

                        created_at TEXT NOT NULL
                            DEFAULT CURRENT_TIMESTAMP,

                        PRIMARY KEY (
                            bot_id,
                            file_hash
                        )
                    )
                """)

                yield connection

    @staticmethod
    def _validate_key(
        bot_id: str,
        file_hash: str
    ) -> None:
        """Validate cache identity."""

        if (
            not isinstance(bot_id, str)
            or not bot_id.isascii()
            or not bot_id.isdigit()
        ):

            raise ValueError(
                "Invalid bot ID."
            )

        if (
            not isinstance(file_hash, str)
            or len(file_hash) != 64
            or any(
                character not in "0123456789abcdef"
                for character in file_hash
            )
        ):

            raise ValueError(
                "Invalid SHA-256 file hash."
            )

    def get(
        self,
        bot_id: str,
        file_hash: str
    ) -> str | None:
        """Retrieve a cached Telegram file ID."""

        self._validate_key(
            bot_id,
            file_hash
        )

        with self._connection() as connection:

            record = connection.execute("""
                SELECT file_id

                FROM media_cache

                WHERE bot_id = ?
                    AND file_hash = ?
            """, (
                bot_id,
                file_hash
            )).fetchone()

        if record is None:

            return None

        return record[0]

    def save(
        self,
        bot_id: str,
        file_hash: str,
        file_name: str,
        file_id: str
    ) -> None:
        """Store or update a Telegram file ID."""

        self._validate_key(
            bot_id,
            file_hash
        )

        if (
            not isinstance(file_name, str)
            or not file_name.strip()
        ):

            raise ValueError(
                "File name cannot be empty."
            )

        if (
            not isinstance(file_id, str)
            or not file_id.strip()
        ):

            raise ValueError(
                "Telegram file ID cannot be empty."
            )

        with self._connection() as connection:

            connection.execute("""
                INSERT INTO media_cache (
                    bot_id,
                    file_hash,
                    file_name,
                    file_id
                )

                VALUES (?, ?, ?, ?)

                ON CONFLICT (
                    bot_id,
                    file_hash
                )

                DO UPDATE SET

                    file_name = excluded.file_name,

                    file_id = excluded.file_id

            """, (
                bot_id,
                file_hash,
                file_name,
                file_id
            ))

    def invalidate(
        self,
        bot_id: str,
        file_hash: str,
        expected_file_id: str
    ) -> bool:
        """Remove a specific rejected cached file ID."""

        self._validate_key(
            bot_id,
            file_hash
        )

        with self._connection() as connection:

            cursor = connection.execute("""
                DELETE FROM media_cache

                WHERE bot_id = ?
                    AND file_hash = ?
                    AND file_id = ?
            """, (
                bot_id,
                file_hash,
                expected_file_id
            ))

            return cursor.rowcount == 1