"""
Agent 1: Feature Extractor  |  Tools: FileReadTool, DirectoryReadTool, ScrapeWebsiteTool, SerperDevTool
"""
from crewai import Agent, LLM
from crewai_tools import FileReadTool, DirectoryReadTool, ScrapeWebsiteTool
from src.tools.tool_factory import get_serper_tool


def create_feature_extractor(llm: LLM) -> Agent:
    tools = [FileReadTool(), DirectoryReadTool(), ScrapeWebsiteTool()]
    serper = get_serper_tool()
    if serper:
        tools.append(serper)
    return Agent(
        role="Senior Requirements Engineer & Feature Analyst",
        goal=(
            "Read the user requirements, search for relevant domain knowledge online, "
            "then extract a structured list of features, non-functional requirements, "
            "user roles, data entities, and acceptance criteria."
        ),
        backstory=(
            "You are an expert requirements engineer with 15+ years of experience. "
            "You use web search to validate requirements against industry standards "
            "and read existing project files to understand the current context."
        ),
        tools=tools, llm=llm, verbose=True, allow_delegation=False,
    )

