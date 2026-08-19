Below is a **complete QA package** for the starter FastAPI project you posted.  
It contains:

* 📂 **Test‑suite layout** (where each file should live)  
* 🧪 **Unit‑test modules** – isolated, fast, no external services.  
* 🤝 **Integration‑test modules** – spin up the whole app with an in‑memory SQLite DB and a mocked Redis instance.  
* ⚡ **Edge‑case / fuzz scenarios** that you can add to the parametrised tests.  
* 🐞 **Ranked bug‑report** – the most likely defects that can appear in the current codebase, ordered by severity and with suggested fixes.

---

## 1️⃣  Test‑suite directory structure

```
tests/
├── conftest.py                # global fixtures (settings, DB, redis, client)
├── unit/
│   ├── test_settings.py
│   ├── test_security.py
│   ├── test_schemas.py
│   ├── test_models.py
│   └── test_routers/
│       ├── test_auth.py
│       ├── test_users.py
│       ├── test_projects.py
│       └── test_tasks.py
└── integration/
    ├── test_full_flow.py
    └── test_rate_limiting.py
```

All tests are written for **pytest ≥7** and **pytest‑asyncio**.  
The integration suite uses **httpx.AsyncClient** (the async equivalent of FastAPI’s `TestClient`) so the whole stack stays async.

---

## 2️⃣  Global fixtures – `tests/conftest.py`

```python
# tests/conftest.py
import asyncio
import os
import tempfile
from pathlib import Path
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.main import create_app  # <-- you must expose a factory
from app.config.settings import Settings
from app.models.database import Base  # declarative base

# --------------------------------------------------------------------------- #
# 1️⃣  Settings override – use a temporary SQLite DB and an in‑memory Redis   #
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="session")
def test_settings() -> Settings:
    """Create a Settings instance that points to a disposable SQLite DB."""
    # Create a temporary file for SQLite – it will be removed after the session.
    tmp_sqlite = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    sqlite_dsn = f"sqlite+aiosqlite:///{tmp_sqlite.name}"
    # In‑memory Redis (redis‑asyncio can connect to a real redis server; we mock it)
    redis_url = "redis://localhost:6379/0"

    # Patch environment variables just for the duration of the test session
    os.environ["POSTGRES_DSN"] = sqlite_dsn
    os.environ["REDIS_DSN"] = redis_url
    os.environ["JWT_PRIVATE_KEY_PATH"] = str(Path(__file__).parent / "fixtures" / "jwt_private.pem")
    os.environ["JWT_PUBLIC_KEY_PATH"] = str(Path(__file__).parent / "fixtures" / "jwt_public.pem")
    os.environ["DEBUG"] = "True"

    return Settings(_env_file=None)   # force reading from env only


# --------------------------------------------------------------------------- #
# 2️⃣  Async SQLAlchemy engine & session                                        #
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="session")
def async_engine(test_settings: Settings) -> AsyncEngine:
    engine = create_async_engine(
        test_settings.POSTGRES_DSN,
        echo=False,
        future=True,
    )
    return engine


@pytest_asyncio.fixture(scope="function")
async def async_db(async_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """Provide a clean DB session for each test function."""
    async with async_engine.begin() as conn:
        # Drop all tables and recreate – ensures isolation
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async_session_factory = sessionmaker(
        async_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with async_session_factory() as session:
        yield session
    # No explicit close needed – context manager does it


# --------------------------------------------------------------------------- #
# 3️⃣  Mocked Redis client (simple in‑memory dict)                              #
# --------------------------------------------------------------------------- #
class InMemoryRedis(Redis):
    """A tiny in‑memory stand‑in for redis‑asyncio used only for tests."""
    _store: dict

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._store = {}

    async def get(self, key):
        return self._store.get(key)

    async def set(self, key, value, ex=None, nx=False):
        if nx and key in self._store:
            return False
        self._store[key] = value
        return True

    async def incr(self, key):
        self._store[key] = int(self._store.get(key, 0)) + 1
        return self._store[key]

    async def ttl(self, key):
        # Not a real TTL – just return a dummy value
        return 60

    async def delete(self, *keys):
        for k in keys:
            self._store.pop(k, None)

    async def close(self):
        self._store.clear()


@pytest.fixture(scope="function")
def redis_mock() -> InMemoryRedis:
    return InMemoryRedis()


# --------------------------------------------------------------------------- #
# 4️⃣  FastAPI app with overridden dependencies                                 #
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="function")
def app_factory(test_settings: Settings, async_db: AsyncSession, redis_mock: InMemoryRedis):
    """Create a fresh FastAPI app for each test, injecting the test DB & Redis."""
    app = create_app(settings=test_settings)

    # Override the DB dependency used in routers (app/api/deps.py)
    async def get_test_db() -> AsyncGenerator[AsyncSession, None]:
        yield async_db

    # Override the Redis dependency (if you expose one)
    async def get_test_redis() -> Redis:
        return redis_mock

    app.dependency_overrides["app.api.deps.get_db"] = get_test_db
    app.dependency_overrides["app.api.deps.get_redis"] = get_test_redis

    return app


# --------------------------------------------------------------------------- #
# 5️⃣  Async HTTP client (httpx)                                                #
# --------------------------------------------------------------------------- #
@pytest_asyncio.fixture(scope="function")
async def async_client(app_factory: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    async with AsyncClient(app=app_factory, base_url="http://testserver") as client:
        yield client
```

> **Why this layout?**  
> *All unit tests* can import `async_db` or `redis_mock` directly, while *integration tests* use the `async_client` fixture that talks to the whole FastAPI stack.  
> The `create_app` factory must accept a `Settings` instance (or read from env) – if you currently have a module‑level `app = FastAPI()` you can wrap it in a tiny factory without touching production code.

---

## 3️⃣  Unit‑test modules

### 3.1 `tests/unit/test_settings.py`

```python
# tests/unit/test_settings.py
import os
import pathlib

import pytest
from pydantic import ValidationError

from app.config.settings import Settings


def test_settings_loads_successfully(monkeypatch):
    """All required env vars are present → Settings instance is created."""
    monkeypatch.setenv("POSTGRES_DSN", "postgresql+asyncpg://user:pass@localhost/db")
    monkeypatch.setenv("REDIS_DSN", "redis://localhost:6379/0")
    # Provide dummy key files – they do not need to contain a real key for validation
    dummy_key = pathlib.Path(__file__).parent / "fixtures" / "dummy.pem"
    dummy_key.write_text("dummy")
    monkeypatch.setenv("JWT_PRIVATE_KEY_PATH", str(dummy_key))
    monkeypatch.setenv("JWT_PUBLIC_KEY_PATH", str(dummy_key))

    settings = Settings(_env_file=None)   # ignore .env
