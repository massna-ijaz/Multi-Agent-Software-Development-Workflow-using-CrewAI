## 📄 Structured Specification  

Below is a complete, traceable specification derived from the brief “joi”.  All items are grouped, prioritized, and linked to acceptance criteria so that developers, testers, and stakeholders can see exactly what must be built and how success will be measured.

---

### 1️⃣ Prioritized Functional Features  

| # | Feature | Description | Priority | Acceptance Criteria (linked) |
|---|---------|-------------|----------|------------------------------|
| F‑01 | **User Registration & Login** | New users can create an account (email + password) and existing users can log in. Passwords are stored securely (bcrypt/argon2). | 🔴 Must | AC‑F01 |
| F‑02 | **OAuth Social Sign‑In** | Users may sign‑in with Google, Facebook, or GitHub. Account linking is supported. | 🟡 Should | AC‑F02 |
| F‑03 | **Profile Management** | Users can view and edit their profile (name, avatar, contact info). Changes are persisted immediately. | 🟡 Should | AC‑F03 |
| F‑04 | **Search & Filter** | A global search bar that filters “items” (see Data Entities) by name, tags, or date. Supports pagination. | 🟢 Nice | AC‑F04 |
| F‑05 | **Real‑time Notifications** | In‑app toast notifications for events (e.g., new message, friend request). Delivered via WebSocket/Server‑Sent Events. | 🟢 Nice | AC‑F05 |
| F‑06 | **Admin Dashboard** | Admins can view system metrics, manage users, and moderate content. Includes role‑based access control. | 🔴 Must | AC‑F06 |
| F‑07 | **Export / Import Data** | Users can export their data (CSV/JSON) and import it back. Validation is performed on import. | 🟡 Should | AC‑F07 |
| F‑08 | **Multi‑language UI** | UI strings are externalised; users can switch between at least English & Spanish. | 🟢 Nice | AC‑F08 |

> **How to read the table** – The **Priority** column uses the emoji legend you requested:  
> - 🔴 **Must** – non‑negotiable for MVP.  
> - 🟡 **Should** – important but can be deferred to a later sprint.  
> - 🟢 **Nice** – optional enhancements that add value.

---

### 2️⃣ Non‑Functional Requirements (NFRs)

| # | NFR | Description | Priority |
|---|-----|-------------|----------|
| N‑01 | **Security** | All passwords hashed with Argon2id; TLS 1.3 enforced; OWASP Top 10 mitigations. | 🔴 Must |
| N‑02 | **Performance** | 95 % of API calls must respond ≤ 300 ms under load of 500 concurrent users. | 🔴 Must |
| N‑03 | **Scalability** | System must scale horizontally; stateless app servers; DB sharding/partitioning ready for >10 M records. | 🟡 Should |
| N‑04 | **Availability** | 99.9 % uptime SLA; automatic fail‑over across two availability zones. | 🟡 Should |
| N‑05 | **Maintainability** | Code coverage ≥ 80 %; linting & formatting enforced; CI pipeline with automated tests. | 🔴 Must |
| N‑06 | **Accessibility** | WCAG 2.1 AA compliance for all UI components. | 🟡 Should |
| N‑07 | **Internationalisation** | All UI text externalised; locale files version‑controlled. | 🟢 Nice |
| N‑08 | **Data Privacy** | GDPR‑compliant: right to erasure, data export, consent logging. | 🔴 Must |
| N‑09 | **Logging & Monitoring** | Centralised structured logs (ELK/EFK); health checks; alerting on error‑rate > 1 %. | 🟡 Should |
| N‑10 | **Backup & Recovery** | Daily incremental backups; RPO ≤ 4 h, RTO ≤ 2 h. | 🟡 Should |

---

### 3️⃣ User Roles Table  

| Role | Description | Permissions (high‑level) |
|------|-------------|--------------------------|
| **Visitor** | Unauthenticated user browsing public pages. | View public content, access login/registration. |
| **Member** | Authenticated regular user. | F‑01, F‑02, F‑03, F‑04, F‑05, F‑07, F‑08; read own data; create/edit own items. |
| **Moderator** | Elevated member with content‑moderation rights. | All Member permissions + delete/flag inappropriate items, view moderation queue. |
| **Admin** | System administrator. | Full access: all functional features, admin dashboard (F‑06), user management, system settings, NFR‑related controls (e.g., backup). |

