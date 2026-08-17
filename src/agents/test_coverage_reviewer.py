"""
Agent 8: Test Coverage Reviewer
"""

from crewai import Agent, LLM


def create_test_coverage_reviewer(llm: LLM) -> Agent:
    return Agent(
        role="Test Coverage & Quality Assurance Architect",
        goal=(
            "Audit the implementation for test coverage gaps, identifying untested edge cases, "
            "untestable code structures, and prioritized missing test scenarios."
        ),
        backstory=(
            "You are a test architect who designs testability into software architectures, ensuring "
            "critical paths have robust coverage and untestable designs are refactored."
        ),
        llm=llm,
        verbose=True,
        allow_delegation=False,
    )
