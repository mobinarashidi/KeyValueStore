from datetime import datetime, timezone
import json

from adapters.outbound.sqlite.database import Database
from domain.record import Record


class SqliteRecordRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def put(self, record: Record) -> None:
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO records (namespace, key, value, metadata, expires_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (namespace, key) DO UPDATE SET
                    value = excluded.value,
                    metadata = excluded.metadata,
                    expires_at = excluded.expires_at
                """,
                (
                    record.namespace,
                    record.key,
                    json.dumps(record.value),
                    json.dumps(record.metadata),
                    record.expires_at.astimezone(timezone.utc).isoformat() if record.expires_at is not None else None,
                ),
            )

    def get(self, namespace: str, key: str) -> Record | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT value, metadata, expires_at FROM records WHERE namespace = ? AND key = ?",
                (namespace, key),
            ).fetchone()
        if row is None:
            return None

        return Record(
            namespace=namespace,
            key=key,
            value=json.loads(row["value"]),
            metadata=json.loads(row["metadata"]),
            expires_at=datetime.fromisoformat(row["expires_at"]) if row["expires_at"] is not None else None,
        )

    def delete(self, namespace: str, key: str) -> bool:
        with self.database.connect() as connection:
            return connection.execute(
                "DELETE FROM records WHERE namespace = ? AND key = ?", (namespace, key)
            ).rowcount == 1

    def purge_expired(self, now: datetime) -> int:
        with self.database.connect() as connection:
            return connection.execute(
                "DELETE FROM records WHERE expires_at <= ?", (now.astimezone(timezone.utc).isoformat(),)
            ).rowcount

    def list_keys(self, namespace: str, prefix: str, limit: int, now: datetime) -> list[str]:
        if limit <= 0:
            return []
        keys = []
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT key FROM records
                WHERE namespace = ? AND key >= ?
                    AND (expires_at IS NULL OR expires_at > ?)
                ORDER BY key
                LIMIT ?
                """,
                (namespace, prefix, now.astimezone(timezone.utc).isoformat(), limit),
            )
            for row in rows:
                key = row["key"]
                if not key.startswith(prefix):
                    break
                keys.append(key)
        return keys
