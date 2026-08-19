"""
pipeline_engine.py — 8-Agent Software Engineering Lifecycle Flow

Pipeline Integrity Guard:
  - If any step fails (LLM error, rate limit, exception), a `step_error` SSE event
    is emitted. The UI shows a red error card. Pipeline STOPS — no agent writes
    fallback code silently.

Workflow:
  Requirements
      │
      ▼
  [Agent 1: Requirement Extractor]
      │
      ▼
  [Agent 2: System Architect]
      │
      ▼
  [Agent 3: Developer]
      │
      ▼
  [Agent 4: QA Tester]
      │
   ┌──┴───────────────┬────────────────┐
   ▼                  ▼                ▼
[Agent 5: Security] [Agent 6: Perf] [Agent 7: Maint]
   │                  │                │
   └──┬───────────────┴────────────────┘
      ▼
  [Agent 8: Test Coverage]
      │
      ▼
  [Final Executive Report]
"""

import os
import json
import time
from typing import Generator
from pathlib import Path
import requests
from dotenv import load_dotenv

# Load .env variables immediately
load_dotenv()

# ─── Groq Multi-Key Pool ──────────────────────────────────────────────────────

def get_groq_keys() -> list[str]:
    load_dotenv()
    keys = []
    primary = os.getenv("GROQ_API_KEY", "").strip()
    if primary:
        keys.append(primary)
    for i in range(2, 11):
        k = os.getenv(f"GROQ_API_KEY_{i}", "").strip()
        if k and k not in keys:
            keys.append(k)
    return keys if keys else [
        "YOUR_GROQ_KEY",
        "YOUR_GROQ_KEY",
        "YOUR_GROQ_KEY",
        "YOUR_GROQ_KEY",
        "YOUR_GROQ_KEY"
    ]

_key_idx = 0

def get_next_key() -> str:
    global _key_idx
    keys = get_groq_keys()
    k = keys[_key_idx % len(keys)]
    _key_idx += 1
    return k


def call_groq_llm(system_prompt: str, user_prompt: str, max_tokens: int = 1800) -> tuple[str, str | None]:
    """
    Returns (output_text, error_message).
    If successful: (content, None)
    If all keys fail: ("", error_string)

    INTEGRITY GUARD: Never returns a fallback-generated placeholder.
    Caller must check error_message and emit step_error if not None.
    """
    model = os.getenv("GROQ_MODEL", "groq/openai/gpt-oss-120b").replace("groq/", "")
    keys = get_groq_keys()
    total_attempts = len(keys) * 2  # try each key twice with backoff
    last_error = "Unknown error"

    for attempt in range(total_attempts):
        api_key = get_next_key()
        try:
            r = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    "temperature": 0.1,
                    "max_tokens": max_tokens
                },
                timeout=45
            )
            data = r.json()

            if "choices" in data and len(data["choices"]) > 0:
                content = data["choices"][0]["message"]["content"]
                return content, None  # ✅ Success

            elif "error" in data:
                err_msg = data["error"].get("message", "Unknown API error")
                last_error = f"API Error: {err_msg}"
                if "rate_limit" in err_msg.lower() or "tokens" in err_msg.lower() or "too large" in err_msg.lower():
                    time.sleep(1.5)
                    continue  # Try next key
                # Non-rate-limit error — return immediately with error
                return "", f"LLM API Error: {err_msg}"

        except requests.exceptions.Timeout:
            last_error = f"Request timed out on attempt {attempt + 1}"
            time.sleep(1.0)
            continue
        except requests.exceptions.ConnectionError as e:
            last_error = f"Connection error: {str(e)}"
            time.sleep(1.0)
            continue
        except Exception as e:
            last_error = f"Unexpected error: {str(e)}"
            time.sleep(1.0)
            continue

    # All retries exhausted
    return "", f"All {len(keys)} API keys failed. Last error: {last_error}. Please retry in a few seconds."


# ─── Pipeline Integrity Helper ────────────────────────────────────────────────

def make_step_error_event(step: int, step_id: str, name: str, error_msg: str) -> str:
    """Emit a step_error SSE event. Frontend shows a red error card."""
    return f"data: {json.dumps({'event': 'step_error', 'step': step, 'id': step_id, 'name': name, 'error': error_msg})}\n\n"

