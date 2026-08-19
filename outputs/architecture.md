Below is a **complete, production‑ready reference architecture** for the **Task‑Management API** that satisfies every “must” requirement, covers the “should” items and leaves a clear path for the “nice‑to‑have” extensions.  

The design is deliberately **technology‑agnostic where possible** (e.g., you can swap the message broker) but the **core stack** you asked for – **FastAPI, PostgreSQL, Redis, Docker** – is the default implementation.

---

## 1️⃣ Tech‑Stack Overview  

| Layer | Technology | Reason for Choice (production focus) |
|-------|------------|--------------------------------------|
| **API / Business Logic** | **FastAPI (Python 3.11)** | High‑performance (Starlette + Pydantic), async‑first, automatic OpenAPI docs, easy dependency injection for auth, rate‑limit, DB sessions. |
| **Web Server / Edge** | **NGINX (as reverse‑proxy & TLS terminator)** | Handles HTTPS, HTTP/2, client‑IP forwarding, health‑check endpoints, static file serving for docs, can also do basic rate‑limit before hitting the app. |
| **Authentication** | **PyJWT + RSA‑256 keys** (private key stored in Vault/Secrets Manager) | Asymmetric signing → token verification can be off‑loaded to any service without sharing secret. |
| **Password Hashing** | **argon2‑cffi** (Argon2id) | OWASP‑recommended memory‑hard KDF. |
| **Database** | **PostgreSQL 15** (primary) + **TimescaleDB extension** (optional for activity‑log time‑series) | ACID, rich relational features, full‑text search (GIN indexes), partitioning & sharding support. |
| **Cache / Rate‑limit / Session Store** | **Redis 7 (cluster mode)** | Fast in‑memory store for JWT revocation list, per‑IP rate‑limit counters, short‑lived task‑assignment notifications, and optional pub/sub for WebSocket events. |
| **Message Broker (event hook)** | **Redis Streams** (or RabbitMQ/Kafka if you need stronger durability) | Emits `task.assigned`, `project.created`, etc. – consumed by downstream services or WebSocket server. |
| **Object Storage (attachments)** | **MinIO** (S3‑compatible) – runs in Docker for dev, replace with AWS S3 / GCS in prod. |
| **Containerisation & Orchestration** | **Docker Compose** (local) → **Kubernetes** (prod) | Immutable images, health‑checks, rolling updates, auto‑scaling. |
| **Observability** | **Prometheus + Grafana** (metrics) <br> **ELK (Elastic‑Logstash‑Kibana) or Loki** (logs) <br> **OpenTelemetry SDK** (traces) | Structured JSON logs, request‑ID propagation, latency histograms, error rates. |
| **CI/CD** | **GitHub Actions / GitLab CI** → Build → Test → Scan (Bandit, Trivy) → Push to registry → Deploy (ArgoCD/Flux) | Automated quality gates, container image signing. |
| **Secrets Management** | **HashiCorp Vault** (or cloud KMS) | Stores RSA private key, DB credentials, MinIO access keys. |
| **Testing** | **Pytest + HTTPX + Factory‑Boy** | Unit, integration, contract tests; CI runs >90 % coverage. |
| **Documentation** | **FastAPI auto‑generated OpenAPI** + **ReDoc** (served via `/docs` & `/redoc`) | Keeps API contract in sync with code. |

---

## 2️⃣ ASCII Component Diagram  

