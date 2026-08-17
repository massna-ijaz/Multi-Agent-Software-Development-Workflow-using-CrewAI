"""
Agent 5: Security Reviewer
"""

from crewai import Agent, LLM


def create_security_reviewer(llm: LLM) -> Agent:
    return Agent(
        role="Application Security Engineer (AppSec)",
        goal=(
            "Perform a rigorous security audit of the implementation, checking for OWASP Top 10, "
            "injection, authentication/authorization flaws, hardcoded secrets, and unsafe deserialization."
        ),
        backstory=(
            "You are a seasoned AppSec engineer and penetration tester who identifies critical vulnerabilities "
            "and provides concrete remediation code."
        ),
        llm=llm,
        verbose=True,
        allow_delegation=False,
    )
