import json

from adapters.outbound.sqlite.database import Database
from domain.api_key import ApiKey, Principal, Role


class SqliteApiKeyRepository:
    def __init__(self, database: Database) -> None:
        self.database = database

    def add(self, key: ApiKey) -> None:
        self._insert(key, if_absent=False)

    def seed_bootstrap(self, key: ApiKey) -> None:
        self._insert(key, if_absent=True)

    def _insert(self, key: ApiKey, *, if_absent: bool) -> None:
        statement = """
            INSERT INTO api_keys (key_id, digest, user_id, role, namespaces)
            VALUES (?, ?, ?, ?, ?)
        """
        if if_absent:
            statement += " ON CONFLICT (key_id) DO NOTHING"

        principal = key.principal
        with self.database.connect() as connection:
            connection.execute(
                statement,
                (key.key_id, key.digest, principal.user_id, principal.role.value, json.dumps(sorted(principal.namespaces))),
            )

    def find_by_digest(self, digest: str) -> ApiKey | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT key_id, user_id, role, namespaces FROM api_keys WHERE digest = ?", (digest,)
            ).fetchone()
        if row is None:
            return None
        principal = Principal(row["user_id"], Role(row["role"]), frozenset(json.loads(row["namespaces"])))
        return ApiKey(row["key_id"], digest, principal)

    def rotate(self, key_id: str, digest: str) -> bool:
        with self.database.connect() as connection:
            return connection.execute(
                "UPDATE api_keys SET digest = ? WHERE key_id = ? AND digest IS NOT NULL", (digest, key_id)
            ).rowcount == 1

    def revoke(self, key_id: str) -> bool:
        with self.database.connect() as connection:
            return connection.execute(
                "UPDATE api_keys SET digest = NULL WHERE key_id = ? AND digest IS NOT NULL", (key_id,)
            ).rowcount == 1

    def has_active_admin(self) -> bool:
        with self.database.connect() as connection:
            return connection.execute(
                "SELECT 1 FROM api_keys WHERE role = ? AND digest IS NOT NULL LIMIT 1", (Role.ADMIN.value,)
            ).fetchone() is not None
