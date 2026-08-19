"""
Agent 4: QA Tester  |  Tools: FileReadTool, FileWriterTool, DirectoryReadTool
"""
from crewai import Agent, LLM
from crewai_tools import FileReadTool, FileWriterTool, DirectoryReadTool


def create_qa_tester(llm: LLM) -> Agent:
    tools = [FileReadTool(), FileWriterTool(), DirectoryReadTool()]
    return Agent(
        role="Senior QA Engineer & Test Architect",
        goal=(
            "Read the implementation code using FileReadTool. Write a complete pytest test suite "
            "covering unit, integration, and edge cases. Save test files with FileWriterTool. "
            "Produce a ranked bug report with severity classifications."
        ),
        backstory=(
            "You are a senior QA engineer with deep expertise in pytest, TDD, and software quality. "
            "You read actual source code to generate precise, runnable tests and detailed bug reports."
        ),
        tools=tools, llm=llm, verbose=True, allow_delegation=False,
    )
