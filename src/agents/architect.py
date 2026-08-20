"""
Agent 2: System Architect  |  Tools: FileReadTool, ScrapeWebsiteTool, SerperDevTool, DirectoryReadTool
"""
from crewai import Agent, LLM
from crewai_tools import FileReadTool, DirectoryReadTool, ScrapeWebsiteTool
from src.tools.tool_factory import get_serper_tool


def create_architect(llm: LLM) -> Agent:
    tools = [FileReadTool(), ScrapeWebsiteTool(), DirectoryReadTool()]
    serper = get_serper_tool()
    if serper:
        tools.append(serper)
    return Agent(
        role="Principal Software Architect",
        goal=(
            "Design a complete, scalable system architecture. Research latest best practices "
            "online. Produce tech stack decisions, ASCII diagrams, DB schemas, and REST API definitions."
        ),
        backstory=(
            "You are a principal architect specializing in distributed systems, microservices, "
            "and API design. You research current best-practice tech stacks and read project files."
        ),
        tools=tools, llm=llm, verbose=True, allow_delegation=False,
    )

