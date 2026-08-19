## 📋 Structured Specification – Task Management API  

---

### 1️⃣ Prioritized Functional Features  

| Priority | Feature | Short Description |
|----------|---------|-------------------|
| 🔴 **Must** | **User Registration & Login** | End‑users can sign‑up and obtain a JWT token via `/auth/register` and `/auth/login`. |
| 🔴 **Must** | **JWT Authentication & Authorization** | All protected endpoints require a valid JWT (Bearer). Middleware validates token and extracts user ID/role. |
| 🔴 **Must** | **Project CRUD** | Create, read, update, delete projects (`/projects`). Only the project owner (or admin) can modify/delete. |
| 🔴 **Must** | **Task CRUD within a Project** | Tasks belong to a project (`/projects/:projectId/tasks`). Create, list, update, delete. Tasks have status, assignee, due date, priority. |
| 🔴 **Must** | **Comment CRUD on Tasks** | Users can add, edit, delete comments on a task (`/tasks/:taskId/comments`). Only comment author or admin can edit/delete. |
| 🔴 **Must** | **Role‑Based Access Control (RBAC)** | Roles: **Admin**, **Project Owner**, **Member**, **Guest**. Permissions enforced per endpoint. |
| 🟡 **Should** | **Task Assignment & Notification Hook** | Assign a task to a user; emit an event (e.g., WebSocket or webhook) that downstream services can listen to. |
| 🟡 **Should** | **Search & Filtering** | Query parameters to filter projects/tasks by status, assignee, tags, date ranges, full‑text search on titles/descriptions. |
| 🟡 **Should** | **Pagination & Sorting** | Standard `page`, `limit`, `sort` query params for list endpoints. |
| 🟢 **Nice** | **File Attachments** | Allow uploading files to tasks/comments (store metadata, link to external storage). |
| 🟢 **Nice** | **Activity Log / Audit Trail** | Record every create/update/delete action with user, timestamp, and diff. |
| 🟢 **Nice** | **Bulk Operations** | Bulk create/update/delete of tasks via CSV/JSON payloads. |
| 🟢 **Nice** | **Internationalisation (i18n) of Error Messages** | Return error messages in the language requested via `Accept-Language`. |

---

### 2️⃣ Non‑Functional Requirements  

| Priority | Category | Requirement |
|----------|----------|-------------|
| 🔴 **Must** | **Security** | • JWT signed with RSA‑256 (asymmetric) <br>• Passwords hashed with Argon2id <br>• HTTPS enforced (TLS 1.2+) <br>• Rate‑limit: 100 requests/ minute per IP <br>• OWASP Top 10 mitigations (SQLi, XSS, CSRF, etc.) |
| 🔴 **Must** | **Performance** | • 95th‑percentile response time ≤ 200 ms for read endpoints under 100 RPS <br>• Write endpoints ≤ 300 ms under 50 RPS |
| 🔴 **Must** | **Scalability** | • Stateless API servers (horizontal scaling) <br>• Data store sharding/partitioning strategy for projects & tasks |
| 🔴 **Must** | **Reliability & Availability** | • 99.9 % uptime SLA <br>• Automatic health‑checks & graceful shutdown <br>• Retry logic for transient DB/network errors |
| 🟡 **Should** | **Observability** | • Structured JSON logs (request ID, user ID, latency) <br>• Metrics exposed via Prometheus (`/metrics`) <br>• Distributed tracing (OpenTelemetry) |
| 🟡 **Should** | **Maintainability** | • Clean architecture (controllers → services → repositories) <br>• 80 %+ unit test coverage <br>• API versioning (`/v1/…`) |
| 🟢 **Nice** | **Deployability** | • Dockerfile + Docker‑Compose for local dev <br>• Helm chart for Kubernetes <br>• CI/CD pipeline (GitHub Actions) |
| 🟢 **Nice** | **Documentation** | • OpenAPI 3.0 spec generated automatically <br>• Interactive Swagger UI <br>• README with quick‑start guide |
| 🟢 **Nice** | **Compliance** | • GDPR‑compatible data deletion endpoint (`/users/me`) <br>• Data retention policy configurable |

---

### 3️⃣ User Roles Table  

