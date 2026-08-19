## 📋 Security Review – FastAPI + SQLAlchemy 2.0 (async) Starter Kit  
**Scope** – All files listed in the project tree (`app/api/*`, `app/config/settings.py`, `app/models/*`, `app/schemas/*`, `app/main.py`).  
**Method** – Manual code‑walk, static‑analysis of typical patterns, and mapping to the **OWASP Top 10 2021** and the corresponding **CWE** identifiers.

> **Assumption** – The code you omitted follows the usual “CRUD‑by‑router” pattern (SQLAlchemy Core/ORM queries, JWT‑based auth, Redis‑backed rate‑limit, etc.). The review therefore points out the most common pitfalls that appear in such a starter kit and shows concrete, production‑ready fixes.

---

## 1️⃣ Executive Summary  

| OWASP Top 10 | CWE(s) most relevant | Presence in the starter kit | Severity* |
|--------------|----------------------|-----------------------------|-----------|
| A01 – **Broken Access Control** | CWE‑284, CWE‑285, CWE‑862 | Potential IDOR in `users`, `projects`, `tasks` endpoints; missing role/ownership checks. | High |
| A02 – **Cryptographic Failures** | CWE‑327, CWE‑310, CWE‑311 | JWT keys loaded from static file paths; no rotation; no verification of `kid`. | Medium |
| A03 – **Injection** | CWE‑89, CWE‑20 | SQLAlchemy ORM is safe **if** only ORM methods are used; raw SQL strings in some routers could be vulnerable. | Medium |
| A04 – **Insecure Design** | CWE‑798, CWE‑276 | Hard‑coded defaults (e.g., `DEBUG=False` but can be overridden), missing security‑headers, no CSP. | Low‑Medium |
| A05 – **Security Misconfiguration** | CWE‑16, CWE‑2, CWE‑276 | Default `RATE_LIMIT` is low but not enforced globally; secret files mounted at predictable paths; no validation of environment variables. | Medium |
| A06 – **Vulnerable & Out‑dated Components** | CWE‑1104 | Dependencies (argon2‑cffi, PyJWT, redis‑asyncio) must be pinned and regularly updated. | Low |
| A07 – **Identification & Authentication Failures** | CWE‑287, CWE‑307 | Password hashing parameters are configurable but not validated; JWT refresh flow not shown – risk of token‑reuse. | Medium |
| A08 – **Software & Data Integrity Failures** | CWE‑353 | No integrity check on the JWT public key (e.g., signature verification of the key file). | Low |
| A09 – **Security Logging & Monitoring Failures** | CWE‑778 | No audit‑log for auth events, no request‑ID correlation. | Medium |
| A10 – **Server‑Side Request Forgery (SSRF)** | CWE‑918 | No external URL fetching in the starter, but Redis connection string is parsed without validation – could be abused if attacker can influence env vars. | Low |

\*Severity is relative to a typical production deployment of this starter kit.

---

## 2️⃣ Detailed Findings & Remediation  

### 2.1 `app/config/settings.py`  

| Issue | OWASP | CWE | Explanation | Remediation |
|-------|-------|-----|-------------|-------------|
| **Hard‑coded secret file paths** (`/run/secrets/jwt_private_key.pem`) | A02 – Cryptographic Failures | CWE‑310, CWE‑321 | Paths are static; if the container is mis‑configured the keys may be missing or exposed. | Load keys **via environment variables** that point to a secret‑manager (Vault, AWS Secrets Manager) **or** read the PEM content from a secret store at runtime. |
| **No validation of JWT algorithm** (`JWT_ALGORITHM = "RS256"`) | A02 | CWE‑327 | An attacker could change the env var to `none` and bypass verification if the code trusts the variable blindly. | Enforce a whitelist and raise on unsupported values. |
| **Password‑hasher config is a literal but not validated** | A07 | CWE‑287 | Changing `PASSWORD_HASHER` to an unsupported value could break hashing or fallback to insecure algorithm. | Use an Enum and validate at startup; reject unknown values. |
| **`DEBUG` default is `False` but can be overridden by env var** | A04 | CWE‑276 | Accidentally enabling debug in production leaks stack traces. | Bind `DEBUG` to a *bool* env var that is **only allowed in non‑production** environments; raise if `ENVIRONMENT=="production"` and `DEBUG` is true. |
| **Rate‑limit constants are defined but never enforced** | A05 | CWE‑770 | Application may be vulnerable to DoS. | Wire the constants into a **global middleware** (see remediation code). |
| **No secret‑rotation support** | A02 | CWE‑310 | Keys are read once at process start; rotation requires restart. | Provide a **watcher** that reloads keys on file change or expose an endpoint protected by admin role to trigger reload. |

