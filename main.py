"""
main.py — Entry Point

Run this file to start the Multi-Agent Software Development pipeline.

Usage:
    python main.py                          # Uses inputs/requirements.md
    python main.py --requirements path/to/file.md  # Custom requirements file
    python main.py --demo                   # Quick smoke test with minimal input

The pipeline will:
  1. Read your requirements from inputs/requirements.md
  2. Pass it through 8 specialized AI agents
  3. Save all outputs to the outputs/ directory
  4. Log the run to Supabase
"""

# ─── Groq Compatibility Fix ───────────────────────────────────────────────────
# CrewAI 1.15+ injects `cache_breakpoint` into messages for Anthropic prompt
# caching. Groq rejects this as an unsupported field. This patch strips it.
try:
    import crewai.llms.cache as _crewai_cache
    _crewai_cache.mark_cache_breakpoint = lambda msg: msg
except (ImportError, AttributeError):
    pass  # Safe to ignore if the module structure has changed
# ─────────────────────────────────────────────────────────────────────────────

import os
import sys

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import argparse
import time
from pathlib import Path
from dotenv import load_dotenv

# ─── Load environment variables from .env FIRST ──────────────────────────────
load_dotenv()

# ─── Install API Key Rotator (auto-switches key on rate limit) ───────────────
from src.key_rotator import KeyRotator
KeyRotator.install()   # Patches litellm — must run before any agent is created

# ─── Now import our modules (they need env vars loaded) ──────────────────────
from src.crew import run_crew


# ─── Constants ───────────────────────────────────────────────────────────────

DEFAULT_REQUIREMENTS_PATH = Path("inputs/requirements.md")
OUTPUTS_DIR = Path("outputs")

DEMO_REQUIREMENTS = """
# Demo Requirements: Simple Todo API

## Overview
Build a simple REST API for a personal todo list application.

## Features
- Users can create, read, update, and delete todo items
- Each todo has: title, description, status (pending/done), created_at
- No authentication required (personal use only)
- Store data in SQLite for simplicity

## Non-Functional Requirements
- API response time < 100ms
- Simple, clean JSON responses
- Basic input validation (no empty titles)

## Out of Scope
- User authentication
- Multiple users
- File attachments
"""


# ─── CLI Setup ───────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="🤖 Multi-Agent Software Development Workflow",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                              # Default: uses inputs/requirements.md
  python main.py --requirements my_req.md    # Custom file
  python main.py --demo                      # Quick test with demo requirements
        """,
    )
    parser.add_argument(
        "--requirements",
        type=str,
        default=None,
        help="Path to requirements markdown file (default: inputs/requirements.md)",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run with a minimal demo requirements (for quick testing)",
    )
    return parser.parse_args()


# ─── Helpers ─────────────────────────────────────────────────────────────────

def load_requirements(path: Path) -> str:
    """
    Load requirements from a markdown file.

    Args:
        path: Path to the requirements file.

    Returns:
        File content as string.

    Raises:
        SystemExit: If the file doesn't exist.
    """
    if not path.exists():
        print(f"❌ Requirements file not found: {path}")
        print(f"   Create the file or use --demo for a quick test.")
        sys.exit(1)

    content = path.read_text(encoding="utf-8")
    if not content.strip():
        print(f"❌ Requirements file is empty: {path}")
        sys.exit(1)

    return content


def print_banner() -> None:
    """Print a welcome banner."""
    banner = """
