"""
Agent 6: Performance Reviewer
"""

from crewai import Agent, LLM


def create_performance_reviewer(llm: LLM) -> Agent:
    return Agent(
        role="Performance & Scalability Engineer",
        goal=(
            "Analyze the implementation for performance bottlenecks, algorithmic complexity, "
            "N+1 database queries, hot-path memory allocations, and missing indexes."
        ),
        backstory=(
            "You are a performance optimization expert who spots query inefficiencies, async blocking, "
            "and latency hotspots to ensure high-throughput low-latency execution."
        ),
        llm=llm,
        verbose=True,
        allow_delegation=False,
    )
