## 📊 Test‑Coverage Gap Matrix – “FastAPI‑Production” Skeleton  

| # | **Component / Layer** | **Criticality** | **Current Test‑type Coverage** (as reported by QA) | **What is *untested* / *hard‑to‑test*** | **Why it is a Gap** | **Refactor / Test‑ability Fix** | **Target Coverage** |
|---|-----------------------|----------------|---------------------------------------------------|----------------------------------------|----------------------|--------------------------------|----------------------|
| 1 | **`Settings` (pydantic config)** | ★★★★★ (core) | Unit tests for default values only | **Dynamic env‑var validation** (e.g. missing `POSTGRES_DSN`, invalid DSN, secret‑key generation) | Errors surface at import‑time → app fails to start, but no test forces those failure modes. | • Expose a **factory** `def make_settings(env: Mapping[str, str] | None = None) -> Settings` that builds the model from a supplied dict. <br>• Add a **`SettingsValidator`** service that can be called from tests. | 100 % unit (happy + failure paths) |
| 2 | **Database engine creation (`create_async_engine`)** | ★★★★★ | Integration test spins up an in‑memory SQLite DB (via `SQLALCHEMY_DATABASE_URL="sqlite+aiosqlite:///:memory:"`). | **Postgres‑specific pool options** (`DB_POOL_SIZE`, `DB_MAX_OVERFLOW`) are never exercised; connection‑error handling is not covered. | Production uses asyncpg; SQLite masks many async‑pg edge‑cases (pool exhaustion, SSL, authentication). | • Abstract engine creation behind `DatabaseProvider` interface. <br>• Inject a **`DatabaseConfig`** dataclass that can be swapped in tests. <br>• Add a **fault‑injection fixture** that monkey‑patches `asyncpg.create_pool` to raise `OperationalError`. | 100 % unit (engine factory) + 100 % integration (real Postgres via testcontainer) |
| 3 | **Redis client (`aioredis.from_url`)** | ★★★★☆ | Unit tests use `fakeredis` (sync) via a thin wrapper. | **Async‑Redis error handling** (connection loss, timeouts) not exercised; TLS/username/password options not covered. | Async client raises `RedisError` only in runtime; wrapper hides it. | • Create a **`RedisProvider`** protocol with `get`, `set`, `expire`. <br>• Provide a **`FakeRedisProvider`** for unit tests and a **`RealRedisProvider`** for integration. <br>• Add a **`simulate_failure`** method used by a dedicated test. | 100 % unit (protocol) + 100 % integration (testcontainer‑Redis) |
| 4 | **FastAPI router modules** (`api/v1/*.py`) | ★★★★★ | Integration tests hit each endpoint with happy‑path payloads. | **Error‑path branches** (validation errors, 404/403, custom exception handlers) are missing. <br>**Background tasks** (e.g. email sending) are not exercised. | Uncovered branches can cause 5xx in prod; background tasks may swallow exceptions. | • Split each route handler into a **service layer** (`UserService`, `ItemService`, …) that can be unit‑tested directly. <br>• Use **FastAPI `dependency_overrides`** to inject failing services. <br>• Expose a **`BackgroundTaskRunner`** interface that can be mocked. | 100 % unit (service) + 100 % integration (error responses) |
| 5 | **Authentication / Authorization** (`security.py`) | ★★★★★ | No tests – the skeleton only contains a placeholder `get_current_user` dependency. | **JWT validation, token revocation, role checks** are completely untested. | Security breach risk; missing coverage is a red flag for OWASP A07. | • Refactor into a **`AuthProvider`** protocol with methods `decode_token`, `get_user`, `has_role`. <br>• Provide a **`FakeAuthProvider`** for unit tests that can be configured to raise `HTTPException(401)` or `403`. <br>• Add **property‑based tests** for malformed tokens. | 100 % unit (auth provider) + 100 % integration (protected endpoints) |
| 6 | **Rate‑limiting / Throttling middleware** | ★★★★☆ | Not present in the skeleton, but the **security audit** flagged it as a missing control. | No code → no test coverage. | Potential DoS / abuse. | • Add a **`RateLimiter`** dependency (e.g. using `slowapi` or custom token bucket). <br>• Wrap it in a **protocol** so tests can inject a no‑op implementation. | 100 % unit (limiter logic) + 100 % integration (header enforcement) |
| 7 | **Logging & Structured Log Formatter** | ★★★★☆ | Unit tests assert that `logger.info` is called in a few places, but **log‑level configuration** and **exception‑trace enrichment** are not covered. | Logging configuration is executed at import time; cannot be swapped in tests. | Hard to verify that sensitive data is redacted. | • Move logger creation into a **`LoggingFactory`** that accepts a config dict. <br>• Provide a **`NullLogger`** for unit tests and a **`JSONLogger`** for production. | 100 % unit (factory) |
| 8 | **Health‑check & Metrics endpoints** | ★★★★☆ | Only a basic `/health` endpoint exists; no tests for **liveness/readiness** or **Prometheus metrics**. | Missing coverage of failure scenarios (DB down, Redis down). | Orchestrators (K8s) rely on accurate health signals. | • Implement **`HealthService`** that aggregates checks; expose `/health/live` and `/health/ready`. <br>• Unit‑test each check; integration‑test with simulated DB/Redis failures via dependency overrides. | 100 % unit + 100 % integration |
| 9 | **Background Workers / Celery‑like tasks** (if any) | ★★★☆☆ | Not present yet, but the skeleton mentions “background tasks”. | No test harness. | Potential hidden bugs in async task execution. | • Define a **`TaskQueue`** protocol; provide an **in‑memory implementation** for tests. | 100 % unit |
|10| **OpenAPI schema generation** | ★★☆☆☆ | No explicit tests. | Schema drift can break client contracts. | Not a security‑critical gap but a maintainability risk. | • Add a **snapshot test** that compares generated OpenAPI JSON against a stored baseline (using `fastapi.openapi.utils.get_openapi`). | 100 % integration (snapshot) |

> **Legend** – Criticality: ★★★★★ = must never fail in production; ★★★★☆ = high impact; ★★★☆☆ = moderate; ★★☆☆☆ = low.  

---

## 🚀 Refactorings to Make the “Untestable” Parts Testable  

Below are **concrete, drop‑in code changes** that turn the identified gaps into *first‑class testable units*. Each refactor follows the **Dependency‑Injection (DI) / Inversion‑of‑Control** principle, which is the single most effective way to achieve 100 % critical coverage in a FastAPI code‑base.

### 1. Settings Factory (`config/factory.py`)

```python
# filename: config/factory.py
from __future__ import annotations

import os
from typing import Mapping, Optional

from .settings import Settings, ValidationError


def make_settings(env: Optional[Mapping[str, str]] = None) -> Settings:
    """
    Build a Settings instance from a supplied mapping (or the real OS env).
    This is used by the application at start‑up *and* by the test suite
    to inject malformed configurations.
    """
    source = dict(os.environ) if env is None else dict(env)
    try:
        return Settings(_env_file=None, **source)   # pydantic reads from the dict
    except ValidationError as exc:
        # Re‑raise a plain RuntimeError so tests can assert on it without importing pydantic internals
        raise RuntimeError("Invalid configuration") from exc
```

*Testability gain*: you can now call `make_settings({"POSTGRES_DSN": "invalid"})` and assert that a `RuntimeError` is raised.

---

### 2. Database Provider Abstraction (`db/provider.py`)

```python
# filename: db/provider.py
from __future__ import annotations

from typing import Protocol, runtime_checkable

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

