"""
Crew Assembly & Orchestration

Two execution modes:
  1. Hierarchical (GM mode): Orchestrator agent routes tasks dynamically
     based on user intent — delegates to the right specialist(s).
  2. Sequential (Pipeline mode): Fixed 8-agent waterfall for full builds.
"""

import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from crewai import Crew, Process, LLM, Task
from supabase import create_client, Client

from src.agents import (
    create_feature_extractor,
    create_architect,
    create_developer,
    create_qa_tester,
    create_security_reviewer,
    create_performance_reviewer,
    create_maintainability_reviewer,
    create_test_coverage_reviewer,
)
from src.agents.general_manager import create_general_manager
from src.tasks.task_definitions import TaskFactory


# ─── Supabase Client ─────────────────────────────────────────────────────────

def get_supabase_client() -> Client | None:
    """
    Initialize and return a Supabase client.
    Returns None if credentials are missing.
    """
    url = os.getenv("SUPABASE_URL") or os.getenv("NEXT_PUBLIC_SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY") or os.getenv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY")

    if not url or not key:
        print("⚠️  Supabase credentials not found. Logging disabled.")
        return None

    try:
        client = create_client(url, key)
        print("✅ Supabase connected.")
        return client
    except Exception as e:
        print(f"⚠️  Supabase connection failed: {e}. Continuing without logging.")
        return None


def log_run_to_supabase(
    client: Client | None,
    run_id: str,
    status: str,
    requirements: str,
    outputs: dict,
    error: str = None,
) -> None:
    """Log a crew run to the Supabase `crew_runs` table if it exists."""
    if client is None:
        return

    try:
        data = {
            "run_id": run_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": status,
            "requirements": requirements[:500],
            "outputs": outputs,
            "error": error,
        }
        client.table("crew_runs").insert(data).execute()
        print(f"📊 Run logged to Supabase: run_id={run_id}, status={status}")
    except Exception as e:
        print(f"⚠️  Supabase logging note: {e}")


# ─── LLM Pool Factory ────────────────────────────────────────────────────────

def get_groq_api_keys() -> list[str]:
    """Retrieve all configured Groq API keys from the environment."""
    keys = []
    primary = os.getenv("GROQ_API_KEY", "").strip()
    if primary:
        keys.append(primary)
    for i in range(2, 11):
        k = os.getenv(f"GROQ_API_KEY_{i}", "").strip()
        if k and k not in keys:
            keys.append(k)
    return keys if keys else [""]


def create_llm(api_key: str = None) -> LLM:
    """
    Create a Groq LLM instance with a safe token limit.
    max_tokens=2500 ensures total request (input + max_tokens) stays well
    under Groq's 8,000 TPM limit.
    """
    key = api_key or os.getenv("GROQ_API_KEY")
    if not key:
        raise ValueError("❌ GROQ_API_KEY not found in environment. Check your .env file.")

    model = os.getenv("GROQ_MODEL", "groq/openai/gpt-oss-120b")

    llm = LLM(
        model=model,
        api_key=key,
        temperature=0.1,
        max_tokens=2500,  # Stays well within 8,000 TPM per-request limit
    )
    return llm


def create_llm_pool() -> list[LLM]:
    """Create a pool of LLMs distributed across all available API keys."""
    keys = get_groq_api_keys()
    print(f"🔑 Initializing LLM pool with {len(keys)} distinct Groq API key(s)...")
    return [create_llm(api_key=k) for k in keys]


# ─── Crew Builder ────────────────────────────────────────────────────────────

