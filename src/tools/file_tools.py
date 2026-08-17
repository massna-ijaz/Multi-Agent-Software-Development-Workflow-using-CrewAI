"""
Custom CrewAI tools for reading/writing files.

These tools allow agents to interact with the filesystem —
reading the requirements document and saving their outputs.
"""

import os
from crewai.tools import BaseTool
from pydantic import BaseModel, Field


# ─── Read File Tool ───────────────────────────────────────────────────────────

class ReadFileInput(BaseModel):
    """Input schema for ReadFileTool."""
    file_path: str = Field(..., description="Absolute or relative path to the file to read.")


class ReadFileTool(BaseTool):
    """Tool that reads a file from disk and returns its content."""

    name: str = "Read File"
    description: str = (
        "Reads the content of a file from disk. "
        "Use this to read requirements documents, architecture files, or any text file."
    )
    args_schema: type[BaseModel] = ReadFileInput

    def _run(self, file_path: str) -> str:
        """Read and return file contents."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            return f"[File: {file_path}]\n\n{content}"
        except FileNotFoundError:
            return f"ERROR: File not found: {file_path}"
        except Exception as e:
            return f"ERROR reading file {file_path}: {str(e)}"


# ─── Write File Tool ──────────────────────────────────────────────────────────

class WriteFileInput(BaseModel):
    """Input schema for WriteFileTool."""
    file_path: str = Field(..., description="Path where the file should be written.")
    content: str = Field(..., description="The content to write to the file.")


class WriteFileTool(BaseTool):
    """Tool that writes content to a file on disk."""

    name: str = "Write File"
    description: str = (
        "Writes content to a file on disk. Creates parent directories if needed. "
        "Use this to save your output documents."
    )
    args_schema: type[BaseModel] = WriteFileInput

    def _run(self, file_path: str, content: str) -> str:
        """Write content to file."""
        try:
            os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
            return f"✅ Successfully wrote {len(content)} characters to: {file_path}"
        except Exception as e:
            return f"ERROR writing file {file_path}: {str(e)}"


# ─── Save Output Tool (convenience wrapper) ───────────────────────────────────

class SaveOutputInput(BaseModel):
    """Input schema for SaveOutputTool."""
    filename: str = Field(..., description="Filename to save in the outputs/ directory (e.g., 'features.md').")
    content: str = Field(..., description="The markdown content to save.")


class SaveOutputTool(BaseTool):
    """Tool that saves agent output to the outputs/ directory."""

    name: str = "Save Output"
    description: str = (
        "Saves your final output to the outputs/ directory as a markdown file. "
        "Provide just the filename (e.g., 'features.md') and the content."
    )
    args_schema: type[BaseModel] = SaveOutputInput

    def _run(self, filename: str, content: str) -> str:
        """Save output to the outputs directory."""
        outputs_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "outputs")
        os.makedirs(outputs_dir, exist_ok=True)
        file_path = os.path.join(outputs_dir, filename)
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
            return f"✅ Output saved to: outputs/{filename}"
        except Exception as e:
            return f"ERROR saving output: {str(e)}"
