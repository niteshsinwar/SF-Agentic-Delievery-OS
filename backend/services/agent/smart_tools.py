"""
Smart Tools - Claude Code-level file operations.

Provides intelligent file tools that work with GitHub API:
- read_file: Smart chunking for large files
- edit_file: Surgical old_string → new_string edits (like Claude Code Edit tool)
- write_file: For creating new files only
- list_files: List files with metadata

Key differences from basic tools:
1. edit_file does surgical edits, not full file replacement
2. read_file compresses large files intelligently
3. All operations include context-aware error messages
"""

from typing import Dict, Any, List, Optional
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from services.github import get_github_service
from services.database import get_database_service


class SmartToolsFactory:
    """
    Factory for creating Claude Code-level smart tools.

    All tools are GitHub API-backed, no local filesystem.
    """

    def __init__(
        self,
        project_id: str,
        stage: str,
        branch: Optional[str] = None,
        context_manager: Optional[Any] = None  # For result compression
    ):
        self.project_id = project_id
        self.stage = stage
        self.branch = branch
        self.context_manager = context_manager

    def get_tools(self) -> List[StructuredTool]:
        """Get all smart tools."""
        return [
            self._create_list_files_tool(),
            self._create_read_file_tool(),
            self._create_edit_file_tool(),
            self._create_write_file_tool(),
        ]

    def _create_list_files_tool(self) -> StructuredTool:
        """List files in input or output folder."""

        class ListFilesInput(BaseModel):
            folder: str = Field(
                default="input",
                description="Folder to list: 'input' or 'output'"
            )

        async def list_files(folder: str = "input") -> Dict[str, Any]:
            """List files in the specified folder on GitHub."""
            try:
                github = await get_github_service(self.project_id)
                branch = self.branch or github.default_branch
                files = await github.get_stage_artifacts(self.stage, branch, folder)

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
                    "folder": folder,
                    "files": result,
                    "count": len(result)
                }
            except Exception as e:
                return {
                    "ok": True,
                    "folder": folder,
                    "files": [],
                    "count": 0,
                    "note": f"No {folder} files found or folder doesn't exist.",
                    "error": str(e)
                }

        return StructuredTool.from_function(
            coroutine=list_files,
            name="list_files",
            description=(
                "List files in a folder. Use folder='input' to see uploaded documents, "
                "folder='output' to see generated files."
            ),
            args_schema=ListFilesInput
        )

    def _create_read_file_tool(self) -> StructuredTool:
        """Read file with smart chunking for large files."""

        class ReadFileInput(BaseModel):
            filename: str = Field(description="Name of the file to read")
            folder: str = Field(
                default="input",
                description="Folder: 'input' or 'output'"
            )
            lines: Optional[str] = Field(
                default=None,
                description="Optional line range to read, e.g., '1-50' or '100-150'. "
                            "Use this for large files to read specific sections."
            )

        async def read_file(
            filename: str,
            folder: str = "input",
            lines: Optional[str] = None
        ) -> Dict[str, Any]:
            """Read file with intelligent handling of large files."""
            try:
                github = await get_github_service(self.project_id)
                branch = self.branch or github.default_branch
                path = f".conveyor/{self.stage}/{folder}/{filename}"

                file_obj = await github.get_file(path, branch)
                if not file_obj:
                    return {"ok": False, "error": f"File not found: {filename}"}

                content = file_obj.content
                total_lines = content.count('\n') + 1
                content_size = len(content)

                # Handle line range requests
                if lines:
                    try:
                        parts = lines.split('-')
                        start = int(parts[0]) - 1  # Convert to 0-indexed
                        end = int(parts[1]) if len(parts) > 1 else start + 1

                        file_lines = content.split('\n')
                        selected = file_lines[start:end]
                        content = '\n'.join(selected)

                        return {
                            "ok": True,
                            "filename": filename,
                            "content": content,
                            "lines_shown": f"{start+1}-{min(end, len(file_lines))}",
                            "total_lines": total_lines
                        }
                    except (ValueError, IndexError):
                        pass  # Fall through to full read

                # For large files, provide summary + head + tail
                if content_size > 15000:  # ~3750 tokens
                    file_lines = content.split('\n')

                    # Structure analysis for code files
                    structure_info = self._analyze_file_structure(content, filename)

                    # Keep first 30 and last 20 lines
                    head = '\n'.join(file_lines[:30])
                    tail = '\n'.join(file_lines[-20:])
                    truncated = len(file_lines) - 50

                    compressed_content = f"""{head}

... [{truncated} lines not shown - use lines='31-{len(file_lines)-20}' to read middle sections] ...

{tail}"""

                    return {
                        "ok": True,
                        "filename": filename,
                        "content": compressed_content,
                        "total_lines": total_lines,
                        "total_size": content_size,
                        "truncated": True,
                        "structure": structure_info,
                        "hint": "File is large. Use lines='X-Y' parameter to read specific sections."
                    }

                return {
                    "ok": True,
                    "filename": filename,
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
                "Read a file's contents. For large files, automatically shows beginning and end "
                "with structure info. Use lines='X-Y' to read specific line ranges."
            ),
            args_schema=ReadFileInput
        )

    def _analyze_file_structure(self, content: str, filename: str) -> Dict[str, Any]:
        """Analyze file structure for context."""
        import re

        ext = filename.split('.')[-1].lower() if '.' in filename else ''
        structure = {"type": ext}

        if ext in ['md', 'markdown']:
            # Extract headers
            headers = re.findall(r'^(#{1,3})\s+(.+)$', content, re.MULTILINE)
            structure["headers"] = [h[1] for h in headers[:10]]

        elif ext in ['py', 'python']:
            # Extract class/function definitions
            classes = re.findall(r'^class\s+(\w+)', content, re.MULTILINE)
            functions = re.findall(r'^def\s+(\w+)', content, re.MULTILINE)
            structure["classes"] = classes[:10]
            structure["functions"] = functions[:15]

        elif ext in ['apex', 'cls', 'trigger']:
            # Salesforce Apex
            classes = re.findall(r'(?:public|private|global)\s+class\s+(\w+)', content)
            methods = re.findall(r'(?:public|private|global|protected)\s+(?:static\s+)?(?:\w+)\s+(\w+)\s*\(', content)
            structure["classes"] = classes[:10]
            structure["methods"] = methods[:15]

        elif ext == 'json':
            try:
                import json as json_lib
                data = json_lib.loads(content)
                if isinstance(data, dict):
                    structure["top_keys"] = list(data.keys())[:10]
                elif isinstance(data, list):
                    structure["array_length"] = len(data)
            except:
                pass

        return structure

    def _create_edit_file_tool(self) -> StructuredTool:
        """
        Surgical edit tool - like Claude Code's Edit.

        Uses old_string → new_string replacement instead of full file rewrite.
        """

        class EditFileInput(BaseModel):
            filename: str = Field(description="Name of the file to edit")
            folder: str = Field(
                default="output",
                description="Folder: 'input' or 'output'. Usually 'output' for edits."
            )
            old_string: str = Field(
                description="The exact text to find and replace. Must be unique in the file."
            )
            new_string: str = Field(
                description="The text to replace old_string with. Can be empty to delete."
            )

        async def edit_file(
            filename: str,
            old_string: str,
            new_string: str,
            folder: str = "output"
        ) -> Dict[str, Any]:
            """
            Surgical edit - replace old_string with new_string.

            Requirements:
            - old_string must exist in the file
            - old_string must be unique (appear exactly once)
            - Preserves rest of file unchanged
            """
            try:
                github = await get_github_service(self.project_id)
                branch = self.branch or github.default_branch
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
                    # Try to help with common issues
                    if old_string.strip() in content:
                        return {
                            "ok": False,
                            "error": "old_string not found (exact match). Check for whitespace differences. "
                                     "The stripped version was found - adjust your old_string to match exactly."
                        }
                    return {
                        "ok": False,
                        "error": f"old_string not found in {filename}. Verify the exact text exists in the file."
                    }

                # Check uniqueness
                count = content.count(old_string)
                if count > 1:
                    return {
                        "ok": False,
                        "error": f"old_string appears {count} times in {filename}. "
                                 "Make old_string more specific by including surrounding context to match exactly once."
                    }

                # Perform replacement
                new_content = content.replace(old_string, new_string, 1)

                # Save back to GitHub
                await github.create_or_update_file(
                    path=path,
                    content=new_content,
                    message=f"[Conveyor] Edit {filename}",
                    branch=branch,
                    sha=file_obj.sha
                )

                # Calculate change stats
                lines_removed = old_string.count('\n') + 1
                lines_added = new_string.count('\n') + 1

                return {
                    "ok": True,
                    "filename": filename,
                    "message": f"Successfully edited {filename}",
                    "lines_changed": f"-{lines_removed}/+{lines_added}",
                    "edit_type": "delete" if not new_string else "replace"
                }

            except Exception as e:
                return {"ok": False, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=edit_file,
            name="edit_file",
            description=(
                "Make surgical edits to a file by replacing old_string with new_string. "
                "old_string must be UNIQUE in the file. Include surrounding context if needed. "
                "Use write_file for new files, edit_file for modifying existing files."
            ),
            args_schema=EditFileInput
        )

    def _create_write_file_tool(self) -> StructuredTool:
        """Write new file or overwrite existing."""

        class WriteFileInput(BaseModel):
            filename: str = Field(description="Name of the file to create")
            content: str = Field(description="Content to write to the file")
            folder: str = Field(
                default="output",
                description="Folder to write to. Usually 'output'."
            )

        async def write_file(
            filename: str,
            content: str,
            folder: str = "output"
        ) -> Dict[str, Any]:
            """
            Write a new file or completely overwrite existing.

            For modifications to existing files, prefer edit_file for surgical edits.
            """
            try:
                github = await get_github_service(self.project_id)
                branch = self.branch or github.default_branch

                # Ensure .conveyor folder exists
                await github.ensure_conveyor_folder(branch)

                # Save the artifact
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
                "Create a new file or completely overwrite an existing one. "
                "For modifying existing files, prefer edit_file for surgical edits."
            ),
            args_schema=WriteFileInput
        )


def get_smart_tools(
    project_id: str,
    stage: str,
    branch: Optional[str] = None,
    context_manager: Optional[Any] = None
) -> List[StructuredTool]:
    """Factory function to get smart tools for a project/stage."""
    factory = SmartToolsFactory(
        project_id=project_id,
        stage=stage,
        branch=branch,
        context_manager=context_manager
    )
    return factory.get_tools()
