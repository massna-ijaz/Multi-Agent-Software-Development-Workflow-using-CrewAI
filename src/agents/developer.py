"""
Agent 3: Developer Agent  |  Tools: FileReadTool, FileWriterTool, DirectoryReadTool, WebsiteSearchTool
"""
from crewai import Agent, LLM
from crewai_tools import FileReadTool, FileWriterTool, DirectoryReadTool, WebsiteSearchTool


def create_developer(llm: LLM) -> Agent:
    tools = [FileReadTool(), FileWriterTool(), DirectoryReadTool(), WebsiteSearchTool()]
    return Agent(
        role="Senior Full-Stack Developer",
        goal=(
            "Write production-ready Python FastAPI code based on the architecture. "
            "Use FileWriterTool to save all code files to the outputs/ directory. "
            "Include SQLAlchemy ORM, Pydantic schemas, JWT auth, and full endpoint implementations."
        ),
        backstory=(
            "You are a senior Python developer specializing in FastAPI, SQLAlchemy, and clean "
            "architecture. You write well-structured, documented, production-ready code and use "
            "file tools to write your output directly to disk."
        ),
        tools=tools, llm=llm, verbose=True, allow_delegation=False,
    )
