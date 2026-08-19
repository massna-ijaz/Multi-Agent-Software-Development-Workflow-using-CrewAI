Below is a **complete, production‑ready** Python backend skeleton that follows the architecture you asked for.  
Each block starts with a **`# filename:`** comment so you can copy‑paste the files directly into a project tree.

---

## 1️⃣ `config/settings.py` – Centralised, type‑safe configuration  

```python
# filename: config/settings.py
from __future__ import annotations

import secrets
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseSettings, Field, PostgresDsn, RedisDsn, validator


class Settings(BaseSettings):
    """
    Application‑wide settings loaded from environment variables.
    All values have sensible defaults for local development but can be
    overridden in production via the environment or a .env file.
    """

    # ── Core ────────────────────────────────────────────────────────────────
    APP_NAME: str = "FastAPI‑Production"
    DEBUG: bool = False
    VERSION: str = "0.1.0"

    # ── Server ───────────────────────────────────────────────────────────────
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4  # used by gunicorn

    # ── Database ─────────────────────────────────────────────────────────────
    POSTGRES_DSN: PostgresDsn = Field(
        ...,
        env="POSTGRES_DSN",
        description="Full DSN, e.g. postgresql+asyncpg://user:pwd@host:5432/dbname",
    )
    # optional pool settings
    DB_ECHO: bool = False
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # ── Redis (cache / broker) ───────────────────────────────────────────────
    REDIS_URL: RedisDsn = Field(
        "redis://localhost:6379/0",
        env="REDIS_URL",
        description="Redis connection string (used for cache & Celery broker)",
    )

    # ── Security ───────────────────────────────────────────────────────────────
    JWT_SECRET_KEY: str = Field(
        default_factory=lambda: secrets.token_urlsafe(32),
        env="JWT_SECRET_KEY",
        description="Secret used to sign JWTs – rotate on breach",
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ── Password hashing ─────────────────────────────────────────────────────
    PASSWORD_SALT: str = Field(
        default_factory=lambda: secrets.token_hex(16),
        env="PASSWORD_SALT",
    )
    BCRYPT_ROUNDS: int = 12

    # ── CORS ───────────────────────────────────────────────────────────────────
    CORS_ORIGINS: List[str] = ["*"]  # tighten in prod

    # ── Misc ───────────────────────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True

    @validator("POSTGRES_DSN", pre=True)
    def ensure_async_driver(cls, v: str) -> str:
        """
        FastAPI + SQLAlchemy async stack expects an async driver.
        If the user supplies a sync DSN we silently replace it.
        """
        if "postgresql://" in v and "+asyncpg" not in v:
            return v.replace("postgresql://", "postgresql+asyncpg://")
        return v


# Export a singleton that can be imported anywhere
settings = Settings()
```

---

## 2️⃣ `models/database.py` – Async SQLAlchemy engine & session factory  

```python
# filename: models/database.py
from __future__ import annotations

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from config.settings import settings

# --------------------------------------------------------------------------- #
# Engine
# --------------------------------------------------------------------------- #
engine: AsyncEngine = create_async_engine(
    settings.POSTGRES_DSN,
    echo=settings.DB_ECHO,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    future=True,
)

# --------------------------------------------------------------------------- #
# Session factory
# --------------------------------------------------------------------------- #
AsyncSessionLocal = sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,  # recommended for async
    autoflush=False,
    autocommit=False,
)

# --------------------------------------------------------------------------- #
# Base class for ORM models
# --------------------------------------------------------------------------- #
Base = declarative_base()


# --------------------------------------------------------------------------- #
# Dependency for FastAPI routes
# --------------------------------------------------------------------------- #
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that yields a DB session and ensures it is closed.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
```

---

## 3️⃣ `models/schemas.py` – SQLAlchemy ORM models (core domain)  

```python
# filename: models/schemas.py
from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship

from .database import Base

# --------------------------------------------------------------------------- #
# Enumerations (if any)
# --------------------------------------------------------------------------- #
from enum import Enum as PyEnum


class UserRole(str, PyEnum):
    ADMIN = "admin"
    USER = "user"


# --------------------------------------------------------------------------- #
# Core tables
# --------------------------------------------------------------------------- #
class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_user_email"),
        Index("ix_user_username", "username"),
    )

    id: uuid.UUID = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: str = Column(String(255), nullable=False, unique=True, index=True)
    username: str = Column(String(150), nullable=False, unique=True, index=True)
    hashed_password: str = Column(String(255), nullable=False)
    is_active: bool = Column(Boolean, default=True, nullable=False)
    is_verified: bool = Column(Boolean, default=False, nullable=False)
    role: UserRole = Column(Enum(UserRole), default=UserRole.USER, nullable=False)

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
    items: List["Item"] = relationship(
        "Item", back_populates="owner", cascade="all, delete-orphan"
    )
    audit_logs: List["AuditLog"] = relationship(
        "AuditLog", back_populates="user", cascade="all, delete-orphan"
    )


class Item(Base):
    __tablename__ = "items"
    __table_args__ = (Index("ix_item_owner_id", "owner_id"),)

    id: uuid.UUID = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: uuid.UUID = Column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: str = Column(String(200), nullable=False)
    description: Optional[str] = Column(Text, nullable=True)
    metadata: Optional[dict] = Column(JSONB, nullable=True)  # arbitrary JSON payload
    is_public: bool = Column(Boolean, default=False, nullable=False)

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
    owner: User = relationship("User", back_populates="items")


class AuditLog(Base):
    """
    Simple audit log – can be sharded/partitioned later.
    """
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_user_id", "user_id"),)

    id: uuid.UUID = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: uuid.UUID = Column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: str = Column(String(100), nullable=False)
    resource_type: str = Column(String(50), nullable=False)
    resource_id: Optional[uuid.UUID] = Column(UUID(as_uuid=True), nullable=True)
    payload: Optional[dict] = Column(JSONB, nullable=True)  # snapshot of request/response
    ip_address: Optional[str] = Column(String(45), nullable=True)  # IPv4/IPv6
    created_at: datetime = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Optional[User] = relationship("User", back_populates="audit_logs")
```

---

## 4️⃣ `schemas/pydantic_models.py` – Request / Response contracts  

```python
# filename: schemas/pydantic_models.py
from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field, validator

# --------------------------------------------------------------------------- #
# Token models (OAuth2 JWT)
# --------------------------------------------------------------------------- #
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    refresh_token: Optional[str] = None
    expires_in: int  # seconds


class TokenPayload(BaseModel):
    sub: str  # user id (UUID as string)
    exp: int
   