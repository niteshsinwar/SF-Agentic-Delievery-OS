"""
Smart Tools for Solution Design Agent

Enhanced tools with:
- Cross-stage file access (read BRD from requirements_gathering)
- Surgical edit_file capability
- Smart file reading with chunking
- Salesforce-aware context
"""

from typing import Dict, Any, List, Optional
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from services.github import get_github_service
from services.database import get_database_service


class SolutionDesignToolsFactory:
    """
    Factory for creating Solution Design smart tools.

    Features:
    - Read from requirements_gathering output (BRD)
    - Read/write solution_design files
    - Surgical edit_file for document refinement
    """

    def __init__(self, project_id: str, stage: str):
        self.project_id = project_id
        self.stage = stage

    def get_tools(self) -> List[StructuredTool]:
        return [
            self._create_list_files_tool(),
            self._create_read_file_tool(),
            self._create_edit_file_tool(),
            self._create_write_file_tool(),
        ]

    def _create_list_files_tool(self) -> StructuredTool:
        """List files from requirements or solution design folders."""

        class ListFilesInput(BaseModel):
            folder: str = Field(
                default="output",
                description="Folder to list: 'input' or 'output'"
            )
            source: str = Field(
                default="design",
                description="Source stage: 'requirements' (BRD from previous stage) or 'design' (current stage)"
            )

        async def list_files(folder: str = "output", source: str = "design") -> Dict[str, Any]:
            """List files from requirements gathering or solution design."""
            try:
                github = await get_github_service(self.project_id)
                branch = github.default_branch

                # Determine the stage to read from
                if source == "requirements":
                    stage_name = "requirements_gathering"
                    folder = "output"  # Always read from requirements output
                else:
                    stage_name = self.stage

                files = await github.get_stage_artifacts(stage_name, branch, folder)
                result = []
                for f in files:
                    if f.get("type") == "blob":
                        result.append({
                            "name": f["path"].split("/")[-1],
                            "path": f["path"],
                            "size": f.get("size", 0)
                        })

                return {
                    "ok": True,
                    "source": source,
                    "folder": folder,
                    "files": result,
                    "count": len(result)
                }
            except Exception as e:
                return {
                    "ok": True,
                    "files": [],
                    "count": 0,
                    "note": f"No files found in {source}/{folder}.",
                    "error": str(e)
                }

        return StructuredTool.from_function(
            coroutine=list_files,
            name="list_files",
            description=(
                "List files. Use source='requirements' to see BRD from previous stage, "
                "source='design' for current stage files. "
                "Use folder='input' or 'output'."
            ),
            args_schema=ListFilesInput
        )

    def _create_read_file_tool(self) -> StructuredTool:
        """Read file with smart chunking and cross-stage access."""

        class ReadFileInput(BaseModel):
            filename: str = Field(description="Name of the file to read")
            source: str = Field(
                default="requirements",
                description="Source: 'requirements' (BRD) or 'design' (current stage)"
            )
            folder: str = Field(
                default="output",
                description="Folder: 'input' or 'output'"
            )
            lines: Optional[str] = Field(
                default=None,
                description="Optional line range, e.g., '1-50' for large files"
            )

        async def read_file(
            filename: str,
            source: str = "requirements",
            folder: str = "output",
            lines: Optional[str] = None
        ) -> Dict[str, Any]:
            """Read file with intelligent handling of large files."""
            try:
                github = await get_github_service(self.project_id)
                branch = github.default_branch

                # Determine the path based on source
                if source == "requirements":
                    path = f".conveyor/requirements_gathering/output/{filename}"
                else:
                    path = f".conveyor/{self.stage}/{folder}/{filename}"

                file_obj = await github.get_file(path, branch)
                if not file_obj:
                    return {"ok": False, "error": f"File not found: {filename} in {source}/{folder}"}

                content = file_obj.content
                total_lines = content.count('\n') + 1
                content_size = len(content)

                # Handle line range requests
                if lines:
                    try:
                        parts = lines.split('-')
                        start = int(parts[0]) - 1
                        end = int(parts[1]) if len(parts) > 1 else start + 1
                        file_lines = content.split('\n')
                        selected = file_lines[start:end]
                        content = '\n'.join(selected)
                        return {
                            "ok": True,
                            "filename": filename,
                            "source": source,
                            "content": content,
                            "lines_shown": f"{start+1}-{min(end, len(file_lines))}",
                            "total_lines": total_lines
                        }
                    except (ValueError, IndexError):
                        pass

                # For large files, provide summary + excerpts
                if content_size > 15000:
                    file_lines = content.split('\n')
                    head = '\n'.join(file_lines[:40])
                    tail = '\n'.join(file_lines[-20:])
                    truncated = len(file_lines) - 60

                    compressed_content = f"""{head}

... [{truncated} lines not shown - use lines='41-{len(file_lines)-20}' to read more] ...

{tail}"""

                    return {
                        "ok": True,
                        "filename": filename,
                        "source": source,
                        "content": compressed_content,
                        "total_lines": total_lines,
                        "truncated": True,
                        "hint": "Large file. Use lines='X-Y' to read specific sections."
                    }

                return {
                    "ok": True,
                    "filename": filename,
                    "source": source,
                    "content": content,
                    "total_lines": total_lines,
                    "size": content_size
                }

            except Exception as e:
                return {"ok": False, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=read_file,
            name="read_file",
            description=(
                "Read a file. Use source='requirements' to read BRD from previous stage, "
                "source='design' for current stage. Use lines='X-Y' for large files."
            ),
            args_schema=ReadFileInput
        )

    def _create_edit_file_tool(self) -> StructuredTool:
        """Surgical edit for design documents."""

        class EditFileInput(BaseModel):
            filename: str = Field(description="Name of the file to edit")
            old_string: str = Field(
                description="Exact text to find and replace. Must be unique in file."
            )
            new_string: str = Field(
                description="Replacement text. Can be empty to delete."
            )
            folder: str = Field(
                default="output",
                description="Folder: 'input' or 'output'"
            )

        async def edit_file(
            filename: str,
            old_string: str,
            new_string: str,
            folder: str = "output"
        ) -> Dict[str, Any]:
            """Surgical edit - replace old_string with new_string."""
            try:
                github = await get_github_service(self.project_id)
                branch = github.default_branch
                path = f".conveyor/{self.stage}/{folder}/{filename}"

                # Read current content
                file_obj = await github.get_file(path, branch)
                if not file_obj:
                    return {
                        "ok": False,
                        "error": f"File not found: {filename}. Use write_file to create new files."
                    }

                content = file_obj.content

                # Check if old_string exists
                if old_string not in content:
                    if old_string.strip() in content:
                        return {
                            "ok": False,
                            "error": "old_string not found (exact match). Check whitespace. "
                                     "The stripped version exists - adjust to match exactly."
                        }
                    return {
                        "ok": False,
                        "error": f"old_string not found in {filename}."
                    }

                # Check uniqueness
                count = content.count(old_string)
                if count > 1:
                    return {
                        "ok": False,
                        "error": f"old_string appears {count} times. Include more context to match exactly once."
                    }

                # Perform replacement
                new_content = content.replace(old_string, new_string, 1)

                # Save back
                await github.create_or_update_file(
                    path=path,
                    content=new_content,
                    message=f"[Conveyor] Edit {filename}",
                    branch=branch,
                    sha=file_obj.sha
                )

                lines_removed = old_string.count('\n') + 1
                lines_added = new_string.count('\n') + 1

                return {
                    "ok": True,
                    "filename": filename,
                    "message": f"Successfully edited {filename}",
                    "lines_changed": f"-{lines_removed}/+{lines_added}"
                }

            except Exception as e:
                return {"ok": False, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=edit_file,
            name="edit_file",
            description=(
                "Make surgical edits to design documents. old_string must be UNIQUE. "
                "Include surrounding context if needed. Use for refining SDD sections."
            ),
            args_schema=EditFileInput
        )

    def _create_write_file_tool(self) -> StructuredTool:
        """Write new design documents."""

        class WriteFileInput(BaseModel):
            filename: str = Field(description="Name of the file to create")
            content: str = Field(description="Content to write")
            folder: str = Field(
                default="output",
                description="Folder: usually 'output' for design docs"
            )

        async def write_file(
            filename: str,
            content: str,
            folder: str = "output"
        ) -> Dict[str, Any]:
            """Write a new design document."""
            try:
                github = await get_github_service(self.project_id)
                branch = github.default_branch

                await github.ensure_conveyor_folder(branch)

                await github.save_stage_artifact(
                    stage=self.stage,
                    file_name=filename,
                    content=content,
                    branch=branch,
                    artifact_type=folder
                )

                # Record in database
                db = get_database_service()
                github_path = f".conveyor/{self.stage}/{folder}/{filename}"
                await db.add_artifact(
                    project_id=self.project_id,
                    stage=self.stage,
                    file_type=folder,
                    file_name=filename,
                    github_path=github_path
                )

                return {
                    "ok": True,
                    "filename": filename,
                    "message": f"Successfully wrote {filename}",
                    "path": github_path,
                    "size": len(content),
                    "lines": content.count('\n') + 1
                }

            except Exception as e:
                return {"ok": False, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=write_file,
            name="write_file",
            description=(
                "Create a new design document (SDD, ERD, Integration Design). "
                "For modifications, use edit_file for surgical edits."
            ),
            args_schema=WriteFileInput
        )


def get_solution_design_tools(project_id: str, stage: str) -> List[StructuredTool]:
    """Factory function to get Solution Design tools."""
    factory = SolutionDesignToolsFactory(project_id=project_id, stage=stage)
    return factory.get_tools()
