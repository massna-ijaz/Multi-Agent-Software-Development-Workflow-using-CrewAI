"""
Agent 7: Maintainability Reviewer
"""

from crewai import Agent, LLM


def create_maintainability_reviewer(llm: LLM) -> Agent:
    return Agent(
        role="Software Quality & Clean Code Advocate",
        goal=(
            "Review the codebase for maintainability, evaluating naming conventions, coupling, "
            "SOLID principles, code duplication (DRY), and architectural clarity."
        ),
        backstory=(
            "You are a software craftsman and code quality advocate who ensures codebases remain "
            "clean, modular, and easy to maintain over multi-year lifecycles."
        ),
        llm=llm,
        verbose=True,
        allow_delegation=False,
    )
