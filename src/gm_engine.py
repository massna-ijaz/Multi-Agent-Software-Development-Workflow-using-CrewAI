"""
gm_engine.py — General Manager (Orchestrator) Streaming Engine

Architecture:
  User Message
       |
       v
  Orchestrator Agent  (Process.hierarchical manager_agent)
       |
       +---> delegates to --> Feature Extractor
       +---> delegates to --> System Architect
       +---> delegates to --> Developer
       +---> delegates to --> QA Tester
       +---> delegates to --> Security Reviewer
       +---> delegates to --> Performance Reviewer
       +---> delegates to --> Maintainability Reviewer
       +---> delegates to --> Test Coverage Reviewer
       |
       v
  Orchestrator synthesizes -> Final Response
       |
       v
  SSE Stream -> Frontend

SSE Events emitted:
  {"event": "gm_thinking",    "message": "..."}
  {"event": "agent_delegated","agent": "...", "icon": "..."}
  {"event": "agent_complete", "agent": "...", "icon": "...", "output": "..."}
  {"event": "gm_response",    "message": "...", "agents_used": [...]}
  {"event": "gm_error",       "message": "..."}
"""

import json
import queue
import threading
import time
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


# ── Agent icon/name map (for readable SSE events) ─────────────────────────────
AGENT_META = {
    "Senior Requirements Engineer & Feature Analyst":      ("📋", "Requirements Extractor"),
    "Principal Software Architect":                        ("🏛️", "System Architect"),
    "Senior Full-Stack Developer":                         ("💻", "Developer"),
    "Senior QA Engineer & Test Architect":                 ("🧪", "QA Tester"),
    "Application Security Engineer & Penetration Tester":  ("🛡️", "Security Reviewer"),
    "Performance Engineer & Optimization Specialist":       ("⚡", "Performance Reviewer"),
    "Software Quality & Clean Code Specialist":            ("🧹", "Maintainability Reviewer"),
    "Test Coverage Architect & Final Report Author":       ("🎯", "Test Coverage Reviewer"),
    "General Manager & Software Engineering Orchestrator": ("🧠", "Orchestrator"),
}

AGENT_TOOLS = {
    "Requirements Extractor": ["FileReadTool", "DirectoryReadTool", "ScrapeWebsiteTool", "SerperDevTool"],
    "System Architect": ["FileReadTool", "ScrapeWebsiteTool", "SerperDevTool", "DirectoryReadTool"],
    "Developer": ["FileReadTool", "FileWriterTool", "DirectoryReadTool", "ScrapeWebsiteTool"],
    "QA Tester": ["FileReadTool", "FileWriterTool", "DirectoryReadTool"],
    "Security Reviewer": ["FileReadTool", "ScrapeWebsiteTool", "SerperDevTool"],
    "Performance Reviewer": ["FileReadTool", "FileWriterTool", "ScrapeWebsiteTool"],
    "Maintainability Reviewer": ["FileReadTool", "SerperDevTool", "CodeDocsSearchTool"],
    "Test Coverage Reviewer": ["FileReadTool", "FileWriterTool", "ScrapeWebsiteTool"],
    "Orchestrator": ["Hierarchical Delegation", "Manager Orchestration"],
}

def agent_display(role: str):
    """Return (icon, display_name) for a given agent role string."""
    for key, (icon, name) in AGENT_META.items():
        if key.lower() in role.lower() or role.lower() in key.lower():
            return icon, name
    return "🤖", role


def sse(event: str, **kwargs) -> str:
    """Format a dict as SSE data line."""
    return f"data: {json.dumps({'event': event, **kwargs})}\n\n"


def stream_gm_execution(user_message: str):
    """
    Generator that runs the hierarchical GM crew and yields SSE strings.
    Called by server.py for the /api/stream-gm endpoint.
    """
    event_q = queue.Queue()
    agents_used = []

    # ── Step callbacks (called by CrewAI in the background thread) ─────────────
    def step_callback(step_output):
        """Fires after every agent thought/action step."""
        try:
            raw = str(step_output)
            role = ""
            tool_name = ""
            if hasattr(step_output, "agent") and step_output.agent:
                role = str(step_output.agent)
            elif hasattr(step_output, "role"):
                role = str(step_output.role)
            if hasattr(step_output, "tool"):
                tool_name = str(step_output.tool)

            icon, name = agent_display(role)
            event_q.put_nowait({
                "event": "agent_working",
                "agent": name,
                "icon": icon,
                "tool": tool_name,
                "detail": raw[:200],
            })
        except Exception:
            pass

    def task_callback(task_output):
        """Fires when an agent finishes a task."""
        try:
            role = ""
            if hasattr(task_output, "agent") and task_output.agent:
                role = str(task_output.agent)
            icon, name = agent_display(role)
            output_text = ""
            if hasattr(task_output, "raw"):
                output_text = str(task_output.raw)
            elif hasattr(task_output, "output"):
                output_text = str(task_output.output)
            else:
                output_text = str(task_output)
            
            if name not in agents_used and name != "Orchestrator":
                agents_used.append(name)

            tools = AGENT_TOOLS.get(name, [])
            event_q.put_nowait({
                "event": "agent_complete",
                "agent": name,
                "icon": icon,
                "tools": tools,
                "output": output_text,
            })
        except Exception:
            pass

    # ── Background thread: runs the hierarchical crew ──────────────────────────
    result_holder = {}

    def run_crew_thread():
        try:
            from src.crew import build_hierarchical_crew
            crew, task = build_hierarchical_crew(
                user_message=user_message,
                step_callback=step_callback,
                task_callback=task_callback,
            )
            result = crew.kickoff()
            # Extract final text
            if hasattr(result, "raw"):
                result_holder["output"] = result.raw
            elif hasattr(result, "output"):
                result_holder["output"] = result.output
            else:
                result_holder["output"] = str(result)
        except Exception as exc:
            result_holder["error"] = str(exc)
        finally:
            event_q.put(None)   # sentinel — tells generator we are done

    # ── Start thread ───────────────────────────────────────────────────────────
    thread = threading.Thread(target=run_crew_thread, daemon=True)
    thread.start()

    # ── Yield initial thinking event immediately ────────────────────────────────
    yield sse("gm_thinking", message="Orchestrator is reading your request and selecting the right specialists...")

    # ── Drain event queue and yield SSE until sentinel ─────────────────────────
    while True:
        try:
            item = event_q.get(timeout=180)   # 3-min per-event timeout
        except queue.Empty:
            yield sse("gm_error", message="Timeout: agents took too long to respond. Please retry.")
            return

        if item is None:
            break   # sentinel received — crew finished

        yield sse(**item) if isinstance(item, dict) and "event" in item else sse("agent_working", detail=str(item)[:200])

    # ── Emit final result or error ─────────────────────────────────────────────
    if "output" in result_holder:
        yield sse(
            "gm_response",
            message=result_holder["output"],
            agents_used=agents_used,
        )
    else:
        err = result_holder.get("error", "Unknown error during execution.")
        yield sse("gm_error", message=err)
