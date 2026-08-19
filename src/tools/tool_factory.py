"""
Tool factory - safely loads optional tools requiring API keys or heavy deps.
"""
import os


def get_serper_tool():
    """Return SerperDevTool if SERPER_API_KEY is set, else None."""
    key = os.getenv("SERPER_API_KEY", "").strip()
    if not key:
        return None
    try:
        from crewai_tools import SerperDevTool
        return SerperDevTool()
    except Exception:
        return None


def get_code_docs_tool():
    """Return CodeDocsSearchTool safely."""
    try:
        from crewai_tools import CodeDocsSearchTool
        return CodeDocsSearchTool()
    except Exception:
        return None
