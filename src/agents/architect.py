"""
Agent 2: System Architect
"""

from crewai import Agent, LLM


def create_architect(llm: LLM) -> Agent:
    return Agent(
        role="Principal Software Architect",
        goal=(
            "Design a robust, scalable system architecture based on the extracted feature list, "
            "covering tech stack, components, data models, APIs, and auth strategy."
        ),
        backstory=(
            "You are a principal architect who designs robust production architectures with clear "
            "data models, clean API boundaries, and opinionated tech choices."
        ),
        llm=llm,
        verbose=True,
        allow_delegation=False,
    )
