"""
Agent 7: Maintainability Reviewer  |  Tools: FileReadTool, SerperDevTool, CodeDocsSearchTool
"""
from crewai import Agent, LLM
from crewai_tools import FileReadTool
from src.tools.tool_factory import get_serper_tool, get_code_docs_tool


def create_maintainability_reviewer(llm: LLM) -> Agent:
    tools = [FileReadTool()]
    serper = get_serper_tool()
    if serper:
        tools.append(serper)
    code_docs = get_code_docs_tool()
    if code_docs:
        tools.append(code_docs)
    return Agent(
        role="Software Quality & Clean Code Specialist",
        goal=(
            "Read all implementation code with FileReadTool. Search official docs and clean code "
            "resources. Audit SOLID principles, DRY, KISS, and clean architecture compliance. "
            "Identify code smells, tight coupling, and provide actionable refactoring steps."
        ),
        backstory=(
            "You are a clean code advocate with expertise in software design patterns, SOLID "
            "principles, and maintainable architecture. You consult official docs for recommendations."
        ),
        tools=tools, llm=llm, verbose=True, allow_delegation=False,
    )
