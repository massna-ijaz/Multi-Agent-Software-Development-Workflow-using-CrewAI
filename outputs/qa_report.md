## 📋 QUICK OVERVIEW  

Below is a **complete QA package** you can drop into the repository (or a sibling `tests/` folder).  

* **Unit‑test suite** – isolated tests for pure‑Python pieces (settings validation, JWT helpers, dependency factories, Pydantic models, Celery task signatures, etc.).  
* **Integration‑test suite** – spin‑up the FastAPI app with an **in‑memory SQLite DB** and a **fakeredis** server, hit the real HTTP endpoints with `httpx.AsyncClient`.  
* **Edge‑case matrix** – a checklist of “what could go wrong” that you can turn into additional parametrised tests.  
* **Ranked bug report** – the most likely defects that a quick static‑analysis of the starter‑kit reveals, ordered by severity and with reproducible steps and suggested fixes.

All tests are written for **Python 3.11**, **pytest‑asyncio**, **httpx**, **fakeredis**, **SQLAlchemy 2.x (async)** and **FastAPI 0.110** – the exact versions used in the starter‑kit.  
You only need to add the following dev‑dependencies to `pyproject.toml` (or `requirements-dev.txt`):

```toml
[tool.poetry.dev-dependencies]
pytest = "^8.2"
pytest-asyncio = "^0.23"
httpx = "^0.27"
fakeredis = "^2.20"
pytest-cov = "^5.0"
alembic = "^1.13"
factory-boy = "^3.3"
pydantic = {extras = ["email"], version = "^2.7"}
python-jose = "^3.3"
```

---

## 1️⃣ UNIT TESTS  

Create a file **`tests/unit/test_settings.py`** (and similar files for the other modules).  
All unit tests are **synchronous** – they never touch the DB or Redis.

```python
# tests/unit/test_settings.py
import os
import pytest
from pydantic import ValidationError

from app.config.settings import Settings, PostgresDsn, RedisDsn


def test_settings_loads_from_env(monkeypatch):
    """All required env vars are read and defaults are applied."""
    monkeypatch.setenv("POSTGRES_DSN", "postgresql+asyncpg://user:pwd@localhost/db")
    monkeypatch.setenv("REDIS_DSN", "redis://localhost:6379/0")
    monkeypatch.setenv("APP_ENV", "staging")
    monkeypatch.setenv("APP_DEBUG", "true")

    s = Settings()

    assert s.POSTGRES_DSN == PostgresDsn("postgresql+asyncpg://user:pwd@localhost/db")
    assert s.ENVIRONMENT == "staging"
    assert s.DEBUG is True
    assert s.HOST == "0.0.0.0"
    assert s.PORT == 8000


def test_missing_required_env(monkeypatch):
    """POSTGRES_DSN is mandatory – a ValidationError must be raised."""
    monkeypatch.delenv("POSTGRES_DSN", raising=False)
    with pytest.raises(ValidationError) as exc:
        Settings()
    assert "field required" in str(exc.value)


def test_invalid_postgres_dsn(monkeypatch):
    """A malformed DSN should raise a ValidationError."""
    monkeypatch.setenv("POSTGRES_DSN", "not-a-dsn")
    with pytest.raises(ValidationError):
        Settings()


def test_environment_enum(monkeypatch):
    """Only the three allowed literals are accepted."""
    monkeypatch.setenv("POSTGRES_DSN", "postgresql+asyncpg://u:p@h/d")
    monkeypatch.setenv("APP_ENV", "production")
    s = Settings()
    assert s.ENVIRONMENT == "production"

    monkeypatch.setenv("APP_ENV", "invalid_env")
    with pytest.raises(ValidationError):
        Settings()
```

### 1.2 JWT / Auth helpers (`app/api/auth.py`)