╔══════════════════════════════════════════════════════════════╗
║     🤖 Multi-Agent Software Development Workflow             ║
║     Powered by CrewAI + Groq (LLaMA 3.3-70b)                ║
╠══════════════════════════════════════════════════════════════╣
║  Agent Pipeline:                                              ║
║  1. Feature Extractor    → features.md                       ║
║  2. System Architect     → architecture.md                   ║
║  3. Developer            → implementation.md                 ║
║  4. QA Tester            → qa_report.md                      ║
║  ── Parallel Reviews ──────────────────────────────          ║
║  5. Security Reviewer    → security_review.md                ║
║  6. Performance Reviewer → performance_review.md             ║
║  7. Maintainability      → maintainability_review.md         ║
║  8. Test Coverage        → test_coverage_review.md           ║
╚══════════════════════════════════════════════════════════════╝
"""
    print(banner)


def print_summary(outputs: dict, elapsed: float) -> None:
    """
    Print a summary of what was produced after the run.

    Args:
        outputs: Dict of output name → content.
        elapsed: Time taken in seconds.
    """
    print("\n" + "=" * 62)
    print("📊 PIPELINE COMPLETE — OUTPUT SUMMARY")
    print("=" * 62)

    output_files = {
        "features":              "outputs/features.md",
        "architecture":          "outputs/architecture.md",
        "implementation":        "outputs/implementation.md",
        "qa_report":             "outputs/qa_report.md",
        "security_review":       "outputs/security_review.md",
        "performance_review":    "outputs/performance_review.md",
        "maintainability_review":"outputs/maintainability_review.md",
        "test_coverage_review":  "outputs/test_coverage_review.md",
    }

    print()
    for key, file_path in output_files.items():
        content = outputs.get(key, "")
        word_count = len(content.split()) if content else 0
        exists = "✅" if Path(file_path).exists() else "⚠️ "
        print(f"  {exists} {file_path:<40} ({word_count:,} words)")

    print()
    print(f"  ⏱  Total time: {elapsed:.1f} seconds ({elapsed/60:.1f} minutes)")
    print("=" * 62)
    print("\n✨ All done! Open the outputs/ folder to read the reports.\n")


def validate_environment() -> None:
    """
    Check that required environment variables are set.
    Prints warnings for optional ones, exits for required ones.
    """
    required = ["GROQ_API_KEY"]
    optional = ["SUPABASE_URL", "SUPABASE_KEY"]

    missing_required = [k for k in required if not os.getenv(k)]
    if missing_required:
        print(f"❌ Missing required environment variables: {missing_required}")
        print("   Check your .env file.")
        sys.exit(1)

    for key in optional:
        if not os.getenv(key):
            print(f"⚠️  Optional env var not set: {key} (Supabase logging disabled)")


# ─── Main ────────────────────────────────────────────────────────────────────

def main() -> None:
    """
    Main entry point.

    Flow:
        1. Parse CLI args
        2. Validate environment
        3. Load requirements
        4. Run the crew pipeline
        5. Print summary
    """
    args = parse_args()

    print_banner()
    validate_environment()

    # Ensure outputs directory exists
    OUTPUTS_DIR.mkdir(exist_ok=True)

    # ── Load requirements ──
    if args.demo:
        requirements = DEMO_REQUIREMENTS
        print("🧪 DEMO MODE: Using built-in demo requirements.\n")
    elif args.requirements:
        requirements = load_requirements(Path(args.requirements))
        print(f"📄 Loaded requirements from: {args.requirements}\n")
    else:
        requirements = load_requirements(DEFAULT_REQUIREMENTS_PATH)
        print(f"📄 Loaded requirements from: {DEFAULT_REQUIREMENTS_PATH}\n")

    # Show requirements preview
    preview = requirements.strip()[:300]
    print("📋 Requirements Preview:")
    print("-" * 40)
    print(preview + ("..." if len(requirements) > 300 else ""))
    print("-" * 40 + "\n")

    # ── Run the crew ──
    start_time = time.time()

    try:
        outputs = run_crew(requirements)
        elapsed = time.time() - start_time
        print_summary(outputs, elapsed)

    except KeyboardInterrupt:
        print("\n\n⛔ Interrupted by user.")
        sys.exit(1)
    except Exception as e:
        elapsed = time.time() - start_time
        print(f"\n❌ Pipeline failed after {elapsed:.1f}s: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
