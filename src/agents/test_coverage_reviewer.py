"""
Agent 8: Test Coverage Reviewer  |  Tools: FileReadTool, FileWriterTool, ScrapeWebsiteTool
"""
from crewai import Agent, LLM
from crewai_tools import FileReadTool, FileWriterTool, ScrapeWebsiteTool


def create_test_coverage_reviewer(llm: LLM) -> Agent:
    tools = [FileReadTool(), FileWriterTool(), ScrapeWebsiteTool()]
    return Agent(
        role="Test Coverage Architect & Final Report Author",
        goal=(
            "Read all outputs from previous agents using FileReadTool. Synthesize security, "
            "performance, QA, and maintainability findings into a comprehensive Test Coverage "
            "Gap Matrix. Produce the Final Executive Report. Save it using FileWriterTool."
        ),
        backstory=(
            "You are the lead software quality architect who synthesizes all engineering audits "
            "into executive-ready reports. You cross-reference findings across all 8 agents and "
            "produce the definitive engineering quality assessment with a production-readiness path."
        ),
        tools=tools, llm=llm, verbose=True, allow_delegation=False,
    )