def make_pipeline_failed_event(step: int, name: str, error_msg: str, elapsed: float) -> str:
    """Emit a pipeline_failed SSE event after a step error."""
    return f"data: {json.dumps({'event': 'pipeline_failed', 'failed_at_step': step, 'failed_agent': name, 'error': error_msg, 'elapsed_seconds': round(elapsed, 1)})}\n\n"


# ─── 8 Specialized Pipeline Steps ─────────────────────────────────────────────

def stream_pipeline_execution(user_input: str) -> Generator[str, None, None]:
    """
    Executes the exact 8-agent DAG:
    1 -> 2 -> 3 -> 4 -> (5, 6, 7) -> 8 -> Final Report

    Pipeline Integrity: if any step fails, pipeline STOPS and emits step_error.
    No fallback code is ever generated silently.
    """
    start_time = time.time()
    outputs: dict[str, str] = {}

    yield f"data: {json.dumps({'event': 'pipeline_start', 'total_steps': 8, 'input': user_input})}\n\n"

    # =========================================================================
    # STEP 1: Agent 1 — Requirement Extractor
    # =========================================================================
    yield f"data: {json.dumps({'event': 'step_start', 'step': 1, 'id': 'features', 'name': 'Requirement Extractor', 'role': 'Agent 1: Requirements Engineer', 'icon': '📋'})}\n\n"
    sys_1 = "You are Agent 1: Senior Requirements Engineer. Extract all functional & non-functional requirements, user roles, data entities, and acceptance criteria. Priority emojis: 🔴 Must, 🟡 Should, 🟢 Nice."
    prompt_1 = f"Extract a structured specification from these project requirements:\n\n{user_input}\n\nInclude: Prioritized Functional Features, Non-Functional Requirements, User Roles Table, Data Entities, and Acceptance Criteria."
    out_1, err_1 = call_groq_llm(sys_1, prompt_1, max_tokens=2200)
    if err_1:
        yield make_step_error_event(1, "features", "Requirement Extractor", err_1)
        yield make_pipeline_failed_event(1, "Requirement Extractor", err_1, time.time() - start_time)
        return
    outputs["features"] = out_1
    yield f"data: {json.dumps({'event': 'step_complete', 'step': 1, 'id': 'features', 'output': out_1})}\n\n"

    # =========================================================================
    # STEP 2: Agent 2 — System Architect (receives Agent 1)
    # =========================================================================
    yield f"data: {json.dumps({'event': 'step_start', 'step': 2, 'id': 'architecture', 'name': 'System Architect', 'role': 'Agent 2: Principal Architect', 'icon': '🏛️'})}\n\n"
    sys_2 = "You are Agent 2: Principal Software Architect. Design a production-ready system architecture with tech stack (FastAPI, PostgreSQL, Redis, Docker), ASCII architecture diagram, data models, and RESTful API endpoints."
    prompt_2 = f"Design the system architecture based on these extracted requirements:\n\n{out_1[:3000]}\n\nInclude: Tech Stack table, ASCII Component Diagram, Database Schema, and REST API Endpoints."
    out_2, err_2 = call_groq_llm(sys_2, prompt_2, max_tokens=2200)
    if err_2:
        yield make_step_error_event(2, "architecture", "System Architect", err_2)
        yield make_pipeline_failed_event(2, "System Architect", err_2, time.time() - start_time)
        return
    outputs["architecture"] = out_2
    yield f"data: {json.dumps({'event': 'step_complete', 'step': 2, 'id': 'architecture', 'output': out_2})}\n\n"

    # =========================================================================
    # STEP 3: Agent 3 — Developer (receives Agent 2)
    # =========================================================================
    yield f"data: {json.dumps({'event': 'step_start', 'step': 3, 'id': 'implementation', 'name': 'Developer', 'role': 'Agent 3: Senior Python Developer', 'icon': '💻'})}\n\n"
    sys_3 = "You are Agent 3: Senior Developer. Write production-ready Python backend code based on the architecture. Provide code for config/settings.py, models/database.py, models/schemas.py (SQLAlchemy ORM), schemas/pydantic_models.py, and api routes."
    prompt_3 = f"Write the Python implementation code for this architecture:\n\n{out_2[:3000]}\n\nUse # filename headers for settings, database, ORM models, Pydantic schemas, and API routers."
    out_3, err_3 = call_groq_llm(sys_3, prompt_3, max_tokens=2500)
    if err_3:
        yield make_step_error_event(3, "implementation", "Developer", err_3)
        yield make_pipeline_failed_event(3, "Developer", err_3, time.time() - start_time)
        return
    outputs["implementation"] = out_3
    yield f"data: {json.dumps({'event': 'step_complete', 'step': 3, 'id': 'implementation', 'output': out_3})}\n\n"

    # =========================================================================
    # STEP 4: Agent 4 — QA Tester (receives Agent 3)
    # =========================================================================
    yield f"data: {json.dumps({'event': 'step_start', 'step': 4, 'id': 'qa_tester', 'name': 'QA Tester', 'role': 'Agent 4: QA Engineer', 'icon': '🧪'})}\n\n"
    sys_4 = "You are Agent 4: QA Tester. Write pytest unit & integration test suites, edge case scenarios, and a ranked bug report for the codebase."
    prompt_4 = f"Perform QA testing on this codebase:\n\n{out_3[:3000]}\n\nProvide: Pytest test suite, integration scenarios, edge cases, and ranked bug report."
    out_4, err_4 = call_groq_llm(sys_4, prompt_4, max_tokens=2200)
    if err_4:
        yield make_step_error_event(4, "qa_tester", "QA Tester", err_4)
        yield make_pipeline_failed_event(4, "QA Tester", err_4, time.time() - start_time)
        return
    outputs["qa_tester"] = out_4
    yield f"data: {json.dumps({'event': 'step_complete', 'step': 4, 'id': 'qa_tester', 'output': out_4})}\n\n"

    # =========================================================================
    # PARALLEL TRIO: Agent 5 (Security) + Agent 6 (Performance) + Agent 7 (Maintainability)
    # Each gets Agent 3's output. All run sequentially here (SSE stream can't truly parallel).
    # If any fails, pipeline stops immediately.
    # =========================================================================

    # Agent 5: Security Reviewer
    yield f"data: {json.dumps({'event': 'step_start', 'step': 5, 'id': 'security', 'name': 'Security Reviewer', 'role': 'Agent 5: AppSec Penetration Tester', 'icon': '🛡️'})}\n\n"
    sys_5 = "You are Agent 5: Security Reviewer. Audit the codebase for OWASP Top 10, CWE mappings, SQL injection, JWT flaws, IDOR, and hardcoded secrets. Provide secure remediation code."
    prompt_5 = f"Audit this code for security vulnerabilities:\n\n{out_3[:3000]}\n\nInclude OWASP Top 10 table, CWE numbers, and secure replacement code."
    out_5, err_5 = call_groq_llm(sys_5, prompt_5, max_tokens=2200)
    if err_5:
        yield make_step_error_event(5, "security", "Security Reviewer", err_5)
        yield make_pipeline_failed_event(5, "Security Reviewer", err_5, time.time() - start_time)
        return
    outputs["security"] = out_5
    yield f"data: {json.dumps({'event': 'step_complete', 'step': 5, 'id': 'security', 'output': out_5})}\n\n"

    # Agent 6: Performance Reviewer
    yield f"data: {json.dumps({'event': 'step_start', 'step': 6, 'id': 'performance', 'name': 'Performance Reviewer', 'role': 'Agent 6: Performance Engineer', 'icon': '⚡'})}\n\n"
    sys_6 = "You are Agent 6: Performance Reviewer. Analyze the code for algorithmic bottlenecks, N+1 queries, missing DB indexes, and async optimizations."
    prompt_6 = f"Analyze this code for performance bottlenecks:\n\n{out_3[:3000]}\n\nProvide N+1 query analysis, complexity review, and optimized code."
    out_6, err_6 = call_groq_llm(sys_6, prompt_6, max_tokens=2200)
    if err_6:
        yield make_step_error_event(6, "performance", "Performance Reviewer", err_6)
        yield make_pipeline_failed_event(6, "Performance Reviewer", err_6, time.time() - start_time)
        return
    outputs["performance"] = out_6
    yield f"data: {json.dumps({'event': 'step_complete', 'step': 6, 'id': 'performance', 'output': out_6})}\n\n"

    # Agent 7: Maintainability Reviewer
    yield f"data: {json.dumps({'event': 'step_start', 'step': 7, 'id': 'maintainability', 'name': 'Maintainability Reviewer', 'role': 'Agent 7: Clean Code Advocate', 'icon': '🧹'})}\n\n"
    sys_7 = "You are Agent 7: Maintainability Reviewer. Review code for SOLID principles, module decoupling, DRY violations, and clean code refactoring."
    prompt_7 = f"Review this code for maintainability and SOLID compliance:\n\n{out_3[:3000]}\n\nProvide SOLID evaluation, code smell analysis, and clean refactorings."
    out_7, err_7 = call_groq_llm(sys_7, prompt_7, max_tokens=2200)
    if err_7:
        yield make_step_error_event(7, "maintainability", "Maintainability Reviewer", err_7)
        yield make_pipeline_failed_event(7, "Maintainability Reviewer", err_7, time.time() - start_time)
        return
    outputs["maintainability"] = out_7
    yield f"data: {json.dumps({'event': 'step_complete', 'step': 7, 'id': 'maintainability', 'output': out_7})}\n\n"

    # =========================================================================
    # STEP 8: Agent 8 — Test Coverage Reviewer (converges 3, 4, 5, 6, 7)
    # =========================================================================
    yield f"data: {json.dumps({'event': 'step_start', 'step': 8, 'id': 'test_coverage', 'name': 'Test Coverage Reviewer', 'role': 'Agent 8: Test Coverage Architect', 'icon': '🎯'})}\n\n"
    sys_8 = (
        "You are Agent 8: Test Coverage Reviewer. You synthesize the findings from Developer (Agent 3), QA Tester (Agent 4), "
        "Security (Agent 5), Performance (Agent 6), and Maintainability (Agent 7). "
        "Provide a comprehensive Test Coverage Gap Matrix, identify what is untested/untestable, and provide refactorings to achieve 100% critical coverage."
    )
    prompt_8 = (
        f"Perform an exhaustive Test Coverage Gap Analysis based on the code and audits:\n\n"
        f"Implementation snippet:\n{out_3[:1500]}\n\n"
        f"QA findings snippet:\n{out_4[:800]}\n\n"
        f"Security findings snippet:\n{out_5[:600]}\n\n"
        f"Provide: Coverage Gap Table, Testability Refactoring, Pytest setup guide, and Priority Testing Checklist."
    )
    out_8, err_8 = call_groq_llm(sys_8, prompt_8, max_tokens=2200)
    if err_8:
        yield make_step_error_event(8, "test_coverage", "Test Coverage Reviewer", err_8)
        yield make_pipeline_failed_event(8, "Test Coverage Reviewer", err_8, time.time() - start_time)
        return
    outputs["test_coverage"] = out_8
    yield f"data: {json.dumps({'event': 'step_complete', 'step': 8, 'id': 'test_coverage', 'output': out_8})}\n\n"

    # =========================================================================
    # PIPELINE COMPLETE — Save all outputs to disk
    # =========================================================================
    elapsed = round(time.time() - start_time, 1)

    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)
    file_map = {
        "features":        "features.md",
        "architecture":    "architecture.md",
        "implementation":  "implementation.md",
        "qa_tester":       "qa_report.md",
        "security":        "security_review.md",
        "performance":     "performance_review.md",
        "maintainability": "maintainability_review.md",
        "test_coverage":   "test_coverage_review.md"
    }
    for k, v in outputs.items():
        if k in file_map:
            (out_dir / file_map[k]).write_text(v, encoding="utf-8")

    yield f"data: {json.dumps({'event': 'pipeline_complete', 'elapsed_seconds': elapsed, 'outputs': list(outputs.keys())})}\n\n"