```
+-------------------+          +-------------------+          +-------------------+
|   Client Apps     |  HTTPS   |   NGINX (Edge)    |  HTTP/2  |   FastAPI App(s)  |
| (Web, Mobile, CLI) <-------> |  TLS Termination  <--------> |  (uvicorn/gunicorn)|
+-------------------+          +-------------------+          +-------------------+
                                         |                         |
                                         |                         |
                                         |                         |
               +-------------------------+-------------------------+-------------------+
               |                         |                         |                   |
               |                         |                         |                   |
        +------+-----+            +------+-----+            +------+-----+       +-----+------+
        |  Redis     |            | PostgreSQL |            |  MinIO   |       |  Vault    |
        | (Cache,   |            | (Core DB)  |            | (S3‑like)|       | (Secrets) |
        |  Rate‑lim |            +------------+            +----------+       +-----------+
        |  Pub/Sub) |                     ^                     ^                ^
        +------+----+                     |                     |                |
               |                         |                     |                |
               |                         |                     |                |
        +------+-----+            +------+-----+        +------+-----+   +------+------+
        |  Redis     |            |  Timescale |        |  Worker   |   |  CI/CD      |
        |  Streams   |            |  (optional)|        |  (Celery) |   |  (GitHub)   |
        +------------+            +------------+        +-----------+   +------------+

Legend:
 • FastAPI runs stateless workers behind a load‑balancer (K8s Service/Ingress).
 • Redis Streams feed the optional WebSocket/Notification service.
 • Workers (Celery + Redis broker) process heavy tasks (email, file‑virus‑scan, bulk import).
 • All services expose health‑check endpoints (`/healthz`) for Kubernetes liveness/readiness probes.
```

*In a Kubernetes deployment each box becomes a **Deployment** + **Service**; Redis and PostgreSQL run in **StatefulSets** with persistent volumes.*

---

## 3️⃣ Database Schema (PostgreSQL)

Below is the **core relational model**. All tables use **UUID primary keys** (`gen_random_uuid()`) and **created_at / updated_at** timestamps.  

```sql
-- extensions
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "btree_gin";
CREATE EXTENSION IF NOT EXISTS "unaccent";

-- 1. Users & RBAC ------------------------------------------------------------
CREATE TABLE roles (
    id   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL UNIQUE               -- admin, owner, member, guest
);

CREATE TABLE users (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name     TEXT,
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE user_roles (
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    role_id UUID REFERENCES roles(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, role_id)
);

-- 2. Projects ---------------------------------------------------------------
CREATE TABLE projects (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id    UUID REFERENCES users(id) ON DELETE SET NULL,
    name        TEXT NOT NULL,
    description TEXT,
    is_public   BOOLEAN NOT NULL DEFAULT FALSE,
    tags        TEXT[] DEFAULT '{}',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 3. Project Membership (owner, member, guest) -----------------------------
CREATE TABLE project_members (
    project_id UUID REFERENCES projects(id) ON DELETE CASCADE,
    user_id    UUID REFERENCES users(id) ON DELETE CASCADE,
    role       TEXT NOT NULL CHECK (role IN ('owner','member','guest')),
    added_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (project_id, user_id)
);

-- 4. Tasks ------------------------------------------------------------------
CREATE TYPE task_status AS ENUM ('todo','in_progress','blocked','done');
CREATE TYPE task_priority AS ENUM ('low','medium','high','critical');

CREATE TABLE tasks (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id   UUID REFERENCES projects(id) ON DELETE CASCADE,
    creator_id   UUID REFERENCES users(id) ON DELETE SET NULL,
    assignee_id  UUID REFERENCES users(id) ON DELETE SET NULL,
    title        TEXT NOT NULL,
    description  TEXT,
    status       task_status NOT NULL DEFAULT 'todo',
    priority     task_priority NOT NULL DEFAULT 'medium',
    due_date     DATE,
    tags         TEXT[] DEFAULT '{}',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Full‑text search index
    tsv          TSVECTOR GENERATED ALWAYS AS (
                     setweight(to_tsvector('english', coalesce(title,'')), 'A') ||
                     setweight(to_tsvector('english', coalesce(description,'')), 'B')
                 ) STORED
);

CREATE INDEX idx_tasks_project ON tasks(project_id);
CREATE INDEX idx_tasks_status  ON tasks(status);
CREATE INDEX idx_tasks_tsv     ON tasks USING GIN (tsv);

-- 5. Comments ---------------------------------------------------------------
CREATE TABLE comments (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    task_id     UUID REFERENCES tasks(id) ON DELETE CASCADE,
    author_id   UUID REFERENCES users(id) ON DELETE SET NULL,
    body        TEXT NOT NULL,
    created_at  TIMESTAM