Below is a **complete, production‑ready** starter implementation that follows the reference architecture.  
All files are ready to be placed in a typical FastAPI project layout:

```
app/
├── api/
│   ├── __init__.py
│   ├── deps.py
│   ├── auth.py
│   ├── users.py
│   ├── projects.py
│   └── tasks.py
├── config/
│   └── settings.py
├── models/
│   ├── __init__.py
│   ├── database.py
│   └── schemas.py
├── schemas/
│   ├── __init__.py
│   └── pydantic_models.py
└── main.py
```

> **NOTE** – The code uses **SQLAlchemy 2.0 (async)**, **Pydantic 2**, **FastAPI 0.110**, **argon2‑cffi**, **PyJWT**, and **redis‑asyncio**.  
> Adjust the Docker/Kubernetes manifests, Alembic migrations, and secret‑management integration (Vault, AWS Secrets Manager, etc.) separately – they are outside the scope of the requested files.

---

## 📁 `app/config/settings.py`

```python
# filename: app/config/settings.py
from __future__ import annotations

import secrets
from pathlib import Path
from typing import Any, Literal, Optional, Tuple

from pydantic import (
    AnyHttpUrl,
    BaseSettings,
    Field,
    PostgresDsn,
    RedisDsn,
    validator,
)


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    # ── Core ─────────────────────────────────────────────────────────────────────
    APP_NAME: str = "Task Management API"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = False

    # ── Server ───────────────────────────────────────────────────────────────────
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    ROOT_PATH: str = ""  # useful when behind a reverse‑proxy

    # ── URLs ─────────────────────────────────────────────────────────────────────
    API_V1_STR: str = "/api/v1"
    DOCS_URL: str = "/docs"
    REDOC_URL: str = "/redoc"

    # ── Database ────────────────────────────────────────────────────────────────
    POSTGRES_DSN: PostgresDsn = Field(..., env="POSTGRES_DSN")
    # Example: postgres+asyncpg://user:pass@db:5432/taskdb

    # ── Redis (cache, rate‑limit, broker) ───────────────────────────────────────
    REDIS_DSN: RedisDsn = Field(..., env="REDIS_DSN")
    # Example: redis://:password@redis:6379/0

    # ── JWT ─────────────────────────────────────────────────────────────────────
    JWT_PRIVATE_KEY_PATH: Path = Path("/run/secrets/jwt_private_key.pem")
    JWT_PUBLIC_KEY_PATH: Path = Path("/run/secrets/jwt_public_key.pem")
    JWT_ALGORITHM: str = "RS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ── Security ────────────────────────────────────────────────────────────────
    PASSWORD_HASHER: Literal["argon2"] = "argon2"
    ARGON2_TIME_COST: int = 2
    ARGON2_MEMORY_COST: int = 102400  # 100 MiB
    ARGON2_PARALLELISM: int = 8

    # ── Rate limiting ───────────────────────────────────────────────────────────
    RATE_LIMIT: int = 100  # requests
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    # ── Misc ────────────────────────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"

    # ── Validators ─────────────────────────────────────────────────────────────
    @validator("JWT_PRIVATE_KEY_PATH", "JWT_PUBLIC_KEY_PATH")
    def _key_must_exist(cls, v: Path) -> Path:
        if not v.is_file():
            raise ValueError(f"Key file not found: {v}")
        return v

    @validator("DEBUG", pre=True)
    def _set_debug(cls, v: Any, values: dict) -> bool:
        # Force DEBUG on non‑production environments
        if values.get("ENVIRONMENT") != "production":
            return True
        return bool(v)

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"


# Export a singleton that can be imported anywhere
settings = Settings()
```

---

## 📁 `app/models/database.py`

```python
# filename: app/models/database.py
from __future__ import annotations

import asyncio
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import declarative_base

from app.config.settings import settings

# --------------------------------------------------------------------------- #
# Async engine – uses asyncpg driver (high‑performance)
# --------------------------------------------------------------------------- #
engine: AsyncEngine = create_async_engine(
    settings.POSTGRES_DSN,
    echo=settings.DEBUG,
    pool_pre_ping=True,
    pool_size=20,
    max_overflow=10,
    future=True,
)

# Session factory – `expire_on_commit=False` keeps objects usable after commit
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)

# Base class for all ORM models
Base = declarative_base()


# --------------------------------------------------------------------------- #
# Dependency for FastAPI routes
# --------------------------------------------------------------------------- #
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield a database session and ensure proper cleanup."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# --------------------------------------------------------------------------- #
# Helper to create tables (used by `docker-entrypoint.sh` or alembic)
# --------------------------------------------------------------------------- #
async def init_db() -> None:
    """Create all tables – only for dev / initial bootstrap."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# --------------------------------------------------------------------------- #
# Run `init_db` when the module is executed directly (e.g. `python -m app.models.database`)
# --------------------------------------------------------------------------- #
if __name__ == "__main__":
    asyncio.run(init_db())
```

---

## 📁 `app/models/schemas.py`  *(SQLAlchemy ORM models)*

```python
# filename: app/models/schemas.py
from __future__ import annotations

import enum
from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from .database import Base


# --------------------------------------------------------------------------- #
# Enumerations
# --------------------------------------------------------------------------- #
class TaskStatus(str, enum.Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    BLOCKED = "blocked"


class Role(str, enum.Enum):
    ADMIN = "admin"
    MANAGER = "manager"
    DEVELOPER = "developer"
    VIEWER = "viewer"


# --------------------------------------------------------------------------- #
# Core tables
# --------------------------------------------------------------------------- #
class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("email", name="uq_user_email"),)

    id: int = Column(Integer, primary_key=True, index=True)
    uuid: UUID = Column(UUID(as_uuid=True), default=uuid4, unique=True, nullable=False)
    email: str = Column(String(255), nullable=False, unique=True, index=True)
    hashed_password: str = Column(String(255), nullable=False)
    full_name: str | None = Column(String(255))
    is_active: bool = Column(Boolean, default=True, nullable=False)
    is_superuser: bool = Column(Boolean, default=False, nullable=False)
    role: Role = Column(Enum(Role), default=Role.DEVELOPER, nullable=False)
    created_at: datetime = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: datetime = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    projects = relationship("Project", back_populates="owner", cascade="all, delete")
    tasks_created = relationship(
        "Task", back_populates="creator", foreign_keys="Task.created_by_id"
    )
    tasks_assigned = relationship(
        "TaskAssignment", back_populates="assignee", cascade="all, delete"
    )


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (UniqueConstraint("name", "owner_id", name="uq_project_name_owner"),)

    id: int = Column(Integer, primary_key=True, index=True)
    uuid: UUID = Column(UUID(as_uuid=True), default=uuid4, unique=True, nullable=False)
    name: str = Column(String(255), nullable=False)
    description: str | None = Column(Text)
    owner_id: int = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    is_archived: bool = Column(Boolean, default