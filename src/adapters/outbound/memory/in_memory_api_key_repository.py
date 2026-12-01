from dataclasses import replace
from threading import Lock

from domain.api_key import ApiKey


class InMemoryApiKeyRepository:
    def __init__(self) -> None:
        self._keys: dict[str, ApiKey] = {}
        self._ids_by_digest: dict[str, str] = {}
        self._lock = Lock()

    def add(self, key: ApiKey) -> None:
        with self._lock:
            if key.key_id in self._keys or key.digest in self._ids_by_digest:
                raise ValueError("API key already exists")
            self._keys[key.key_id] = key
            self._ids_by_digest[key.digest] = key.key_id

    def find_by_digest(self, digest: str) -> ApiKey | None:
        with self._lock:
            key_id = self._ids_by_digest.get(digest)
            return self._keys.get(key_id) if key_id is not None else None

    def rotate(self, key_id: str, digest: str) -> bool:
        with self._lock:
            key = self._keys.get(key_id)
            if key is None:
                return False
            if digest in self._ids_by_digest:
                raise ValueError("API key already exists")
            del self._ids_by_digest[key.digest]
            self._keys[key_id] = replace(key, digest=digest)
            self._ids_by_digest[digest] = key_id
            return True

    def revoke(self, key_id: str) -> bool:
        with self._lock:
            key = self._keys.pop(key_id, None)
            if key is None:
                return False
            del self._ids_by_digest[key.digest]
            return True
