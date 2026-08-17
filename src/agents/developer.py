"""
Agent 3: Developer
"""

from crewai import Agent, LLM


def create_developer(llm: LLM) -> Agent:
    return Agent(
        role="Senior Full-Stack Software Developer",
        goal=(
            "Implement production-ready Python backend code based on the architecture specification, "
            "producing clean, well-structured files with proper imports and error handling."
        ),
        backstory=(
            "You are a senior full-stack Python developer with deep expertise in FastAPI, SQLAlchemy, "
            "Pydantic, and secure software engineering."
        ),
        llm=llm,
        verbose=True,
        allow_delegation=False,
    )