def build_crew(requirements: str) -> tuple[Crew, list]:
    """
    Build the complete 8-agent crew with all tasks and key rotation.
    """
    # Ensure outputs directory exists
    Path("outputs").mkdir(exist_ok=True)

    # ── Step 1: Create LLM pool distributed across keys ──
    llm_pool = create_llm_pool()
    num_keys = len(llm_pool)

    def get_llm_for_agent(index: int) -> LLM:
        return llm_pool[index % num_keys]

    # ── Step 2: Instantiate all 8 agents with distributed keys ──
    print("\n🔧 Initializing 8 specialized agents with distributed keys...")
    agent_fe  = create_feature_extractor(get_llm_for_agent(0))
    agent_arc = create_architect(get_llm_for_agent(1))
    agent_dev = create_developer(get_llm_for_agent(2))
    agent_qa  = create_qa_tester(get_llm_for_agent(3))
    agent_sec = create_security_reviewer(get_llm_for_agent(4))
    agent_per = create_performance_reviewer(get_llm_for_agent(0))
    agent_mai = create_maintainability_reviewer(get_llm_for_agent(1))
    agent_cov = create_test_coverage_reviewer(get_llm_for_agent(2))
    print("✅ All 8 agents initialized successfully.")

    # ── Step 3: Create all tasks with context chaining ──
    print("\n📋 Assembling task pipeline...")

    task_features       = TaskFactory.create_feature_extraction_task(agent_fe, requirements)
    task_architecture   = TaskFactory.create_architecture_task(agent_arc, task_features)
    task_implementation = TaskFactory.create_implementation_task(agent_dev, task_architecture)
    task_qa             = TaskFactory.create_qa_task(agent_qa, task_implementation)

    task_security        = TaskFactory.create_security_review_task(agent_sec, task_implementation)
    task_performance     = TaskFactory.create_performance_review_task(agent_per, task_implementation)
    task_maintainability = TaskFactory.create_maintainability_review_task(agent_mai, task_implementation)
    task_coverage        = TaskFactory.create_test_coverage_review_task(agent_cov, task_implementation)

    all_tasks = [
        task_features,
        task_architecture,
        task_implementation,
        task_qa,
        task_security,
        task_performance,
        task_maintainability,
        task_coverage,
    ]

    print(f"✅ {len(all_tasks)} tasks assembled in pipeline.")

    # ── Step 4: Assemble the Crew ──
    crew = Crew(
        agents=[
            agent_fe,
            agent_arc,
            agent_dev,
            agent_qa,
            agent_sec,
            agent_per,
            agent_mai,
            agent_cov,
        ],
        tasks=all_tasks,
        process=Process.sequential,
        verbose=True,
        memory=False,
    )

    return crew, all_tasks


# ─── Main Orchestrator ───────────────────────────────────────────────────────

def run_crew(requirements: str) -> dict:
    """
    Main entry point to run the full 8-agent crew pipeline.
    """
    run_id = str(uuid.uuid4())
    print("\n" + "=" * 60)
    print(f"🚀 Starting Crew Run: {run_id}")
    print("=" * 60)

    supabase = get_supabase_client()

    crew, all_tasks = build_crew(requirements)

    output_files = {
        "features": "outputs/features.md",
        "architecture": "outputs/architecture.md",
        "implementation": "outputs/implementation.md",
        "qa_report": "outputs/qa_report.md",
        "security_review": "outputs/security_review.md",
        "performance_review": "outputs/performance_review.md",
        "maintainability_review": "outputs/maintainability_review.md",
        "test_coverage_review": "outputs/test_coverage_review.md",
    }

    try:
        print("\n🏃 Kicking off the multi-agent workflow...")
        result = crew.kickoff()
        print("\n" + "=" * 60)
        print("🎉 Crew Execution Completed Successfully!")
        print("=" * 60)

        # Collect outputs from files (CrewAI saves them via output_file)
        collected_outputs = {}
        for key, filepath in output_files.items():
            path = Path(filepath)
            if path.exists():
                content = path.read_text(encoding="utf-8")
                collected_outputs[key] = content
                print(f"  📄 {filepath} ({len(content)} chars)")
            else:
                print(f"  ⚠️  {filepath} not found on disk")

        # Log completion to Supabase
        log_run_to_supabase(
            client=supabase,
            run_id=run_id,
            status="completed",
            requirements=requirements,
            outputs=collected_outputs,
        )

        return collected_outputs

    except Exception as e:
        print(f"\n❌ Crew run failed: {e}")
        log_run_to_supabase(
            client=supabase,
            run_id=run_id,
            status="failed",
            requirements=requirements,
            outputs={},
            error=str(e),
        )
        raise


# ─── Hierarchical Crew (GM / Orchestrator Mode) ───────────────────────────────

