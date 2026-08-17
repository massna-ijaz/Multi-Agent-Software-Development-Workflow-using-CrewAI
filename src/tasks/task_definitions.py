"""
Task Definitions — Compact Edition

Concise task descriptions to stay within Groq free-tier token limits.
Each task references its predecessor via context= (CrewAI handles passing output).
"""

from crewai import Task, Agent


class TaskFactory:
    """
    Factory that creates all 8 pipeline tasks with compact descriptions.

    Pipeline flow:
        Task 1 → Task 2 (context: T1) → Task 3 (context: T2)
        → Task 4 (context: T3) → Tasks 5-8 in parallel (context: T3)
    """

    @staticmethod
    def create_feature_extraction_task(agent: Agent, requirements: str) -> Task:
        """Task 1: Extract structured features from the requirements doc."""
        return Task(
            description=f"""Read this requirements document and extract all features:

---
{requirements}
---

Produce a structured Markdown document with these 8 sections:
1. Core Functional Features (numbered, with priority: Must/Should/Nice)
2. Non-Functional Requirements
3. User Roles & Permissions
4. Data Entities (key fields only)
5. External Integrations
6. Constraints & Assumptions
7. Acceptance Criteria (one per major feature)
8. Out of Scope

Be concise but complete. No padding.""",
            expected_output="""Structured Markdown with all 8 sections.
Each feature: title + 1 sentence description + priority emoji (🔴/🟡/🟢).
Minimum 10 features extracted.""",
            agent=agent,
            output_file="outputs/features.md",
        )

    @staticmethod
    def create_architecture_task(agent: Agent, feature_task: Task) -> Task:
        """Task 2: Design system architecture from extracted features."""
        return Task(
            description="""Using the feature list from your context, design a complete system architecture.

Cover these 9 sections concisely:
1. Tech Stack — framework, DB, auth, storage, hosting (with 1-line justification each)
2. System Components — each module and its single responsibility
3. Architecture Diagram — ASCII showing component connections
4. Data Models — entities, fields, relationships, indexes
5. API Design — key endpoints: METHOD /path → description + shapes
6. Auth & Authorization — token strategy + RBAC
7. Error Handling — global handler + error format
8. Deployment — Docker strategy + env vars
9. Key Decisions — 3 major choices with Decision/Why/Tradeoffs

Make firm, opinionated choices.""",
            expected_output="""Architecture Markdown covering all 9 sections.
Includes: ASCII diagram, data model table, at least 8 API endpoints,
auth flow description. Detailed enough to start coding immediately.""",
            agent=agent,
            context=[feature_task],
            output_file="outputs/architecture.md",
        )

    @staticmethod
    def create_implementation_task(agent: Agent, architecture_task: Task) -> Task:
        """Task 3: Write implementation code based on the architecture."""
        return Task(
            description="""Using the architecture document from your context, write production-quality Python code.

Generate these 10 files (each as a fenced code block with `# filename: path` header):

1. config/settings.py — Pydantic BaseSettings from env vars
2. models/database.py — SQLAlchemy engine, session, Base
3. models/schemas.py — All ORM models (User, Project, Task, Comment, etc.)
4. schemas/pydantic_models.py — Request/response Pydantic models
5. services/auth_service.py — JWT, password hashing, login
6. services/task_service.py — Task CRUD business logic
7. api/routes/auth.py — /auth/register, /auth/login, /auth/refresh
8. api/routes/tasks.py — Task CRUD endpoints
9. api/middleware.py — JWT auth middleware
10. main.py — FastAPI app factory + router registration

Rules: Real Python code only. Correct imports. Inline comments on non-obvious lines.
Handle edge cases and errors.""",
            expected_output="""10 Python files in Markdown code blocks.
Each block starts with `# filename: path/to/file.py`.
All code is syntactically correct and import paths are consistent.""",
            agent=agent,
            context=[architecture_task],
            output_file="outputs/implementation.md",
        )

    @staticmethod
    def create_qa_task(agent: Agent, implementation_task: Task) -> Task:
        """Task 4: QA testing of the implementation."""
        return Task(
            description="""Review the implementation from your context and produce a QA report.

Include:
1. Test Plan — scope, levels (unit/integration/e2e)
2. Unit Tests — actual pytest code for: auth, task CRUD, validation, permissions
3. Integration Scenarios — full user flows (register→project→task→done)
4. Edge Cases — empty input, max limits, expired tokens, concurrent updates
5. Negative Tests — injection, unauthorized access, malformed data
6. Bug Report — issues found (ID, Severity, Location, Steps, Fix suggestion)
7. Sign-off Checklist — what must pass before release""",
            expected_output="""QA report with actual pytest snippets (not pseudocode).
Numbered bug list with severities (Critical/High/Medium/Low).
At least 15 test cases total. Production sign-off checklist.""",
            agent=agent,
            context=[implementation_task],
            output_file="outputs/qa_report.md",
        )

    @staticmethod
    def create_security_review_task(agent: Agent, implementation_task: Task) -> Task:
        """Task 5: Security audit (parallel review)."""
        return Task(
            description="""Audit the implementation from your context for security vulnerabilities.

Check systematically for:
- Injection: SQL, NoSQL, command, SSTI
- Auth flaws: weak sessions, no rate limiting, JWT issues (alg:none, weak secret)
- Authorization: missing checks, IDOR, privilege escalation
- Secrets: hardcoded keys, tokens, passwords in code
- Unsafe deserialization: pickle, eval(), exec() on user input
- Input validation: missing or bypassable validation
- OWASP Top 10: go through each category

For each finding: Severity (Critical/High/Medium/Low) | CWE | Location | Fix""",
            expected_output="""Security report with executive summary, findings table, and
per-finding sections showing vulnerable code + fixed code.
At least 5 findings. Remediation priority list.""",
            agent=agent,
            context=[implementation_task],
            output_file="outputs/security_review.md",
        )

    @staticmethod
    def create_performance_review_task(agent: Agent, implementation_task: Task) -> Task:
        """Task 6: Performance review (parallel review)."""
        return Task(
            description="""Analyze the implementation from your context for performance issues.

Check for:
- Algorithm complexity: O(n²) or worse nested loops
- N+1 queries: DB calls inside loops, ORM lazy loading in list endpoints
- Hot-path allocations: unnecessary objects in tight loops
- Missing indexes: WHERE/ORDER BY columns without indexes
- Sync blocking: I/O calls that should be async
- Missing caching: repeated expensive queries
- Unbounded results: endpoints missing pagination
- Connection pool issues: new DB conn per request

For each finding: Impact (High/Medium/Low) | Location | Problem code | Optimized code""",
            expected_output="""Performance report with severity-ranked findings.
Each finding shows problem code AND the optimized version.
Includes prioritized optimization roadmap.""",
            agent=agent,
            context=[implementation_task],
            output_file="outputs/performance_review.md",
        )

    @staticmethod
    def create_maintainability_review_task(agent: Agent, implementation_task: Task) -> Task:
        """Task 7: Maintainability / code quality review (parallel review)."""
        return Task(
            description="""Review the implementation from your context for long-term maintainability.

Evaluate:
- Naming: unclear variables/functions/classes, cryptic abbreviations
- SRP violations: functions doing multiple things, god classes
- Coupling: modules too tightly dependent, circular imports
- Dead code: unused functions, over-engineered abstractions
- DRY violations: copy-pasted blocks that should be extracted
- Complexity: functions >30 lines, high cyclomatic complexity
- Documentation: missing docstrings, misleading comments
- SOLID violations: identify which principles are broken and where

For each finding: Principle | Severity | Location | Refactored version""",
            expected_output="""Maintainability report with:
- Code quality score (1-10) with justification
- Findings with before/after code examples
- Technical debt backlog ranked by impact""",
            agent=agent,
            context=[implementation_task],
            output_file="outputs/maintainability_review.md",
        )

    @staticmethod
    def create_test_coverage_review_task(agent: Agent, implementation_task: Task) -> Task:
        """Task 8: Test coverage gap analysis (parallel review)."""
        return Task(
            description="""Analyze the implementation from your context for test coverage gaps.

Identify:
1. Untested code: functions/branches with no test coverage
2. Untestable code: tight coupling, global state, no DI, hidden external calls
3. Missing test types: unit/integration/contract/e2e gaps
4. Coverage hotspots: critical business logic with zero tests
5. Refactoring for testability: show how to make untestable code testable
6. Test infrastructure needed: pytest setup, fixtures, factories, mocks
7. Coverage targets: realistic % per module (auth needs 100%, glue code 70%)
8. Test priority list: what to test first for max risk reduction""",
            expected_output="""Coverage analysis with:
- Gap table: File | Tested | Not Tested | Testability (Easy/Hard/Impossible)
- Refactored code examples making untestable code testable
- pytest setup guide with fixtures
- Test writing priority list (numbered, with rationale)""",
            agent=agent,
            context=[implementation_task],
            output_file="outputs/test_coverage_review.md",
        )
