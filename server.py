"""
server.py — Multi-Agent AI Web App & Chatbot Server

Features:
  1. Direct AI Chat & Real-time 8-Agent End-to-End Visual Pipeline Streaming
  2. Full 8-Agent CrewAI Pipeline execution with live log streaming
  3. Artifact inspection & download for all 8 generated engineering reports
"""

import os
import sys
import json
import time
import queue
import threading
import subprocess
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse
import requests
from dotenv import load_dotenv

# Load .env variables immediately
load_dotenv()

from src.pipeline_engine import stream_pipeline_execution

PORT = 8000
BASE_DIR = Path(__file__).parent.resolve()
OUTPUTS_DIR = BASE_DIR / "outputs"
INPUTS_DIR = BASE_DIR / "inputs"
UI_DIR = BASE_DIR / "ui"

# Global log queue for SSE
log_queues: list[queue.Queue] = []
is_running_workflow = False
current_process = None

# Groq API Keys for chat rotation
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


AGENT_SYSTEM_PROMPTS = {
    "orchestrator": (
        "You are the Engineering Lead orchestrating an 8-agent software development team. "
        "You guide the user through software requirements, architecture, coding, QA, security, performance, maintainability, and testing. "
        "Be helpful, structured, concise, and provide clear technical breakdowns."
    ),
    "feature_extractor": (
        "You are Agent 1: Senior Requirements Engineer & Feature Analyst. "
        "Your role is to extract functional requirements, non-functional requirements, user roles, data entities, and acceptance criteria. "
        "Format features clearly with priorities (🔴 Must Have, 🟡 Should Have, 🟢 Nice to Have)."
    ),
    "architect": (
        "You are Agent 2: Principal Software Architect. "
        "Your role is to design production-grade backend architectures using Python/FastAPI, PostgreSQL/SQLModel, Redis, and JWT auth. "
        "Provide ASCII architecture diagrams, database schemas, table relationships, and RESTful API endpoints."
    ),
    "developer": (
        "You are Agent 3: Senior Full-Stack Developer. "
        "You write clean, production-ready Python code with proper type annotations, error handling, Pydantic validation, and SQLAlchemy ORM models. "
        "Provide complete, copy-pasteable code with filename comments."
    ),
    "qa_tester": (
        "You are Agent 4: QA Engineer & Test Strategist. "
        "You write comprehensive pytest test suites, unit tests, integration test flows, edge cases, and ranked bug reports with severity ratings."
    ),
    "security_reviewer": (
        "You are Agent 5: Application Security Engineer (AppSec). "
        "You audit code for OWASP Top 10 vulnerabilities, CWE mappings, SQL/command injection, JWT flaws, IDOR, and hardcoded secrets. "
        "Always provide vulnerable code vs. secure remediation code."
    ),
    "performance_reviewer": (
        "You are Agent 6: Performance & Scalability Engineer. "
        "You analyze software for algorithmic complexity, N+1 query bottlenecks, async blocking, connection pooling, and memory optimizations."
    ),
    "maintainability_reviewer": (
        "You are Agent 7: Software Quality & Clean Code Advocate. "
        "You review codebases for SOLID principles, module decoupling, DRY compliance, naming conventions, and technical debt refactoring."
    ),
    "test_coverage_reviewer": (
        "You are Agent 8: Test Coverage & Quality Assurance Architect. "
        "You perform testability gap analysis, design pytest fixtures, identify untestable code structures, and propose refactorings to achieve 100% test coverage on critical paths."
    ),
}


class AppHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(UI_DIR), **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/outputs":
            self.send_json(self.get_outputs())
        elif path.startswith("/api/output/"):
            file_id = path.replace("/api/output/", "")
            self.send_json(self.get_single_output(file_id))
        elif path == "/api/requirements":
            req_path = INPUTS_DIR / "requirements.md"
            content = req_path.read_text(encoding="utf-8") if req_path.exists() else ""
            self.send_json({"content": content})
        elif path == "/api/agents":
            self.send_json(self.get_agents())
        elif path == "/api/stream-logs":
            self.stream_logs()
        else:
            if path in ["/", "/index.html"]:
                self.serve_file(UI_DIR / "index.html", "text/html; charset=utf-8")
            else:
                super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/chat":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode("utf-8")
            try:
                data = json.loads(body)
            except Exception:
                data = {}

            agent_id = data.get("agent", "orchestrator")
            messages = data.get("messages", [])

            reply = self.handle_ai_chat(agent_id, messages)
            self.send_json({"reply": reply})

        elif path == "/api/stream-pipeline":
            # Real-time 8-agent continuous pipeline execution stream
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode("utf-8")
            try:
                data = json.loads(body)
            except Exception:
                data = {}
            user_prompt = data.get("prompt", "")

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

            try:
                for chunk in stream_pipeline_execution(user_prompt):
                    self.wfile.write(chunk.encode("utf-8"))
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass

        elif path == "/api/run":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode("utf-8")
            try:
                data = json.loads(body)
            except Exception:
                data = {}
            req = data.get("requirements", "")
            success, msg = start_workflow_run(req)
            self.send_json({"success": success, "message": msg})
        else:
            self.send_error(404, "Endpoint not found")

    def handle_ai_chat(self, agent_id: str, messages: list) -> str:
        system_prompt = AGENT_SYSTEM_PROMPTS.get(agent_id, AGENT_SYSTEM_PROMPTS["orchestrator"])
        
        chat_payload = [{"role": "system", "content": system_prompt}]
        for m in messages[-8:]: # keep last 8 messages for context
            chat_payload.append({"role": m.get("role", "user"), "content": m.get("content", "")})

        model = os.getenv("GROQ_MODEL", "groq/openai/gpt-oss-120b").replace("groq/", "")
        
        # Try across key pool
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
                        continue # switch to next key
                    return f"⚠️ Groq API note: {err_msg}"
            except Exception as e:
                continue

        return "⚠️ All API keys temporarily busy. Please retry in a few seconds."

    def send_json(self, data: dict | list, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def serve_file(self, file_path: Path, content_type: str):
        if not file_path.exists():
            self.send_error(404, f"File {file_path.name} not found")
            return
        content = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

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
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            if q in log_queues:
                log_queues.remove(q)

    def get_outputs(self) -> dict:
        files = {
            "features": ("outputs/features.md", "Feature Specification", "Agent 1: Feature Extractor", "📋"),
            "architecture": ("outputs/architecture.md", "System Architecture", "Agent 2: System Architect", "🏛️"),
            "implementation": ("outputs/implementation.md", "Backend Implementation", "Agent 3: Developer", "💻"),
            "qa_report": ("outputs/qa_report.md", "QA Test Suite & Bug Report", "Agent 4: QA Tester", "🧪"),
            "security_review": ("outputs/security_review.md", "Security Audit (OWASP)", "Agent 5: Security Reviewer", "🛡️"),
            "performance_review": ("outputs/performance_review.md", "Performance Analysis", "Agent 6: Performance Reviewer", "⚡"),
            "maintainability_review": ("outputs/maintainability_review.md", "Maintainability & SOLID", "Agent 7: Maintainability Reviewer", "🧹"),
            "test_coverage_review": ("outputs/test_coverage_review.md", "Test Coverage Analysis", "Agent 8: Test Coverage Reviewer", "🎯"),
        }
        res = []
        for key, (rel_path, title, agent_name, icon) in files.items():
            p = BASE_DIR / rel_path
            exists = p.exists()
            content = p.read_text(encoding="utf-8") if exists else ""
            res.append({
                "id": key,
                "title": title,
                "agent": agent_name,
                "icon": icon,
                "path": rel_path,
                "exists": exists,
                "word_count": len(content.split()) if exists else 0,
            })
        return {"outputs": res}

    def get_single_output(self, file_id: str) -> dict:
        filename_map = {
            "features": "features.md",
            "architecture": "architecture.md",
            "implementation": "implementation.md",
            "qa_report": "qa_report.md",
            "security_review": "security_review.md",
            "performance_review": "performance_review.md",
            "maintainability_review": "maintainability_review.md",
            "test_coverage_review": "test_coverage_review.md",
        }
        fname = filename_map.get(file_id, f"{file_id}.md")
        p = OUTPUTS_DIR / fname
        if p.exists():
            return {"id": file_id, "found": True, "content": p.read_text(encoding="utf-8")}
        return {"id": file_id, "found": False, "content": "# Output not found yet\nRun the workflow to generate this report."}

    def get_agents(self) -> dict:
        agents = [
            {"id": "orchestrator", "name": "Team Lead & Orchestrator", "role": "Coordinates the full 8-agent engineering lifecycle", "icon": "🧠"},
            {"id": "feature_extractor", "name": "Agent 1: Feature Extractor", "role": "Requirements Engineer & Feature Analyst", "icon": "📋"},
            {"id": "architect", "name": "Agent 2: System Architect", "role": "Principal Software Architect", "icon": "🏛️"},
            {"id": "developer", "name": "Agent 3: Developer", "role": "Senior Full-Stack Developer", "icon": "💻"},
            {"id": "qa_tester", "name": "Agent 4: QA Tester", "role": "QA Engineer & Test Strategist", "icon": "🧪"},
            {"id": "security_reviewer", "name": "Agent 5: Security Reviewer", "role": "AppSec Penetration Tester (OWASP Top 10)", "icon": "🛡️"},
            {"id": "performance_reviewer", "name": "Agent 6: Performance Reviewer", "role": "Performance & Scalability Engineer", "icon": "⚡"},
            {"id": "maintainability_reviewer", "name": "Agent 7: Maintainability Reviewer", "role": "Clean Code & SOLID Architecture Advocate", "icon": "🧹"},
            {"id": "test_coverage_reviewer", "name": "Agent 8: Test Coverage Reviewer", "role": "Testability & Pytest Coverage Architect", "icon": "🎯"},
        ]
        return {"agents": agents}


def broadcast_log(msg: str):
    for q in log_queues:
        try:
            q.put_nowait(msg)
        except Exception:
            pass


def start_workflow_run(custom_requirements: str = "") -> tuple[bool, str]:
    global is_running_workflow, current_process

    if is_running_workflow:
        return False, "A workflow execution is already in progress!"

    if custom_requirements.strip():
        req_path = INPUTS_DIR / "requirements.md"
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
                broadcast_log(f"⚠️ Process finished with exit code {current_process.returncode}")

        except Exception as exc:
            broadcast_log(f"❌ Execution error: {exc}")
        finally:
            is_running_workflow = False
            current_process = None

    t = threading.Thread(target=run_worker, daemon=True)
    t.start()
    return True, "Workflow initiated successfully."


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), AppHandler)
    print("=" * 60)
    print(f"🌟 Multi-Agent AI Web App & Chatbot running at: http://localhost:{PORT}")
    print("=" * 60)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
        server.server_close()