def build_hierarchical_crew(
    user_message: str,
    step_callback: Optional[Callable] = None,
    task_callback: Optional[Callable] = None,
) -> tuple:
    """
    Build a hierarchical crew where the General Manager (Orchestrator) agent
    acts as manager_agent. It reads the user message, decides which specialist
    agents to delegate to, and synthesizes the final response.

    Args:
        user_message: Raw message from the user (any format/intent)
        step_callback: Optional callable fired after each agent thought step
        task_callback: Optional callable fired when an agent completes a task

    Returns:
        (crew, task) tuple ready for crew.kickoff()
    """
    Path("outputs").mkdir(exist_ok=True)

    # ── Create LLM pool distributed across all keys ──
    llm_pool = create_llm_pool()
    num_keys = len(llm_pool)

    def get_llm(index: int) -> LLM:
        return llm_pool[index % num_keys]

    # ── Orchestrator uses the first/primary key ──
    orchestrator_llm = get_llm(0)

    # ── Specialist workers — each gets a different key for parallel calls ──
    print("\n🧠 Initializing Orchestrator + 8 Specialist Agents...")
    agent_fe  = create_feature_extractor(get_llm(1))
    agent_arc = create_architect(get_llm(2))
    agent_dev = create_developer(get_llm(3))
    agent_qa  = create_qa_tester(get_llm(4))
    agent_sec = create_security_reviewer(get_llm(0))
    agent_per = create_performance_reviewer(get_llm(1))
    agent_mai = create_maintainability_reviewer(get_llm(2))
    agent_cov = create_test_coverage_reviewer(get_llm(3))
    print("✅ All 8 specialist agents ready.")

    # ── General Manager Agent ──
    orchestrator = create_general_manager(orchestrator_llm)
    print("✅ Orchestrator (General Manager) ready.")

    # ── The ONE task given to the crew — GM decides how to handle it ──
    task = Task(
        description=(
            f"User request:\n\n{user_message}\n\n"
            "Instructions for the Orchestrator:\n"
            "1. Determine exactly what the user needs and classify the intent.\n"
            "2. Route to the specialized agents based on these CONDITIONAL ROUTING RULES:\n"
            "   - Direct Testing Request -> QA Tester only.\n"
            "   - Test & Improve Request -> QA Tester -> Developer.\n"
            "   - Full End-to-End Build Request -> Requirements -> Architect -> Developer -> QA Tester.\n"
            "   - Architecture-Only Request -> Architect only.\n"
            "   - Code-Only Request -> Developer only.\n"
            "3. Skip unnecessary nodes. Do not trigger inactive agents. Terminate immediately once the requested task is fulfilled.\n"
            "4. Collect the specialist agent's deliverables and tool outputs.\n"
            "5. Return a structured Markdown response with:\n"
            "   - 👤 **Assigned Specialist Agent**: Name and role\n"
            "   - 🛠️ **Tools Executed**: Specific tools used (e.g., FileReadTool, FileWriterTool, SerperDevTool, ScrapeWebsiteTool) and what they did\n"
            "   - 📄 **Specialist Deliverables**: Full output, test suite, code, or audit report produced\n"
            "   - 🧠 **Manager Summary**: Final synthesis and next steps.\n"
            "6. ⚠️ **STRICT ERROR RULE**: If any specialist agent encounters an error, fails, or fails to execute its tools, "
            "you MUST NOT fabricate or invent a response on their behalf. You must transparently report the exact error and which agent failed."
        ),
        expected_output=(
            "A structured Markdown response clearly attributing the work to the specialist agent, "
            "listing the tools used and what was performed, followed by the complete deliverable/report and manager summary. "
            "If an error occurred, the response must report the failure without fabricating output."
        ),
        agent=orchestrator,
    )

    # ── Build hierarchical crew ──
    crew_kwargs = dict(
        agents=[
            agent_fe, agent_arc, agent_dev, agent_qa,
            agent_sec, agent_per, agent_mai, agent_cov,
        ],
        tasks=[task],
        process=Process.hierarchical,
        manager_agent=orchestrator,
        verbose=True,
        memory=False,
    )
    if step_callback:
        crew_kwargs["step_callback"] = step_callback
    if task_callback:
        crew_kwargs["task_callback"] = task_callback

    crew = Crew(**crew_kwargs)
    print(f"✅ Hierarchical crew assembled (1 Orchestrator + 8 specialists).")
    return crew, task
