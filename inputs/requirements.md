# Sample Requirements Document
# Edit this file with your own requirements before running the system

# 📄 Requirements Document: Task Management API

## Project Overview

Build a **RESTful Task Management API** that allows teams to create, assign,
and track tasks across projects. The system should support multiple users,
projects, and real-time status updates.

---

## Stakeholders

- **Product Owner**: Engineering Manager
- **End Users**: Software development teams (5–500 members)
- **Admins**: IT department

---

## Functional Requirements

### User Management
- Users can register with email and password
- Users can log in and receive a JWT token
- Users can update their profile (name, avatar, timezone)
- Admins can deactivate user accounts

### Project Management
- Users can create projects with a name, description, and deadline
- Projects have members (users can be invited by email)
- Project owners can assign roles: Admin, Member, Viewer
- Projects can be archived (not deleted) by owners

### Task Management
- Members can create tasks within a project
- Tasks have: title, description, status, priority, due date, assignee
- Task statuses: Backlog → In Progress → In Review → Done → Cancelled
- Tasks can have subtasks (one level deep only)
- Tasks can have file attachments (max 10MB each, max 5 per task)
- Tasks can have comments (text only)

### Notifications
- Users receive email notifications when assigned a task
- Users receive in-app notifications for task status changes
- Notification preferences can be configured per user

### Search & Filtering
- Tasks can be searched by title/description (full-text search)
- Tasks can be filtered by: status, priority, assignee, due date range
- Projects can be filtered by: name, status (active/archived)

---

## Non-Functional Requirements

- **Performance**: API responses under 200ms for 95th percentile
- **Scalability**: Support 10,000 concurrent users
- **Availability**: 99.9% uptime
- **Security**: OWASP Top 10 compliance
- **Data Retention**: Task history kept for 2 years

---

## Technical Constraints

- Backend: Python (FastAPI or Flask)
- Database: PostgreSQL
- Authentication: JWT tokens, 24-hour expiry
- File Storage: AWS S3 or compatible
- Deployment: Docker containers
- No microservices — monolithic for now

---

## Out of Scope (v1.0)

- Mobile apps
- Time tracking
- Gantt charts
- Billing / subscriptions
- SSO / OAuth login
