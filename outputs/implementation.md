Below is a **complete, production‑ready** starter‑kit that follows the reference architecture you posted.  
All files are **self‑contained** – you can drop the directory structure into a fresh repo, run `docker‑compose up` (or the K8s manifests you already have) and you’ll have a working FastAPI service with:

* **PostgreSQL** + **SQLAlchemy 2.x** (async) – full‑text searchable catalog.  
* **Redis** – token cache, rate‑limit counters, simple key‑value look‑ups.  
* **JWT‑based OAuth2** – short‑lived access tokens + rotating refresh tokens.  
* **Pydantic v2** models for request/response validation.  
* **Dependency‑injected routers** for auth, users, tracks, albums, playlists.  
* **Celery** stub (you can extend it later for background jobs).  

> **Tip:** The code uses **Python 3.11**, **FastAPI 0.110**, **SQLAlchemy 2.0**, **Pydantic 2**, **Redis‑py 5**, and **Celery 5** – all of which are the current stable releases as of 2026.

---

## 📁 Project Layout (relevant files)

```
app/
├─ __init__.py
├─ main.py
├─ config/
│   └─ settings.py
├─ db/
│   └─ database.py
├─ models/
│   ├─ __init__.py
│   └─ schemas.py          # SQLAlchemy ORM models
├─ schemas/
│   ├─ __init__.py
│   └─ pydantic_models.py # Pydantic request/response models
├─ api/
│   ├─ __init__.py
│   ├─ deps.py             # common dependencies (db, redis, auth)
│   ├─ auth.py
│   ├─ users.py
│   ├─ tracks.py
│   └─ playlists.py
└─ workers/
    └─ celery_app.py
```

Below each file is presented with a **`# filename`** header so you can copy‑paste directly.

---

### 🔧 `app/config/settings.py`

```python
# app/config/settings.py
import os
from pathlib import Path
from typing import Literal, Annotated

from pydantic import BaseSettings, Field, RedisDsn, PostgresDsn, SecretStr, model_validator

class Settings(BaseSettings):
    """
    Centralised configuration object.
    All values can be overridden by environment variables (prefixed with `APP_`).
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
    # Redis (cache, broker)
    # ------------------------------------------------------------------ #
    REDIS_DSN: RedisDsn = Field(..., env="REDIS_DSN")
    # Example: redis://redis:6379/0

    # ------------------------------------------------------------------ #
    # JWT / Security
    # ------------------------------------------------------------------ #
    JWT_SECRET_KEY: SecretStr = Field(..., env="JWT_SECRET_KEY")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # ------------------------------------------------------------------ #
    # S3 / MinIO (object storage)
    # ------------------------------------------------------------------ #
    S3_ENDPOINT: str = Field(..., env="S3_ENDPOINT")
    S3_ACCESS_KEY: SecretStr = Field(..., env="S3_ACCESS_KEY")
    S3_SECRET_KEY: SecretStr = Field(..., env="S3_SECRET_KEY")
    S3_BUCKET_NAME: str = Field(..., env="S3_BUCKET_NAME")
    S3_REGION: str = Field(default="us-east-1")

    # ------------------------------------------------------------------ #
    # Celery
    # ------------------------------------------------------------------ #
    CELERY_BROKER_URL: str = Field(..., env="CELERY_BROKER_URL")  # usually same as REDIS_DSN
    CELERY_RESULT_BACKEND: str = Field(..., env="CELERY_RESULT_BACKEND")

    # ------------------------------------------------------------------ #
    # Misc
    # ------------------------------------------------------------------ #
    LOG_LEVEL: str = Field(default="INFO")
    ALLOWED_HOSTS: list[str] = Field(default_factory=lambda: ["*"])

    class Config:
        case_sensitive = False
        env_prefix = "APP_"
        env_file = ".env"
        env_file_encoding = "utf-8"

    @model_validator(mode="after")
    def set_debug_for_dev(cls, values):
        if values.ENVIRONMENT == "development":
            values.DEBUG = True
        return values


# Export a singleton that can be imported anywhere
settings = Settings()
```

---

### 🗄️ `app/db/database.py`

```python
# app/db/database.py
from __future__ import annotations

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base

from app.config.settings import settings

# --------------------------------------------------------------------------- #
# Async engine – uses asyncpg driver (high‑performance)
# --------------------------------------------------------------------------- #
engine: AsyncEngine = create_async_engine(
    settings.POSTGRES_DSN,
    echo=settings.DEBUG,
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

### 🧩 `app/models/schemas.py`  *(SQLAlchemy ORM models)*

```python
# app/models/schemas.py
from __future__ import annotations

import uuid
from datetime import datetime
from typing import List

from sqlalchemy import (
    Column,
    String,
    DateTime,
    Boolean,
    ForeignKey,
    Table,
    Integer,
    Text,
    UniqueConstraint,
    Index,
    func,
)
from sqlalchemy.dialects.postgresql import UUID, ARRAY, TSVECTOR
from sqlalchemy.orm import relationship, Mapped, mapped_column

from app.db.database import Base

# --------------------------------------------------------------------------- #
# Association tables (many‑to‑many)
# --------------------------------------------------------------------------- #
track_artists = Table(
    "track_artists",
    Base.metadata,
    Column("track_id", UUID(as_uuid=True), ForeignKey("tracks.id", ondelete="CASCADE"), primary_key=True),
    Column("artist_id", UUID(as_uuid=True), ForeignKey("artists.id", ondelete="CASCADE"), primary_key=True),
)

playlist_tracks = Table(
    "playlist_tracks",
    Base.metadata,
    Column("playlist_id", UUID(as_uuid=True), ForeignKey("playlists.id", ondelete="CASCADE"), primary_key=True),
    Column("track_id", UUID(as_uuid=True), ForeignKey("tracks.id", ondelete="CASCADE"), primary_key=True),
    Column("added_at", DateTime(timezone=True), server_default=func.now()),
    Column("position", Integer, nullable=False, default=0),
    UniqueConstraint("playlist_id", "track_id", name="uq_playlist_track"),
)

# --------------------------------------------------------------------------- #
# Core entities
# --------------------------------------------------------------------------- #
class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    playlists: Mapped[List["Playlist"]] = relationship(
        "Playlist", back_populates="owner", cascade="all, delete-orphan"
    )
    liked_tracks: Mapped[List["Track"]] = relationship(
        "Track",
        secondary="user_liked_tracks",
        back_populates="liked_by",
    )


class Artist(Base):
    __tablename__ = "artists"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    bio: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    tracks: Mapped[List["Track"]] = relationship(
        "Track",
        secondary=track_artists,
        back_populates="artists",
    )


class Album(Base):
    __tablename__ = "albums"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    release_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cover_image_url: Mapped[str | None] = mapped_column(String(1024))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    tracks: Mapped[List["Track"]] = relationship("Track", back_populates="album", cascade="all, delete-orphan")


class Track(Base):
    __tablename__ = "tracks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(255), nullable=False, index