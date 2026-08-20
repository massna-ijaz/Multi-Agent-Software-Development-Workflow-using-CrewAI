"""
Agent 5: Security Reviewer  |  Tools: FileReadTool, ScrapeWebsiteTool, SerperDevTool, ScrapeWebsiteTool
"""
from crewai import Agent, LLM
from crewai_tools import FileReadTool, ScrapeWebsiteTool, ScrapeWebsiteTool
from src.tools.tool_factory import get_serper_tool


def create_security_reviewer(llm: LLM) -> Agent:
    tools = [FileReadTool(), ScrapeWebsiteTool(), ScrapeWebsiteTool()]
    serper = get_serper_tool()
    if serper:
        tools.append(serper)
    return Agent(
        role="Application Security Engineer & Penetration Tester",
        goal=(
            "Read all implementation code via FileReadTool. Search OWASP, CVE databases, and "
            "security advisories online. Perform OWASP Top 10 audit, find CWE-mapped vulns, "
            "JWT/auth flaws, SQL injection risks, and provide secure remediation code."
        ),
        backstory=(
            "You are an AppSec expert with deep knowledge of OWASP Top 10, CWE/CVE databases, "
            "and secure coding practices. You search the web for the latest vulnerability patterns."
        ),
        tools=tools, llm=llm, verbose=True, allow_delegation=False,
    )

