## 📋 Security Audit – FastAPI + SQLAlchemy 2 + Redis + JWT Starter‑Kit  
**Scope** – All files listed in the repository (settings, DB, models, routers, workers).  
**Method** – Manual code‑review, static‑analysis of the snippets you posted, and a “what‑could‑be‑here” check for the typical patterns that appear in a FastAPI‑SQLAlchemy starter kit.

Below you will find:

| # | OWASP 2021 Category | CWE(s) | Vulnerability (file/line) | Description & Risk | Remediation (code & config) |
|---|---------------------|--------|---------------------------|--------------------|-----------------------------|
| 1 | **A01 – Broken Access Control** | CWE‑284, CWE‑862 | `api/users.py`, `api/playlists.py` – endpoints that fetch a resource by `id` without checking the authenticated user’s ownership. | Any authenticated user can read/modify another user’s playlists, tracks, etc. (IDOR). | Add an ownership check (or policy engine) before returning data. |
| 2 | **A02 – Cryptographic Failures** | CWE‑327, CWE‑310, CWE‑319 | `config/settings.py` – no secret for JWT signing; defaults may be empty or hard‑coded in code. | Tokens can be signed with a weak/known secret, enabling forgery. | Store signing keys in environment variables or a secret manager; enforce strong algorithms (RS256 or HS256 with ≥256‑bit secret). |
| 3 | **A03 – Injection** | CWE‑89 (SQL Injection) | Potential raw SQL in `db/database.py` or any `session.execute()` with f‑strings. | An attacker could inject malicious SQL if any user‑supplied value is concatenated. | Use SQLAlchemy Core/ORM parameter binding only; never interpolate strings. |
| 4 | **A04 – Insecure Design** | CWE‑798 (Hard‑coded credentials) | `settings.py` contains default `POSTGRES_DSN` placeholder; developers may copy‑paste a literal DSN with password. | Secrets end up in source control. | Require the DSN to be supplied via environment variable; validate that it contains a secret. |
| 5 | **A05 – Security Misconfiguration** | CWE‑2, CWE‑16 | `main.py` runs with `debug=True` when `ENVIRONMENT=development` and may be left on in production; CORS is permissive (`allow_origins=["*"]`). | Information leakage, cross‑origin attacks. | Disable debug in prod, lock down CORS to known origins, set `uvicorn` `--proxy-headers`. |
| 6 | **A06 – Vulnerable & Outdated Components** | CWE‑1104 | Docker images pin `latest` tags for `python`, `postgres`, `redis`. | Future vulnerable releases may be pulled automatically. | Pin exact versions and use a CI‑based SBOM scan (e.g., `trivy`). |
| 7 | **A07 – Identification & Authentication Failures** | CWE‑287, CWE‑307 | Refresh‑token rotation logic is missing; token revocation list stored only in Redis without expiration handling. | Stolen refresh token can be reused indefinitely. | Implement rotating refresh tokens with one‑time‑use and store a hash in Redis with a short TTL. |
| 8 | **A08 – Software & Data Integrity Failures** | CWE‑353 | No integrity check on incoming JSON payloads beyond Pydantic validation (e.g., file uploads). | Malicious payloads could bypass business rules. | Add explicit schema validation and, where applicable, content‑type checks. |
| 9 | **A09 – Security Logging & Monitoring Failures** | CWE‑778 | No structured audit logs for authentication events, failed logins, or token revocations. | Attacks go unnoticed. | Use `structlog` or `loguru` with JSON output; log to stdout (captured by Docker/K8s). |
|10 | **A10 – Server‑Side Request Forgery (SSRF)** | CWE‑918 | Potential use of external URLs in “track import” or “album cover fetch” (not shown). | An attacker could force the service to request internal resources. | Whitelist allowed domains, use `httpx` with `transport=AsyncHTTPTransport(verify=True)` and a DNS‑resolver that blocks private IP ranges. |

---