```python
# tests/unit/test_auth_helpers.py
import time
import pytest
from datetime import datetime, timedelta, timezone

from app.api import auth
from app.config.settings import Settings
from jose import jwt, JWTError

# Use a deterministic secret for reproducibility
@pytest.fixture
def settings(monkeypatch):
    monkeypatch.setenv("POSTGRES_DSN", "postgresql+asyncpg://u:p@h/d")
    monkeypatch.setenv("APP_SECRET_KEY", "super-secret-test-key")
    monkeypatch.setenv("APP_ACCESS_TOKEN_EXPIRE_MINUTES", "5")
    monkeypatch.setenv("APP_REFRESH_TOKEN_EXPIRE_DAYS", "30")
    return Settings()


def test_create_access_token(settings):
    data = {"sub": "user123"}
    token = auth.create_access_token(data, settings=settings)
    payload = jwt.decode(token, settings.APP_SECRET_KEY, algorithms=[auth.ALGORITHM])
    assert payload["sub"] == "user123"
    # expires in ~5 minutes
    exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
    assert exp - datetime.now(tz=timezone.utc) < timedelta(minutes=5, seconds=5)


def test_create_refresh_token_rotates(settings):
    data = {"sub": "user123"}
    token1 = auth.create_refresh_token(data, settings=settings)
    token2 = auth.create_refresh_token(data, settings=settings)
    assert token1 != token2  # rotating token


def test_decode_invalid_token(settings):
    bad_token = "this.is.not.jwt"
    with pytest.raises(JWTError):
        auth.decode_token(bad_token, settings=settings)


def test_token_expiration(settings):
    # create a token that expires *now*
    token = auth.create_access_token(
        {"sub": "user123"},
        expires_delta=timedelta(seconds=-1),
        settings=settings,
    )
    with pytest.raises(auth.TokenExpiredError):
        auth.decode_token(token, settings=settings)
```

### 1.3 Pydantic model validation (`app/schemas/pydantic_models.py`)

```python
# tests/unit/test_pydantic_models.py
import pytest
from app.schemas.pydantic_models import UserCreate, TrackCreate, PlaylistCreate


def test_user_create_valid():
    user = UserCreate(username="alice", email="alice@example.com", password="StrongP@ssw0rd")
    assert user.username == "alice"
    assert user.email == "alice@example.com"


def test_user_create_invalid_email():
    with pytest.raises(ValueError):
        UserCreate(username="bob", email="not-an-email", password="pwd12345")


def test_track_create_missing_fields():
    with pytest.raises(ValueError):
        TrackCreate(title="", artist_id=1)  # title cannot be empty


def test_playlist_create_limits():
    # name length limit is 100 chars (example)
    long_name = "x" * 101
    with pytest.raises(ValueError):
        PlaylistCreate(name=long_name, user_id=1)
```

### 1.4 Celery task signature sanity (`app/workers/celery_app.py`)

```python
# tests/unit/test_celery_tasks.py
import pytest
from app.workers.celery_app import celery_app, tasks


def test_celery_app_is_configured():
    assert celery_app.conf.broker_url.startswith("redis://")
    assert celery_app.conf.result_backend.startswith("redis://")


def test_dummy_task_signature():
    # The starter‑kit ships a stub task `process_new_track`
    sig = tasks.process_new_track.s(track_id=42)
    assert sig.kwargs["track_id"] == 42
    # No exception when we call .apply_async (it will be a no‑op in test env)
    result = sig.apply_async()
    assert result.id is not None
```

---

## 2️⃣ INTEGRATION TESTS  

These tests spin up the **real FastAPI app** (via `app.main:create_app`) but replace external services with **lightweight in‑memory fakes**.

### 2.1 Test infrastructure (`tests/conftest.py`)

```python
# tests/conftest.py
import asyncio
import os
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from app.main import create_app
from app.db import database
from app.config.settings import Settings

# ----------------------------------------------------------------------
# 1️⃣ Override settings for the test run
# ----------------------------------------------------------------------
@pytest.fixture(scope="session")
def test_settings(monkeypatch):
    """Inject a test‑only Settings object."""
    monkeypatch.setenv("POSTGRES_DSN", "sqlite+aiosqlite:///:memory:")
    monkeypatch.setenv("REDIS_DSN", "redis://localhost:6379/1")  # use DB 1 for isolation
    monkeypatch.setenv("APP_SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("APP_ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    monkeypatch.setenv("APP_REFRESH_TOKEN_EXPIRE_DAYS", "7")
    return Settings()


# ----------------------------------------------------------------------
# 2️⃣ Create an async SQLite engine +