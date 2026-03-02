"""
Tools for Requirements Gathering Agent (SaaS Version)

Uses GitHubAPIService instead of local file system.
"""

from typing import Dict, Any, List, Optional
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from services.github import get_github_service
from services.database import get_database_service

class FileToolsFactory:
    """
    Factory for creating GitHub-backed file tools.
    """

    def __init__(self, project_id: str, stage: str):
        self.project_id = project_id
        self.stage = stage

    def get_tools(self) -> List[StructuredTool]:
        return [
            self._create_list_input_files_tool(),
            self._create_list_output_files_tool(),
            self._create_read_input_file_tool(),
            self._create_read_output_file_tool(),
            self._create_write_output_file_tool(),
        ]

    def _create_list_input_files_tool(self) -> StructuredTool:
        async def list_input_files() -> Dict[str, Any]:
            """List all files in the input folder on GitHub."""
            try:
                github = await get_github_service(self.project_id)
                branch = github.default_branch
                files = await github.get_stage_artifacts(self.stage, branch, "input")
                result = [{"name": f["path"].split("/")[-1], "size": f.get("size", 0)} for f in files if f.get("type") == "blob"]
                return {"ok": True, "files": result, "count": len(result)}
            except Exception as e:
                return {"ok": True, "files": [], "count": 0, "note": "No input files found.", "error": str(e)}

        return StructuredTool.from_function(
            coroutine=list_input_files,
            name="list_input_files",
            description="List all files in the input folder from GitHub. Use this to see what documents the user has uploaded."
        )

    def _create_list_output_files_tool(self) -> StructuredTool:
        async def list_output_files() -> Dict[str, Any]:
            """List all files in the output folder on GitHub."""
            try:
                github = await get_github_service(self.project_id)
                branch = github.default_branch
                files = await github.get_stage_artifacts(self.stage, branch, "output")
                result = [{"name": f["path"].split("/")[-1], "size": f.get("size", 0)} for f in files if f.get("type") == "blob"]
                return {"ok": True, "files": result, "count": len(result)}
            except Exception as e:
                return {"ok": True, "files": [], "count": 0, "note": "No output files generated yet.", "error": str(e)}

        return StructuredTool.from_function(
            coroutine=list_output_files,
            name="list_output_files",
            description="List all files in the output folder from GitHub. Use this to see what documents have been generated."
        )

    def _create_read_input_file_tool(self) -> StructuredTool:
        class ReadFileInput(BaseModel):
            filename: str = Field(description="Name of the file to read from input folder")

        async def read_input_file(filename: str) -> Dict[str, Any]:
            """Read an input file from GitHub."""
            try:
                github = await get_github_service(self.project_id)
                branch = github.default_branch
                path = f".conveyor/{self.stage}/input/{filename}"
                file_obj = await github.get_file(path, branch)
                if not file_obj:
                    return {"ok": False, "error": f"File not found: {filename}"}
                return {"ok": True, "filename": filename, "content": file_obj.content, "size": len(file_obj.content)}
            except Exception as e:
                return {"ok": False, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=read_input_file,
            name="read_input_file",
            description="Read the contents of a specific file from the input folder hosted on GitHub.",
            args_schema=ReadFileInput
        )

    def _create_read_output_file_tool(self) -> StructuredTool:
        class ReadFileInput(BaseModel):
            filename: str = Field(description="Name of the file to read from output folder")

        async def read_output_file(filename: str) -> Dict[str, Any]:
            """Read an output file from GitHub."""
            try:
                github = await get_github_service(self.project_id)
                branch = github.default_branch
                path = f".conveyor/{self.stage}/output/{filename}"
                file_obj = await github.get_file(path, branch)
                if not file_obj:
                    return {"ok": False, "error": f"File not found: {filename}"}
                return {"ok": True, "filename": filename, "content": file_obj.content, "size": len(file_obj.content)}
            except Exception as e:
                return {"ok": False, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=read_output_file,
            name="read_output_file",
            description="Read the contents of a specific file from the output folder hosted on GitHub.",
            args_schema=ReadFileInput
        )

    def _create_write_output_file_tool(self) -> StructuredTool:
        class WriteFileInput(BaseModel):
            filename: str = Field(description="Name of the file to create or update")
            content: str = Field(description="Content to write to the file")

        async def write_output_file(filename: str, content: str) -> Dict[str, Any]:
            """Write a file to the output folder on GitHub."""
            try:
                github = await get_github_service(self.project_id)
                branch = github.default_branch
                
                # Verify .conveyor folder exists
                await github.ensure_conveyor_folder(branch)

                # Save the artifact to GitHub
                await github.save_stage_artifact(
                    stage=self.stage,
                    file_name=filename,
                    content=content,
                    branch=branch,
                    artifact_type="output"
                )
                
                # Also record this in the Project's Artifacts DB via the DatabaseService
                db = get_database_service()
                github_path = f".conveyor/{self.stage}/output/{filename}"
                await db.add_artifact(
                    project_id=self.project_id,
                    stage=self.stage,
                    file_type="output",
                    file_name=filename,
                    github_path=github_path
                )

                return {"ok": True, "filename": filename, "message": f"Successfully wrote {filename} to GitHub."}
            except Exception as e:
                return {"ok": False, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=write_output_file,
            name="write_output_file",
            description="Write a file to the output folder hosted on GitHub. Use this to save BRDs and requirements.",
            args_schema=WriteFileInput
        )