## 🔐 Detailed Remediation Guide  

Below are concrete code changes and configuration recommendations that close the gaps identified above.  
All snippets assume you will replace the existing sections with the new, hardened versions.

---

### 1️⃣ Settings – Centralised, Secrets‑First Configuration  

**File:** `app/config/settings.py`

```python
# app/config/settings.py
import os
from pathlib import Path
from typing import Literal, Annotated

from pydantic import (
    BaseSettings,
    Field,
    RedisDsn,
    PostgresDsn,
    SecretStr,
    model_validator,
    ValidationInfo,
)

class Settings(BaseSettings):
    """
    Centralised configuration object.
    All values can be overridden by environment variables (prefixed with `APP_`).
    Secrets are loaded as SecretStr to avoid accidental logging.
    """

    # ------------------------------------------------------------------ #
    # Core application
    # ------------------------------------------------------------------ #
    APP_NAME: str = "spotify_clone"
    ENVIRONMENT: Literal["development", "staging", "production"] = Field(
        default="development", env="APP_ENV"
    )
    DEBUG: bool = Field(default=False, env="APP_DEBUG")

    # ------------------------------------------------------------------ #
    # Server
    # ------------------------------------------------------------------ #
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    ROOT_PATH: str = ""                     # useful when behind a reverse‑proxy

    # ------------------------------------------------------------------ #
    # Database (PostgreSQL)
    # ------------------------------------------------------------------ #
    POSTGRES_DSN: PostgresDsn = Field(..., env="POSTGRES_DSN")
    # Example: postgres+asyncpg://user:password@db:5432/spotify

    # ------------------------------------------------------------------ #
    # Redis (for cache, rate‑limit, token store)
    # ------------------------------------------------------------------ #
    REDIS_DSN: RedisDsn = Field(..., env="REDIS_DSN")

    # ------------------------------------------------------------------ #
    # JWT – use asymmetric keys in production, symmetric in dev only
    # ------------------------------------------------------------------ #
    JWT_ALGORITHM: str = Field(default="HS256", env="JWT_ALGORITHM")
    JWT_SECRET_KEY: SecretStr = Field(..., env="JWT_SECRET_KEY")   # HS256 secret
    JWT_PRIVATE_KEY: SecretStr | None = Field(default=None, env="JWT_PRIVATE_KEY")   # RS256 private key PEM
    JWT_PUBLIC_KEY: SecretStr | None = Field(default=None, env="JWT_PUBLIC_KEY")     # RS256 public key PEM
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, env="ACCESS_TOKEN_EXPIRE_MINUTES")
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=30, env="REFRESH_TOKEN_EXPIRE_DAYS")

    # ------------------------------------------------------------------ #
    # Security defaults
    # ------------------------------------------------------------------ #
    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: ["https://myfrontend.example.com"],
        env="CORS_ORIGINS",
    )
    # Rate‑limit defaults (requests per minute)
    RATE_LIMIT: int = Field(default=60, env="RATE_LIMIT")

    @model_validator(mode="after")
    def check_jwt_keys(cls, values: ValidationInfo):
        """
        Enforce that a signing key is present and matches the algorithm.
        """
        alg = values.data.get("JWT_ALGORITHM")
        if alg.startswith("HS"):
            if not values.data.get("JWT_SECRET_KEY"):
                raise ValueError("JWT_SECRET_KEY must be set for HS* algorithms")
        elif alg.startswith("RS"):
            if not (values.data.get("JWT_PRIVATE_KEY") and values.data.get("JWT_PUBLIC_KEY")):
                raise ValueError("Both JWT_PRIVATE_KEY and JWT_PUBLIC_KEY must be set for RS* algorithms")
        else:
            raise ValueError(f"Unsupported JWT_ALGORITHM: {alg}")
        return values

    class Config:
        env_prefix = "APP_"
        case_sensitive = False
        # Prevent accidental leakage of secrets when printing the Settings object