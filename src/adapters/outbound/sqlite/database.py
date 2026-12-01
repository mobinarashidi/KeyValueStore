from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS records (
                    namespace TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    metadata TEXT NOT NULL,
                    expires_at TEXT,
                    PRIMARY KEY (namespace, key)
                ) WITHOUT ROWID;

                CREATE INDEX IF NOT EXISTS records_expiration_idx
                    ON records (expires_at) WHERE expires_at IS NOT NULL;

                CREATE TABLE IF NOT EXISTS api_keys (
                    key_id TEXT PRIMARY KEY NOT NULL,
                    digest TEXT UNIQUE,
                    user_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    namespaces TEXT NOT NULL
                );
                """
            )

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.path, timeout=5.0)) as connection, connection:
            connection.row_factory = sqlite3.Row
            yield connection
