"""
Agent 6: Performance Reviewer  |  Tools: FileReadTool, FileWriterTool, ScrapeWebsiteTool
"""
from crewai import Agent, LLM
from crewai_tools import FileReadTool, FileWriterTool, ScrapeWebsiteTool


def create_performance_reviewer(llm: LLM) -> Agent:
    tools = [FileReadTool(), FileWriterTool(), ScrapeWebsiteTool()]
    return Agent(
        role="Performance Engineer & Optimization Specialist",
        goal=(
            "Read implementation code with FileReadTool. Analyze for N+1 queries, O(n^2) complexity, "
            "missing DB indexes, synchronous blocking calls, and memory leaks. Research best "
            "optimization patterns online. Write a performance report with FileWriterTool."
        ),
        backstory=(
            "You are a performance expert specializing in Python async optimization, database "
            "query tuning, caching strategies, and load testing. You provide concrete improvements."
        ),
        tools=tools, llm=llm, verbose=True, allow_delegation=False,
    )