*Roles are enforced via RBAC middleware; each API endpoint declares required role(s).*

---

### 4️⃣ Data Entities  

| Entity | Key Attributes | Relationships | Notes |
|--------|----------------|---------------|-------|
| **User** | `id (UUID)`, `email`, `passwordHash`, `name`, `avatarUrl`, `locale`, `role`, `createdAt`, `updatedAt` | 1‑M **Item**, 1‑M **Notification**, M‑M **OAuthProvider** | Sensitive fields encrypted at rest. |
| **OAuthProvider** | `id`, `providerName`, `providerUserId`, `accessToken`, `refreshToken`, `expiresAt` | M‑1 **User** | Used for social sign‑in linking. |
| **Item** | `id (UUID)`, `ownerId (FK)`, `title`, `description`, `tags (array)`, `status`, `createdAt`, `updatedAt` | M‑1 **User**, 1‑M **Comment** | Core domain object searchable via F‑04. |
| **Comment** | `id`, `itemId (FK)`, `authorId (FK)`, `content`, `createdAt` | M‑1 **Item**, M‑1 **User** | Moderation applies. |
| **Notification** | `id`, `userId (FK)`, `type`, `payload (JSON)`, `isRead`, `createdAt` | M‑1 **User** | Delivered via WebSocket. |
| **SystemMetric** | `id`, `name`, `value`, `timestamp` | — | Populated for admin dashboard (F‑06). |
| **BackupRecord** | `id`, `filePath`, `size`, `createdAt`, `status` | — | Used by N‑10. |

*All tables include standard audit columns (`createdAt`, `updatedAt`).*

---

### 5️⃣ Acceptance Criteria  

#### AC‑F01 – User Registration & Login  
1. **Given** a visitor on the registration page, **when** they submit a valid email & password, **then** a new `User` record is created and a verification email is sent.  
2. **Given** a registered user, **when** they log in with correct credentials, **then** a JWT (or session cookie) is issued and the user is redirected to their dashboard.  
3. **Given** an invalid password, **when** login is attempted, **then** an error “Invalid credentials” is shown (no user enumeration).  

#### AC‑F02 – OAuth Social Sign‑In  
1. User can click a “Sign in with Google” button → OAuth flow completes → a `User` is created or linked.  
2. If the email returned by the provider already exists, the accounts are merged (same `User.id`).  
3. Failure in the OAuth exchange shows a friendly error and logs the incident.  

#### AC‑F03 – Profile Management  
1. Authenticated users can view a profile page pre‑populated with current data.  
2. Updating any field triggers a PATCH request; on success the UI reflects the change instantly.  
3. Avatar upload validates file type (png/jpg) and size ≤ 2 MB; stored in object storage with a generated URL.  

#### AC‑F04 – Search & Filter (Nice)  
1. Search bar accepts free‑text; results are returned within 200 ms for ≤ 10 k items.  
2. Filters: tag multi‑select, date range, status dropdown.  
3. Pagination controls (next/prev, page size) work and preserve current filters.  

#### AC‑F05 – Real‑time Notifications (Nice)  
1. When an event (e.g., new comment on a user’s item) occurs, a WebSocket message is pushed to the user’s client.  
2. The UI shows a toast with the message; clicking it navigates to the relevant page and marks the notification as read.  

#### AC‑F06 – Admin Dashboard (Must)  
1. Only users with role **Admin** can access `/admin`.  
2. Dashboard displays: active users count, error rate, recent backups, and a user‑management table (search, edit role, deactivate).  
3. All admin actions are logged with actor, timestamp, and payload.  

#### AC‑F07 – Export / Import Data (Should)  
1. Export button generates a downloadable CSV/JSON containing the user’s `Item` records.  
2. Import accepts a file, validates schema, and creates/updates items; on error, a detailed report is shown.  

#### AC‑F08 – Multi‑language UI (Nice)  
1. Language selector persists choice in user profile and a cookie.  
2. All static strings are pulled from locale JSON files; missing keys fall back to English.  

#### NFR Acceptance (selected)  

- **N‑01 Security** – Pen‑test report shows no critical/high OWASP findings.  
- **N‑02 Performance** –