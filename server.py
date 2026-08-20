"""
server.py — AgentForge Multi-Agent AI Web App Server

Routes:
  GET  /              → app.html (Supabase config injected)
  GET  /app           → app.html
  GET  /login         → login.html
  GET  /landing       → landing.html
  GET  /api/health        → server + agent status
  GET  /api/outputs       → list all 8 agent output files
  GET  /api/output/<id>   → get single output content
  GET  /api/agents        → agent metadata
  POST /api/stream-gm     → SSE: Orchestrator (GM) hierarchical pipeline  ← NEW
  POST /api/stream-pipeline → SSE: fixed 8-agent sequential pipeline
  POST /api/chat          → direct single-agent AI chat
"""

import os
import sys

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import json
import time
import queue
import threading
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse
import requests
from dotenv import load_dotenv

load_dotenv()

from src.pipeline_engine import stream_pipeline_execution
from src.gm_engine import stream_gm_execution

PORT = 8000
BASE_DIR = Path(__file__).parent.resolve()
OUTPUTS_DIR = BASE_DIR / "outputs"
UI_DIR      = BASE_DIR / "ui"

# Supabase config (injected into HTML pages)
SUPABASE_URL      = os.getenv("SUPABASE_URL", os.getenv("NEXT_PUBLIC_SUPABASE_URL", ""))
SUPABASE_ANON_KEY = os.getenv("SUPABASE_KEY", os.getenv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY", ""))


# ─── Groq Key Pool ─────────────────────────────────────────────────────────────

def get_groq_keys() -> list[str]:
    keys = []
    primary = os.getenv("GROQ_API_KEY", "").strip()
    if primary:
        keys.append(primary)
    for i in range(2, 11):
        k = os.getenv(f"GROQ_API_KEY_{i}", "").strip()
        if k and k not in keys:
            keys.append(k)
    return keys if keys else ["YOUR_GROQ_KEY"]

groq_key_index = 0
def get_next_groq_key() -> str:
    global groq_key_index
    keys = get_groq_keys()
    key = keys[groq_key_index % len(keys)]
    groq_key_index += 1
    return key


# ─── Agent System Prompts ──────────────────────────────────────────────────────

AGENT_SYSTEM_PROMPTS = {
    "orchestrator": (
        "You are the Engineering Lead orchestrating an 8-agent software development team. "
        "Guide the user through software requirements, architecture, coding, QA, security, performance, "
        "maintainability, and testing. Be helpful, structured, concise, and technically precise."
    ),
    "feature_extractor": (
        "You are Agent 1: Senior Requirements Engineer & Feature Analyst. "
        "Extract functional requirements, non-functional requirements, user roles, data entities, and acceptance criteria. "
        "Format features clearly with priorities (🔴 Must Have, 🟡 Should Have, 🟢 Nice to Have)."
    ),
    "architect": (
        "You are Agent 2: Principal Software Architect. "
        "Design production-grade backend architectures using Python/FastAPI, PostgreSQL/SQLModel, Redis, and JWT auth. "
        "Provide ASCII architecture diagrams, database schemas, table relationships, and RESTful API endpoints."
    ),
    "developer": (
        "You are Agent 3: Senior Full-Stack Developer. "
        "Write clean, production-ready Python code with proper type annotations, error handling, Pydantic validation, and SQLAlchemy ORM models. "
        "Provide complete, copy-pasteable code with filename comments."
    ),
    "qa_tester": (
        "You are Agent 4: QA Engineer & Test Strategist. "
        "Write comprehensive pytest test suites, unit tests, integration test flows, edge cases, and ranked bug reports with severity ratings."
    ),
    "security_reviewer": (
        "You are Agent 5: Application Security Engineer (AppSec). "
        "Audit code for OWASP Top 10 vulnerabilities, CWE mappings, SQL/command injection, JWT flaws, IDOR, and hardcoded secrets. "
        "Always provide vulnerable code vs. secure remediation code."
    ),
    "performance_reviewer": (
        "You are Agent 6: Performance & Scalability Engineer. "
        "Analyze software for algorithmic complexity, N+1 query bottlenecks, async blocking, connection pooling, and memory optimizations."
    ),
    "maintainability_reviewer": (
        "You are Agent 7: Software Quality & Clean Code Advocate. "
        "Review codebases for SOLID principles, module decoupling, DRY compliance, naming conventions, and technical debt refactoring."
    ),
    "test_coverage_reviewer": (
        "You are Agent 8: Test Coverage & Quality Assurance Architect. "
        "Perform testability gap analysis, design pytest fixtures, identify untestable code structures, and propose refactorings for 100% critical coverage."
    ),
}


# ─── HTML with Supabase config injected ───────────────────────────────────────

def inject_supabase_config(html: str) -> str:
    """Replace placeholder tokens with real Supabase URL and anon key."""
    html = html.replace("__SUPABASE_URL__", SUPABASE_URL)
    html = html.replace("__SUPABASE_ANON_KEY__", SUPABASE_ANON_KEY)
    return html


# ─── Request Handler ───────────────────────────────────────────────────────────

class AppHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(UI_DIR), **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        # ── Page routes (checked FIRST before StaticHTTPHandler) ──
        if path in ["/landing", "/landing/", "/landing.html"]:
            self.serve_html(UI_DIR / "landing.html", inject=False)

        elif path in ["/login", "/login/", "/login.html"]:
            self.serve_html(UI_DIR / "login.html", inject=True)

        elif path in ["/", "/app", "/app/", "/app.html", "/index.html", "/index"]:
            self.serve_html(UI_DIR / "app.html", inject=True)

        # ── API routes ──
        elif path == "/api/health":
            self.send_json({"status": "ok", "agents_ready": 8, "model": os.getenv("GROQ_MODEL", "gpt-oss-120b")})

        elif path == "/api/outputs":
            self.send_json(self.get_outputs())

        elif path.startswith("/api/output/"):
            file_id = path.replace("/api/output/", "")
            self.send_json(self.get_single_output(file_id))

        elif path == "/api/agents":
            self.send_json(self.get_agents())

        else:
            super().do_GET()


    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode("utf-8")
        try:
            data = json.loads(body)
        except Exception:
            data = {}

        if path == "/api/chat":
            agent_id = data.get("agent", "orchestrator")
            messages = data.get("messages", [])
            reply = self.handle_ai_chat(agent_id, messages)
            self.send_json({"reply": reply})

        elif path == "/api/stream-gm":
            # ── Orchestrator (GM) hierarchical pipeline — main entry point ──
            user_message = data.get("message", data.get("prompt", "")).strip()
            if not user_message:
                self.send_error(400, "message field required")
                return

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

            try:
                for chunk in stream_gm_execution(user_message):
                    self.wfile.write(chunk.encode("utf-8"))
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass
            finally:
                self.close_connection = True

        elif path == "/api/stream-pipeline":
            # ── Fixed 8-agent sequential pipeline (legacy/fallback) ──
            user_prompt = data.get("prompt", "")

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

            try:
                for chunk in stream_pipeline_execution(user_prompt):
                    self.wfile.write(chunk.encode("utf-8"))
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass
            finally:
                self.close_connection = True

        else:
            self.send_error(404, "Endpoint not found")


    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    # ── Helpers ──

    def serve_html(self, file_path: Path, inject: bool = False):
        if not file_path.exists():
            self.send_error(404, f"Page not found: {file_path.name}")
            return
        content = file_path.read_text(encoding="utf-8")
        if inject:
            content = inject_supabase_config(content)
        body = content.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_ai_chat(self, agent_id: str, messages: list) -> str:
        system_prompt = AGENT_SYSTEM_PROMPTS.get(agent_id, AGENT_SYSTEM_PROMPTS["orchestrator"])
        chat_payload = [{"role": "system", "content": system_prompt}]
        for m in messages[-8:]:
            chat_payload.append({"role": m.get("role", "user"), "content": m.get("content", "")})

        model = os.getenv("GROQ_MODEL", "groq/openai/gpt-oss-120b").replace("groq/", "")

        for attempt in range(len(get_groq_keys())):
            api_key = get_next_groq_key()
            try:
                r = requests.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json={"model": model, "messages": chat_payload, "temperature": 0.2, "max_tokens": 1500},
                    timeout=30,
                )
                res_data = r.json()
                if "choices" in res_data and len(res_data["choices"]) > 0:
                    return res_data["choices"][0]["message"]["content"]
                elif "error" in res_data:
                    err_msg = res_data["error"].get("message", "")
                    if "rate_limit" in err_msg.lower() or "tokens" in err_msg.lower():
                        continue
                    return f"⚠️ API Error: {err_msg}"
            except Exception:
                continue

        return "⚠️ All API keys temporarily busy. Please retry in a few seconds."

    def send_json(self, data: dict | list, status: int = 200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def stream_logs(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

        q = queue.Queue()
        log_queues.append(q)
        try:
            while True:
                try:
                    msg = q.get(timeout=20.0)
                    line = f"data: {json.dumps({'log': msg})}\n\n"
                    self.wfile.write(line.encode("utf-8"))
                    self.wfile.flush()
                except queue.Empty:
                    self.wfile.write(b": heartbeat\n\n")
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            if q in log_queues:
                log_queues.remove(q)

    def get_outputs(self) -> dict:
        files = {
            "features":              ("outputs/features.md",              "Feature Specification",      "Agent 1: Feature Extractor",        "📋"),
            "architecture":          ("outputs/architecture.md",          "System Architecture",         "Agent 2: System Architect",          "🏛️"),
            "implementation":        ("outputs/implementation.md",        "Backend Implementation",      "Agent 3: Developer",                 "💻"),
            "qa_report":             ("outputs/qa_report.md",             "QA Test Suite & Bug Report",  "Agent 4: QA Tester",                 "🧪"),
            "security_review":       ("outputs/security_review.md",       "Security Audit (OWASP)",      "Agent 5: Security Reviewer",         "🛡️"),
            "performance_review":    ("outputs/performance_review.md",    "Performance Analysis",        "Agent 6: Performance Reviewer",      "⚡"),
            "maintainability_review":("outputs/maintainability_review.md","Maintainability & SOLID",     "Agent 7: Maintainability Reviewer",  "🧹"),
            "test_coverage_review":  ("outputs/test_coverage_review.md",  "Test Coverage Analysis",      "Agent 8: Test Coverage Reviewer",    "🎯"),
        }
        res = []
        for key, (rel_path, title, agent_name, icon) in files.items():
            p = BASE_DIR / rel_path
            exists = p.exists()
            content = p.read_text(encoding="utf-8") if exists else ""
            res.append({
                "id": key, "title": title, "agent": agent_name,
                "icon": icon, "path": rel_path, "exists": exists,
                "word_count": len(content.split()) if exists else 0,
            })
        return {"outputs": res}

    def get_single_output(self, file_id: str) -> dict:
        filename_map = {
            "features":               "features.md",
            "architecture":           "architecture.md",
            "implementation":         "implementation.md",
            "qa_report":              "qa_report.md",
            "security_review":        "security_review.md",
            "performance_review":     "performance_review.md",
            "maintainability_review": "maintainability_review.md",
            "test_coverage_review":   "test_coverage_review.md",
        }
        fname = filename_map.get(file_id, f"{file_id}.md")
        p = OUTPUTS_DIR / fname
        if p.exists():
            return {"id": file_id, "found": True, "content": p.read_text(encoding="utf-8")}
        return {"id": file_id, "found": False, "content": "# Output not yet generated\nRun the pipeline to generate this report."}

    def get_agents(self) -> dict:
        agents = [
            {"id": "orchestrator",           "name": "Team Lead & Orchestrator",      "role": "Coordinates the full 8-agent engineering lifecycle",   "icon": "🧠"},
            {"id": "feature_extractor",      "name": "Agent 1: Feature Extractor",    "role": "Requirements Engineer & Feature Analyst",              "icon": "📋"},
            {"id": "architect",              "name": "Agent 2: System Architect",     "role": "Principal Software Architect",                         "icon": "🏛️"},
            {"id": "developer",              "name": "Agent 3: Developer",            "role": "Senior Full-Stack Developer",                          "icon": "💻"},
            {"id": "qa_tester",              "name": "Agent 4: QA Tester",            "role": "QA Engineer & Test Strategist",                        "icon": "🧪"},
            {"id": "security_reviewer",      "name": "Agent 5: Security Reviewer",    "role": "AppSec Penetration Tester (OWASP Top 10)",             "icon": "🛡️"},
            {"id": "performance_reviewer",   "name": "Agent 6: Performance Reviewer", "role": "Performance & Scalability Engineer",                   "icon": "⚡"},
            {"id": "maintainability_reviewer","name": "Agent 7: Maintainability",     "role": "Clean Code & SOLID Architecture Advocate",             "icon": "🧹"},
            {"id": "test_coverage_reviewer", "name": "Agent 8: Test Coverage",        "role": "Testability & Pytest Coverage Architect",              "icon": "🎯"},
        ]
        return {"agents": agents}

    def log_message(self, format, *args):
        # Suppress default HTTP request logging to keep terminal clean
        pass


# ─── Broadcast log to all SSE listeners ───────────────────────────────────────

def broadcast_log(msg: str):
    for q in log_queues:
        try:
            q.put_nowait(msg)
        except Exception:
            pass


# ─── CLI Workflow runner ───────────────────────────────────────────────────────

def start_workflow_run(custom_requirements: str = "") -> tuple[bool, str]:
    global is_running_workflow, current_process

    if is_running_workflow:
        return False, "A workflow execution is already in progress!"

    if custom_requirements.strip():
        req_path = INPUTS_DIR / "requirements.md"
        req_path.parent.mkdir(exist_ok=True)
        req_path.write_text(custom_requirements, encoding="utf-8")

    def run_worker():
        global is_running_workflow, current_process
        is_running_workflow = True
        broadcast_log("🚀 Initiating Multi-Agent Workflow Execution...")

        python_exe = BASE_DIR / "venv" / "Scripts" / "python.exe"
        if not python_exe.exists():
            python_exe = sys.executable

        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"

        try:
            current_process = subprocess.Popen(
                [str(python_exe), "main.py"],
                cwd=str(BASE_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
            )
            for line in current_process.stdout:
                broadcast_log(line.rstrip())
            current_process.wait()
            if current_process.returncode == 0:
                broadcast_log("🎉 Workflow completed successfully! All 8 outputs updated.")
            else:
                broadcast_log(f"⚠️ Process exited with code {current_process.returncode}")
        except Exception as exc:
            broadcast_log(f"❌ Execution error: {exc}")
        finally:
            is_running_workflow = False
            current_process = None

    t = threading.Thread(target=run_worker, daemon=True)
    t.start()
    return True, "Workflow initiated successfully."


# ─── Main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), AppHandler)
    print("=" * 65)
    print(f"  🔷 AgentForge — AI Engineering Studio")
    print(f"  🌐 http://localhost:{PORT}  (Landing Page)")
    print(f"  🔐 http://localhost:{PORT}/login  (Sign In)")
    print(f"  ⚡ http://localhost:{PORT}/app    (Pipeline Studio)")
    print("=" * 65)
    if SUPABASE_URL:
        print(f"  ✅ Supabase connected: {SUPABASE_URL[:40]}...")
    else:
        print("  ⚠️  No SUPABASE_URL found in .env — Auth features disabled")
    print("=" * 65)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
        server.server_close()