| Role | Description | Permissions (high‑level) |
|------|-------------|--------------------------|
| **Admin** | System‑wide super‑user | • Manage all projects, tasks, comments <br>• Manage users & roles <br>• View audit logs |
| **Project Owner** | Creator of a project | • Full CRUD on own projects <br>• Manage members of the project (invite/remove) <br>• Full CRUD on tasks/comments within the project |
| **Member** | Assigned to a project | • View project & tasks <br>• Create/Update/Delete tasks they are assigned to or have created <br>• Add/Edit/Delete own comments |
| **Guest** | Read‑only external stakeholder | • View projects & tasks (no write) <br>• No comment creation |
| **Unauthenticated** | Public internet user | • Access only `/auth/*` endpoints (register, login) <br>• No access to any other resources |

---

### 4️⃣ Data Entities (ER‑style)  

| Entity | Key Fields | Relationships | Important Constraints |
|--------|------------|---------------|-----------------------|
| **User** | `id (UUID PK)`, `email (unique)`, `password_hash`, `full_name`, `role (enum)`, `created_at`, `updated_at` | 1‑M **Project** (owner) <br> M‑M **ProjectMember** (membership) <br> 1‑M **Task** (assignee) <br> 1‑M **Comment` (author) | Email must be verified (optional). |
| **Project** | `id (UUID PK)`, `name`, `description`, `owner_id (FK → User)`, `created_at`, `updated_at` | 1‑M **Task** <br> M‑M **ProjectMember** (users with access) | Owner cannot be null. |
| **ProjectMember** | `project_id (FK)`, `user_id (FK)`, `role_in_project (enum: owner/member/guest)`, `joined_at` | Composite PK (`project_id`, `user_id`) | Enforces per‑project RBAC. |
| **Task** | `id (UUID PK)`, `project_id (FK)`, `title`, `description`, `status (enum)`, `priority (enum)`, `assignee_id (FK → User, nullable)`, `due_date`, `created_by (FK → User)`, `created_at`, `updated_at` | 1‑M **Comment** | Status defaults to `TODO`. |
| **Comment** | `id (UUID PK)`, `task_id (FK)`, `author_id (FK → User)`, `content`, `created_at`, `updated_at` | — | Content length ≤ 2000 chars. |
| **AuditLog** (optional) | `id (PK)`, `entity_type`, `entity_id`, `action (enum)`, `performed_by (FK → User)`, `timestamp`, `payload_before`, `payload_after` | — | Write‑only for compliance. |
| **RefreshToken** (optional) | `token (hash PK)`, `user_id (FK)`, `issued_at`, `expires_at`, `revoked_at` | — | Enables token rotation. |

---

### 5️⃣ Acceptance Criteria  

#### 5.1 Authentication & Authorization  
1. **Given** a new user registers with a unique email and password, **when** they POST to `/auth/register`, **then** they receive a `201 Created` with a JWT and refresh token.  
2. **Given** valid credentials, **when** they POST to `/auth/login`, **then** they receive a JWT (expires in 15 min) and a refresh token.  
3. **Given** an expired or tampered JWT, **when** they call any protected endpoint, **then** the API returns `401 Unauthorized`.  
4. **Given** a user with role **Member**, **when** they attempt to delete a project they do not own, **then** the API returns `403 Forbidden`.  

#### 5.2 Project Management  
5. **Given** an authenticated **Project Owner**, **when** they POST `/projects` with valid payload, **then** a project is created and returned with `201 Created`.  
6. **Given** a project ID, **when** the owner or admin GET `/projects/:id`, **then** the full project details are returned (`200 OK`).  
7. **Given** a non‑owner trying to PATCH `/projects/:id`, **then** response is `403 Forbidden`.  

#### 5.3 Task Management  
8. **Given** a valid project ID and an authenticated member, **when** they POST `/projects/:projectId/tasks`, **then** a task is created (`201 Created`).  
9. **Given** a task ID, **when** the assignee or creator PATCH `/tasks/:id` to change status, **then** the status updates and `200 OK` is returned.  
10. **Given** a task belonging to a project the user cannot access, **when** they GET `/tasks/:id`, **then** `404 Not Found` (or `403` depending on design) is returned.  

#### 5.4 Comments  
11. **Given** an authenticated user, **when** they POST `/tasks/:taskId/comments` with content ≤ 2000 chars, **then**