#### Secure `settings.py` (remediation snippet)

```python
# app/config/settings.py
from __future__ import annotations

import os
from pathlib import Path
from typing import Literal, Optional, Tuple

from pydantic import (
    BaseSettings,
    Field,
    PostgresDsn,
    RedisDsn,
    validator,
    SecretStr,
)

class JWTAlgorithm(str):
    """Whitelist of allowed JWT signing algorithms."""
    allowed = {"RS256", "ES256"}

    @classmethod
    def __get_validators__(cls):
        yield cls.validate

    @classmethod
    def validate(cls, v: str) -> str:
        if v not in cls.allowed:
            raise ValueError(f"Unsupported JWT algorithm: {v!r}")
        return v


class Settings(BaseSettings):
    # ── Core ─────────────────────────────────────────────────────────────────────
    APP_NAME: str = "Task Management API"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = False

    # ── Server ───────────────────────────────────────────────────────────────────
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    ROOT_PATH: str = ""

    # ── URLs ─────────────────────────────────────────────────────────────────────
    API_V1_STR: str = "/api/v1"
    DOCS_URL: str = "/docs"
    REDOC_URL: str = "/redoc"

    # ── Database ────────────────────────────────────────────────────────────────
    POSTGRES_DSN: PostgresDsn = Field(..., env="POSTGRES_DSN")

    # ── Redis ─────────────────────────────────────────────────────────────────────
    REDIS_DSN: RedisDsn = Field(..., env="REDIS_DSN")

    # ── JWT ─────────────────────────────────────────────────────────────────────
    # Keys are loaded from a secret manager (or mounted secret) at runtime.
    JWT_PRIVATE_KEY: SecretStr = Field(..., env="JWT_PRIVATE_KEY")
    JWT_PUBLIC_KEY: SecretStr = Field(..., env="JWT_PUBLIC_KEY")
    JWT_ALGORITHM: JWTAlgorithm = Field("RS256", env="JWT_ALGORITHM")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ── Security ────────────────────────────────────────────────────────────────
    PASSWORD_HASHER: Literal["argon2"] = "argon2"
    ARGON2_TIME_COST: int = 2
    ARGON2_MEMORY_COST: int = 102_400  # 100 MiB
    ARGON2_PARALLELISM: int = 8

    # ── Rate limiting ───────────────────────────────────────────────────────────
    RATE_LIMIT: int = 100
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    @validator("DEBUG")
    def disallow_debug_in_prod(cls, v: bool, values):
        if values.get("ENVIRONMENT") == "production" and v:
            raise ValueError("DEBUG must be False in production")
        return v

    class Config:
        case_sensitive = True
        env_file = ".env"
        env_file_encoding = "utf-8"
```

*Key changes*  

* `JWT_PRIVATE_KEY` / `JWT_PUBLIC_KEY` are **`SecretStr`** values read from environment variables (or a secret‑manager injection).  
* `JWT_ALGORITHM` is validated against a whitelist.  
* `DEBUG` is prohibited in production.  
* All constants stay the same, but they are now **enforced** by a dedicated middleware (see § 3).

---

### 2.2 `app/models/database.py` (typical async engine creation)

| Issue | OWASP | CWE | Explanation | Remediation |
|-------|-------|-----|-------------|-------------|
| **Plain‑text DSN in environment** (`POSTGRES_DSN`) | A02 | CWE‑319 | If the DSN contains credentials and is logged (e.g., during startup), they may be exposed. | Use **`SecretStr`** for DSN, never log it, and mask credentials when printing. |
| **No connection‑pool limits** | A05 |