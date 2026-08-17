## 🎯 Project Overview  
A **Spotify‑like Music‑Streaming backend** that supports:

* User & artist management  
* Catalog of tracks, albums, and artists  
* Playlist creation & manipulation  
* Secure audio‑streaming URLs (short‑lived)  
* Personalised recommendation engine (content‑based & collaborative)  

The specification below extracts **functional & non‑functional requirements**, **user roles**, **core data entities**, and **acceptance criteria**.  

---

## 1️⃣ Prioritized Functional Features  

| Priority | Feature | Short Description | Key Sub‑tasks / API End‑points |
|----------|---------|-------------------|--------------------------------|
| 🔴 **Must** | **User & Authentication Management** | Register, login, password reset, OAuth (Google/Apple), JWT‑based auth. | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/oauth`, `POST /auth/password-reset` |
| 🔴 **Must** | **Track / Album / Artist Catalog** | CRUD for tracks, albums, artists (admin only). Public read‑only endpoints for browsing/search. | `GET /tracks/:id`, `GET /albums/:id`, `GET /artists/:id`, `GET /search?q=`, `POST /admin/tracks` … |
| 🔴 **Must** | **Audio Streaming URL Generation** | Generate short‑lived, signed URLs (e.g., S3 presigned, CDN token) for playback. | `GET /tracks/:id/stream-url` (auth required) |
| 🔴 **Must** | **Playlist Management** | Users can create, edit, delete playlists; add/remove tracks; reorder; set public/private. | `POST /playlists`, `GET /playlists/:id`, `PUT /playlists/:id`, `DELETE /playlists/:id`, `POST /playlists/:id/tracks` |
| 🔴 **Must** | **Playback History & “Liked” Tracks** | Record each stream event; allow users to like/unlike tracks. | `POST /history`, `GET /users/:id/history`, `POST /tracks/:id/like` |
| 🟡 **Should** | **Recommendation Engine (Core)** | Provide “Recommended for you” and “Similar tracks” based on listening history, likes, and collaborative filtering. | `GET /recommendations/personal`, `GET /tracks/:id/similar` |
| 🟡 **Should** | **Search with Fuzzy & Faceted Filters** | Full‑text search on title/artist/album, filter by genre, release year, popularity. | `GET /search?q=&genre=&year=&popularity=` |
| 🟡 **Should** | **Social Features** | Follow artists, follow other users, view public playlists of followed users. | `POST /users/:id/follow`, `GET /users/:id/following`, `GET /users/:id/public-playlists` |
| 🟢 **Nice** | **Offline‑Download Token Service** | Generate time‑limited tokens that mobile clients can exchange for encrypted downloadable files. | `GET /tracks/:id/download-token` |
| 🟢 **Nice** | **Real‑time “Now Playing” Updates** | WebSocket / Server‑Sent Events broadcasting currently playing track for a user’s active sessions. | `WS /realtime/now-playing` |
| 🟢 **Nice** | **User‑Generated Radio / Auto‑mix** | Continuous streaming based on a seed track/playlist with dynamic track selection. | `GET /radio?seed=trackId` |
| 🟢 **Nice** | **Admin Dashboard APIs** | Bulk import of metadata, analytics endpoints, content moderation. | `POST /admin/import`, `GET /admin/analytics` |

---

## 2️⃣ Non‑Functional Requirements  

| Priority | Category | Requirement | Rationale / Acceptance Metric |
|----------|----------|-------------|--------------------------------|
| 🔴 | **Scalability** | System must handle **≥ 10 000 concurrent streaming sessions** and **≥ 1 M daily active users**. Horizontal scaling via stateless services & auto‑scaling groups. | Load‑test with 12 k concurrent streams, < 5 % error rate. |
| 🔴 | **Performance** | **Track‑stream URL generation** ≤ **50 ms** (95th percentile). **Playlist fetch** ≤ **100 ms**. | API latency measured in integration tests. |
| 🔴 | **Availability** | **99.9 % uptime** for core APIs (auth, catalog, streaming URL). | SLA monitoring with rolling 30‑day window. |
| 🔴 | **Security** | JWT signed with RSA‑2048, token expiry ≤ 15 min; HTTPS everywhere; OWASP Top 10 mitigations; **PCI‑DSS** not required (no payments). | Pen‑test pass, token validation tests. |
| 🔴 | **Data Consistency** | Strong consistency for user‑owned data (playlists, likes). Eventual consistency acceptable for analytics & recommendation caches. | Integration tests verify read‑after‑write for playlists. |
| 🟡 | **Observability** | Centralised logging (structured JSON), metrics (Prometheus), tracing (OpenTelemetry). Dashboards for latency, error rates, cache hit‑ratio. | Alerts fire on > 2 % error spikes. |
| 🟡 | **Maintainability** | Code coverage ≥ **80 %** unit tests, CI/CD pipeline with automated lint, security scan, and canary deployments. | CI badge passes on every PR. |
| 🟡 | **Compliance** | GDPR‑compliant user data deletion within **30 days** of request. | Data‑erasure test case. |
| 🟢 | **Internationalisation** | Support for **UTF‑8** metadata, locale‑aware sorting, and optional UI language tags. | Manual verification with non‑Latin scripts. |
| 🟢 | **Cost Efficiency** | Use CDN edge caching for streaming URLs; keep storage cost ≤ **$0.02/GB/month**. | Monthly cost report. |
| 🟢 | **Extensibility** | Plugin‑style architecture for recommendation algorithms (e.g., swap collaborative‑filtering module). | Ability to drop in a new algorithm without service restart. |

---

## 3️⃣ User Roles Table  

| Role | Description | Permissions (CRUD) | Typical API Access |
|------|-------------|--------------------|--------------------|
| **Guest** | Unauthenticated visitor | Read‑only catalog & search | `GET /tracks`, `GET /search` |
| **Registered User** | Standard listener | Create/Read/Update/Delete own playlists, like tracks, view/record history, generate streaming URLs | All **Must** user‑level endpoints, `GET /recommendations/personal` |
| **Artist** | Content owner | Read own catalog, upload new tracks/albums (via admin‑approved workflow), view analytics of own content | `POST /artist/tracks` (via admin), `GET /artist/:id/analytics` |
| **Admin** | System operator | Full CRUD on all entities, import/export, manage users, view all analytics, toggle feature flags | All endpoints, including `/admin/*` |
| **Moderator** (optional) | Content moderation | Read all, update status (e.g., flag/remove) of tracks/albums, view reports | `PATCH /moderation/tracks/:id` |

---

## 4️⃣ Core Data Entities (ER‑style)  

| Entity | Key Attributes | Relationships | Notes |
|--------|----------------|---------------|-------|
| **User** | `user_id (UUID)`, `email`, `hashed_password`, `display_name`, `profile_image_url`, `created_at`, `last_login_at`, `role` | 1‑M **Playlist**, 1‑M **History**, M‑M **LikedTrack**, M‑M **FollowArtist**, M‑M **FollowUser** | Soft‑delete flag for GDPR erasure. |
| **Artist** | `artist_id (UUID)`, `name`, `bio`, `profile_image_url`, `verified`, `created_at` | 1‑M **Album**, 1‑M **Track** (through Album) | May be linked to a **User** (owner). |
| **Album** | `album_id (UUID)`, `title`, `release_date`, `cover_image_url`, `artist_id`, `genre`, `total_tracks` | M‑1 **Artist**, 1‑M **Track** | |
| **Track** | `track_id (UUID)`, `title`, `duration_ms`, `audio_file_path`, `album_id`, `artist_id`, `genre`, `popularity_score`, `created_at` | M‑1 **Album**, M‑1 **Artist** | `audio_file_path` points to object storage (S3/GS). |
| **Playlist** | `playlist_id (UUID)`, `owner_user_id`, `name`, `description`, `is_public`, `created_at`, `updated_at` | M‑1 **User**, M‑M **PlaylistTrack** (ordered) | Ordering stored via `position` column. |
| **PlaylistTrack** | `playlist_id`, `track_id`, `position` | Composite PK (`playlist_id`, `position`) | Enables re‑ordering. |
| **HistoryEvent** | `event_id (UUID)`, `user_id`, `track_id`, `played_at`, `device_id`, `duration_ms` | M‑1 **User**, M‑1 **Track** | Used for recommendations & analytics. |
| **LikedTrack** | `user_id`, `track_id`, `liked_at` | Composite PK (`user_id`, `track_id`) | |
| **FollowArtist** | `user_id`, `artist_id`, `followed_at` | Composite PK | |
| **FollowUser** | `follower_id`, `followee_id`, `followed_at` | Composite PK | |
| **RecommendationCache** (optional) | `user_id`, `recommendation_type`, `track_ids