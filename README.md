# KeyValueStore

## Run locally

Requires Python 3.10 or later. From the project directory:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export BOOTSTRAP_API_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
python -m uvicorn --app-dir src main:app
```

Open <http://127.0.0.1:8000/docs> and use the bootstrap key as `X-API-Key`.
Run the tests with `PYTHONPATH=src python -m unittest discover -s tests`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `STORE_BACKEND` | `memory` | Choose `memory` or `sqlite` at startup. |
| `SQLITE_PATH` | `key-value-store.sqlite3` | Persistent database file when SQLite is selected. |
| `CACHE_CAPACITY` | `128` | SQLite record cache size. Set to `0` to disable it. |
| `BOOTSTRAP_API_KEY` | Unset | Initial administrator key. SQLite seeds it only once per database. |

## API

| Method | Path | Purpose |
| --- | --- | --- |
| PUT, GET, DELETE | `/namespaces/{namespace}/records/{key}` | Write, read, or delete a record. PUT accepts `value`, optional `metadata`, and optional `ttl_seconds`. |
| GET | `/namespaces/{namespace}/keys?prefix=&limit=100` | List live keys in sorted order. The limit accepts 1 through 1000. |
| POST | `/api-keys` | Issue an API key. |
| POST | `/api-keys/{key_id}/rotate` | Rotate an API key. |
| DELETE | `/api-keys/{key_id}` | Revoke an API key. |

The administrator manages keys. Readers can read records and list keys in
assigned namespaces. Writers can also write and delete there. Keys are stored
as digests, and the secret is shown only when issued or rotated.

## Architecture and design

- `src/domain/` defines models and business rules.
- `src/application/` contains the use cases, ports, and shared errors.
- `src/adapters/inbound/http/` maps FastAPI requests to use cases.
- `src/adapters/outbound/` implements memory, SQLite, and caching.
- `src/main.py` wires the components and starts TTL cleanup.

The in-memory repository indexes `(namespace, key)` with a B+ tree. Linked
leaves support ordered prefix scans. Lazy deletion releases values while
retaining key slots and tree nodes, so frequent insert/delete workloads can
grow the index. SQLite uses its composite primary-key B-tree for lookups and
ordered scans, and a partial index on `expires_at` for expiration cleanup.
Reads and key listings exclude expired records. A background task physically
purges expired records at startup and every minute.

The SQLite LRU caches records and forwards listings to SQLite. Eviction
does not delete persisted records. Its lock serializes cached record reads
and writes, including storage I/O. Run one worker with caching enabled or
disable caching when multiple processes share the database. Memory mode is
process-local and loses data on restart.

FastAPI defines routes, Pydantic validates HTTP data, Uvicorn serves the ASGI
application, and Python's built-in `sqlite3` provides persistent storage.
