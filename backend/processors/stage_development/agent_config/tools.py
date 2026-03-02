"""
Development Stage Tools (GitHub API-Driven)

Generic file CRUD operations via GitHub API.
All changes are committed directly to the feature branch.

Tools:
- read_file: Read file content
- write_file: Create or update a file (auto-commit)
- list_files: List files in a directory
- search_files: Search for files by name pattern
- delete_file: Delete a file
- read_lines: Read specific lines from a file
- edit_lines: Edit specific lines in a file
"""

from typing import Optional, List
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from services.github import get_github_service


# ═══════════════════════════════════════════════════════════════════════════════
# TOOL INPUT SCHEMAS
# ═══════════════════════════════════════════════════════════════════════════════

class ReadFileInput(BaseModel):
    file_path: str = Field(description="Path to the file (e.g., 'src/components/App.js' or 'force-app/main/default/classes/Handler.cls')")


class WriteFileInput(BaseModel):
    file_path: str = Field(description="Path to the file to create or update")
    content: str = Field(description="Full file content to write")
    commit_message: Optional[str] = Field(default=None, description="Commit message (auto-generated if not provided)")


class ListFilesInput(BaseModel):
    directory: str = Field(default=".", description="Directory path to list (e.g., 'src', 'force-app/main/default/classes')")
    pattern: Optional[str] = Field(default=None, description="Filter by file extension or pattern (e.g., 'cls', 'js', 'xml')")


class SearchFilesInput(BaseModel):
    query: str = Field(description="Search query - filename or pattern to search for (e.g., 'Account', '*.cls', 'Test')")
    directory: Optional[str] = Field(default=None, description="Directory to search in (searches entire repo if not specified)")


class DeleteFileInput(BaseModel):
    file_path: str = Field(description="Path to the file to delete")
    commit_message: Optional[str] = Field(default=None, description="Commit message for deletion")


class ReadLinesInput(BaseModel):
    file_path: str = Field(description="Path to the file")
    start_line: int = Field(description="Starting line number (1-indexed)")
    end_line: Optional[int] = Field(default=None, description="Ending line number (inclusive). If not provided, reads only start_line")


class EditLinesInput(BaseModel):
    file_path: str = Field(description="Path to the file to edit")
    start_line: int = Field(description="Starting line number to replace (1-indexed)")
    end_line: int = Field(description="Ending line number to replace (inclusive)")
    new_content: str = Field(description="New content to replace the specified lines with")
    commit_message: Optional[str] = Field(default=None, description="Commit message for the edit")


class EditFileInput(BaseModel):
    file_path: str = Field(description="Path to the file to edit")
    old_string: str = Field(description="Exact text to replace (must be unique in file)")
    new_string: str = Field(description="Replacement text")
    commit_message: Optional[str] = Field(default=None, description="Commit message for the edit")


class UpdateArchitectureInput(BaseModel):
    section: str = Field(description="Section name (e.g., 'Objects & Fields', 'Apex Classes', 'Notes for Next Session')")
    content: str = Field(description="New content for the section (markdown table or text)")


# ═══════════════════════════════════════════════════════════════════════════════
# TOOL IMPLEMENTATIONS
# ═══════════════════════════════════════════════════════════════════════════════

async def read_file(
    file_path: str,
    project_id: str,
    branch: str
) -> str:
    """Read a file from the repository."""
    try:
        github = await get_github_service(project_id)
        file_data = await github.get_file(file_path, branch)

        if file_data is None:
            return f"❌ File not found: {file_path}"

        content = file_data.content
        lines = content.split('\n')

        # Add line numbers for easier reference
        numbered_lines = [f"{i+1:4d} | {line}" for i, line in enumerate(lines)]

        return f"=== {file_path} ({len(lines)} lines) ===\n" + "\n".join(numbered_lines)
    except Exception as e:
        return f"❌ Error reading file: {str(e)}"


async def write_file(
    file_path: str,
    content: str,
    project_id: str,
    branch: str,
    commit_message: Optional[str] = None
) -> str:
    """Create or update a file in the repository."""
    try:
        github = await get_github_service(project_id)

        # Check if file exists to determine action
        existing = await github.get_file(file_path, branch)
        action = "Update" if existing else "Create"

        # Generate commit message if not provided
        if not commit_message:
            file_name = file_path.split("/")[-1]
            commit_message = f"[AI] {action} {file_name}"

        result = await github.create_or_update_file(
            path=file_path,
            content=content,
            message=commit_message,
            branch=branch
        )

        sha = result.get("commit", {}).get("sha", "")[:8]
        line_count = len(content.split('\n'))
        return f"✅ {action}d: {file_path} ({line_count} lines)\nCommit: {sha}\nBranch: {branch}"
    except Exception as e:
        return f"❌ Error writing file: {str(e)}"


async def list_files(
    directory: str,
    project_id: str,
    branch: str,
    pattern: Optional[str] = None
) -> str:
    """List files in a directory."""
    try:
        github = await get_github_service(project_id)

        # Normalize directory path
        if directory in [".", "", "/"]:
            directory = ""

        files = await github.list_files(directory or "", branch, recursive=True)

        if not files:
            return f"📁 No files found in '{directory or 'root'}'"

        # Filter by pattern if specified
        if pattern:
            if pattern.startswith("*."):
                ext = pattern[2:]
                files = [f for f in files if f.get("path", "").endswith(f".{ext}")]
            else:
                files = [f for f in files if pattern.lower() in f.get("path", "").lower()]

        # Separate dirs and files
        dirs = []
        file_list = []

        for f in files:
            path = f.get("path", "")
            if f.get("type") == "tree":
                dirs.append(f"  📁 {path}/")
            elif f.get("type") == "blob":
                size = f.get("size", 0)
                size_str = f"{size:,} bytes" if size < 1024 else f"{size/1024:.1f} KB"
                file_list.append(f"  📄 {path} ({size_str})")

        if not dirs and not file_list:
            return f"📁 No matching files in '{directory or 'root'}'" + (f" with pattern '{pattern}'" if pattern else "")

        output = [f"📁 {directory or 'root'}/"]
        if dirs:
            output.append(f"\nDirectories ({len(dirs)}):")
            output.extend(dirs[:20])
            if len(dirs) > 20:
                output.append(f"  ... and {len(dirs) - 20} more directories")

        if file_list:
            output.append(f"\nFiles ({len(file_list)}):")
            output.extend(file_list[:30])
            if len(file_list) > 30:
                output.append(f"  ... and {len(file_list) - 30} more files")

        return "\n".join(output)
    except Exception as e:
        return f"❌ Error listing files: {str(e)}"


async def search_files(
    query: str,
    project_id: str,
    branch: str,
    directory: Optional[str] = None
) -> str:
    """Search for files by name pattern."""
    try:
        github = await get_github_service(project_id)

        # List all files from root or specified directory
        search_dir = directory or ""
        all_files = await github.list_files(search_dir, branch, recursive=True)

        if not all_files:
            return f"No files found to search"

        # Filter files matching the query
        query_lower = query.lower()
        matches = []

        for f in all_files:
            if f.get("type") != "blob":
                continue
            path = f.get("path", "")
            filename = path.split("/")[-1].lower()

            # Match by various criteria
            if query_lower in filename or query_lower in path.lower():
                matches.append(path)
            # Handle glob patterns
            elif query.startswith("*"):
                if filename.endswith(query[1:].lower()):
                    matches.append(path)
            elif query.endswith("*"):
                if filename.startswith(query[:-1].lower()):
                    matches.append(path)

        if not matches:
            return f"🔍 No files found matching '{query}'" + (f" in {directory}" if directory else "")

        output = [f"🔍 Found {len(matches)} file(s) matching '{query}':"]
        for path in matches[:25]:
            output.append(f"  📄 {path}")

        if len(matches) > 25:
            output.append(f"  ... and {len(matches) - 25} more matches")

        return "\n".join(output)
    except Exception as e:
        return f"❌ Error searching files: {str(e)}"


async def delete_file(
    file_path: str,
    project_id: str,
    branch: str,
    commit_message: Optional[str] = None
) -> str:
    """Delete a file from the repository."""
    try:
        github = await get_github_service(project_id)

        # Check if file exists
        existing = await github.get_file(file_path, branch)
        if not existing:
            return f"❌ File not found: {file_path}"

        file_name = file_path.split("/")[-1]
        message = commit_message or f"[AI] Delete {file_name}"

        success = await github.delete_file(
            path=file_path,
            message=message,
            branch=branch
        )

        if success:
            return f"✅ Deleted: {file_path}"
        else:
            return f"❌ Failed to delete: {file_path}"
    except Exception as e:
        return f"❌ Error deleting file: {str(e)}"


async def read_lines(
    file_path: str,
    start_line: int,
    project_id: str,
    branch: str,
    end_line: Optional[int] = None
) -> str:
    """Read specific lines from a file."""
    try:
        github = await get_github_service(project_id)
        file_data = await github.get_file(file_path, branch)

        if file_data is None:
            return f"❌ File not found: {file_path}"

        lines = file_data.content.split('\n')
        total_lines = len(lines)

        # Validate line numbers
        if start_line < 1 or start_line > total_lines:
            return f"❌ Invalid start_line {start_line}. File has {total_lines} lines."

        end = end_line if end_line else start_line
        if end < start_line or end > total_lines:
            return f"❌ Invalid end_line {end}. File has {total_lines} lines."

        # Extract requested lines (convert to 0-indexed)
        selected = lines[start_line - 1:end]

        # Format with line numbers
        numbered = [f"{start_line + i:4d} | {line}" for i, line in enumerate(selected)]

        return f"=== {file_path} (lines {start_line}-{end} of {total_lines}) ===\n" + "\n".join(numbered)
    except Exception as e:
        return f"❌ Error reading lines: {str(e)}"


async def edit_lines(
    file_path: str,
    start_line: int,
    end_line: int,
    new_content: str,
    project_id: str,
    branch: str,
    commit_message: Optional[str] = None
) -> str:
    """Edit specific lines in a file."""
    try:
        github = await get_github_service(project_id)
        file_data = await github.get_file(file_path, branch)

        if file_data is None:
            return f"❌ File not found: {file_path}"

        lines = file_data.content.split('\n')
        total_lines = len(lines)

        # Validate line numbers
        if start_line < 1 or start_line > total_lines:
            return f"❌ Invalid start_line {start_line}. File has {total_lines} lines."
        if end_line < start_line or end_line > total_lines:
            return f"❌ Invalid end_line {end_line}. File has {total_lines} lines."

        # Show what will be replaced
        old_lines = lines[start_line - 1:end_line]

        # Replace the lines
        new_lines = new_content.split('\n')
        lines = lines[:start_line - 1] + new_lines + lines[end_line:]

        # Write back
        updated_content = '\n'.join(lines)

        file_name = file_path.split("/")[-1]
        message = commit_message or f"[AI] Edit {file_name} (lines {start_line}-{end_line})"

        result = await github.create_or_update_file(
            path=file_path,
            content=updated_content,
            message=message,
            branch=branch
        )

        sha = result.get("commit", {}).get("sha", "")[:8]

        return f"""✅ Edited {file_path} (lines {start_line}-{end_line})

**Replaced {len(old_lines)} line(s) with {len(new_lines)} line(s)**

Commit: {sha}
Branch: {branch}"""
    except Exception as e:
        return f"❌ Error editing lines: {str(e)}"


# ═══════════════════════════════════════════════════════════════════════════════
# SURGICAL EDIT (old_string → new_string)
# ═══════════════════════════════════════════════════════════════════════════════

async def edit_file(
    file_path: str,
    old_string: str,
    new_string: str,
    project_id: str,
    branch: str,
    commit_message: Optional[str] = None
) -> str:
    """Surgical edit - replace old_string with new_string (must be unique)."""
    try:
        github = await get_github_service(project_id)
        file_data = await github.get_file(file_path, branch)

        if file_data is None:
            return f"❌ File not found: {file_path}. Use write_file to create new files."

        content = file_data.content

        # Check if old_string exists
        if old_string not in content:
            if old_string.strip() in content:
                return "❌ old_string not found (exact match). Check whitespace - the stripped version exists."
            return f"❌ old_string not found in {file_path}"

        # Check uniqueness
        count = content.count(old_string)
        if count > 1:
            return f"❌ old_string appears {count} times. Include more context to match exactly once."

        # Perform replacement
        new_content = content.replace(old_string, new_string, 1)

        file_name = file_path.split("/")[-1]
        message = commit_message or f"[AI] Edit {file_name}"

        result = await github.create_or_update_file(
            path=file_path,
            content=new_content,
            message=message,
            branch=branch,
            sha=file_data.sha
        )

        sha = result.get("commit", {}).get("sha", "")[:8]
        lines_removed = old_string.count('\n') + 1
        lines_added = new_string.count('\n') + 1

        return f"✅ Edited {file_path} (-{lines_removed}/+{lines_added} lines)\nCommit: {sha}\nBranch: {branch}"
    except Exception as e:
        return f"❌ Error editing file: {str(e)}"


# ═══════════════════════════════════════════════════════════════════════════════
# ARCHITECTURE DOC TOOLS
# ═══════════════════════════════════════════════════════════════════════════════

ARCHITECTURE_PATH = ".conveyor/development/output/ARCHITECTURE.md"

ARCHITECTURE_TEMPLATE = """# Project Architecture

> This document is maintained by Development agents across sessions.
> Read it to understand current state. Update it after making changes.

## Last Updated
- **Session**: {date}
- **Ticket**: {ticket_id}

## Objects & Fields

| Object | Type | Purpose | Key Fields |
|--------|------|---------|------------|
| (Add custom objects here) |

## Apex Classes

| Class | Type | Purpose | Dependencies |
|-------|------|---------|--------------|
| (Add Apex classes here) |

## Triggers

| Trigger | Object | Events | Handler |
|---------|--------|--------|---------|
| (Add triggers here) |

## LWC Components

| Component | Purpose | Used On | Data Source |
|-----------|---------|---------|-------------|
| (Add LWC components here) |

## Flows

| Flow | Type | Object | Purpose |
|------|------|--------|---------|
| (Add flows here) |

## Validation Rules

| Rule | Object | Condition | Error Message |
|------|--------|-----------|---------------|
| (Add validation rules here) |

## Integration Points

| System | Direction | Method | Purpose |
|--------|-----------|--------|---------|
| (Add integrations here) |

## Architecture Decisions

### Decision Log
| Date | Decision | Rationale |
|------|----------|-----------|
| (Log key decisions here) |

## Notes for Next Session
- (Add context for continuity)
"""


async def read_architecture(project_id: str, branch: str) -> str:
    """Read the shared ARCHITECTURE.md document."""
    try:
        github = await get_github_service(project_id)
        file_data = await github.get_file(ARCHITECTURE_PATH, branch)

        if file_data is None:
            return f"📋 ARCHITECTURE.md not found. It will be created when you update it."

        return f"📋 **ARCHITECTURE.md**\n\n{file_data.content}"
    except Exception as e:
        return f"❌ Error reading architecture: {str(e)}"


async def update_architecture(
    section: str,
    content: str,
    project_id: str,
    branch: str,
    ticket_id: Optional[str] = None
) -> str:
    """Update a section in ARCHITECTURE.md or create it if it doesn't exist."""
    try:
        from datetime import datetime

        github = await get_github_service(project_id)
        file_data = await github.get_file(ARCHITECTURE_PATH, branch)

        if file_data is None:
            # Create new architecture doc
            arch_content = ARCHITECTURE_TEMPLATE.format(
                date=datetime.now().strftime("%Y-%m-%d %H:%M"),
                ticket_id=ticket_id or "Initial"
            )
            existing_sha = None
        else:
            arch_content = file_data.content
            existing_sha = file_data.sha

        # Find and update the section
        section_header = f"## {section}"
        if section_header in arch_content:
            # Find section boundaries
            start = arch_content.index(section_header)
            # Find next ## or end of file
            next_section = arch_content.find("\n## ", start + len(section_header))
            if next_section == -1:
                next_section = len(arch_content)

            # Replace section content
            new_arch = (
                arch_content[:start] +
                f"{section_header}\n\n{content}\n\n" +
                arch_content[next_section:]
            )
        else:
            # Append new section
            new_arch = arch_content + f"\n\n{section_header}\n\n{content}\n"

        # Update last modified
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        if "## Last Updated" in new_arch:
            import re
            new_arch = re.sub(
                r"- \*\*Session\*\*:.*",
                f"- **Session**: {now}",
                new_arch
            )
            if ticket_id:
                new_arch = re.sub(
                    r"- \*\*Ticket\*\*:.*",
                    f"- **Ticket**: {ticket_id}",
                    new_arch
                )

        # Ensure folder exists
        await github.ensure_conveyor_folder(branch)

        # Save
        result = await github.create_or_update_file(
            path=ARCHITECTURE_PATH,
            content=new_arch,
            message=f"[AI] Update ARCHITECTURE.md - {section}",
            branch=branch,
            sha=existing_sha
        )

        sha = result.get("commit", {}).get("sha", "")[:8]
        return f"✅ Updated ARCHITECTURE.md section '{section}'\nCommit: {sha}"
    except Exception as e:
        return f"❌ Error updating architecture: {str(e)}"


# ═══════════════════════════════════════════════════════════════════════════════
# TOOL FACTORY
# ═══════════════════════════════════════════════════════════════════════════════

def get_development_tools(
    project_id: str,
    branch: str,
    ticket_id: Optional[str] = None
) -> List[StructuredTool]:
    """
    Get all development tools configured for a specific project and branch.

    Args:
        project_id: Project ID for GitHub credentials
        branch: Feature branch to work on (e.g., 'feature/SCRUM-123')
        ticket_id: Optional ticket ID for architecture doc tracking

    Returns:
        List of file CRUD tools + architecture doc tools bound to the project/branch
    """

    # Wrap tools with project_id and branch
    async def _read_file(file_path: str) -> str:
        return await read_file(file_path, project_id, branch)

    async def _write_file(file_path: str, content: str, commit_message: Optional[str] = None) -> str:
        return await write_file(file_path, content, project_id, branch, commit_message)

    async def _list_files(directory: str = ".", pattern: Optional[str] = None) -> str:
        return await list_files(directory, project_id, branch, pattern)

    async def _search_files(query: str, directory: Optional[str] = None) -> str:
        return await search_files(query, project_id, branch, directory)

    async def _delete_file(file_path: str, commit_message: Optional[str] = None) -> str:
        return await delete_file(file_path, project_id, branch, commit_message)

    async def _read_lines(file_path: str, start_line: int, end_line: Optional[int] = None) -> str:
        return await read_lines(file_path, start_line, project_id, branch, end_line)

    async def _edit_lines(file_path: str, start_line: int, end_line: int, new_content: str, commit_message: Optional[str] = None) -> str:
        return await edit_lines(file_path, start_line, end_line, new_content, project_id, branch, commit_message)

    async def _edit_file(file_path: str, old_string: str, new_string: str, commit_message: Optional[str] = None) -> str:
        return await edit_file(file_path, old_string, new_string, project_id, branch, commit_message)

    async def _read_architecture() -> str:
        return await read_architecture(project_id, branch)

    async def _update_architecture(section: str, content: str) -> str:
        return await update_architecture(section, content, project_id, branch, ticket_id)

    return [
        StructuredTool.from_function(
            coroutine=_read_file,
            name="read_file",
            description="Read the entire content of a file with line numbers. Use this to view any file in the repository.",
            args_schema=ReadFileInput
        ),
        StructuredTool.from_function(
            coroutine=_write_file,
            name="write_file",
            description="Create a new file or completely replace an existing file's content. Changes are automatically committed.",
            args_schema=WriteFileInput
        ),
        StructuredTool.from_function(
            coroutine=_list_files,
            name="list_files",
            description="List files and directories in a path. Use pattern to filter by extension (e.g., 'js', 'cls').",
            args_schema=ListFilesInput
        ),
        StructuredTool.from_function(
            coroutine=_search_files,
            name="search_files",
            description="Search for files by name or pattern across the repository. Supports wildcards like '*.cls' or 'Account*'.",
            args_schema=SearchFilesInput
        ),
        StructuredTool.from_function(
            coroutine=_delete_file,
            name="delete_file",
            description="Delete a file from the repository. The deletion is committed to the branch.",
            args_schema=DeleteFileInput
        ),
        StructuredTool.from_function(
            coroutine=_read_lines,
            name="read_lines",
            description="Read specific lines from a file. Useful for viewing a portion of a large file.",
            args_schema=ReadLinesInput
        ),
        StructuredTool.from_function(
            coroutine=_edit_lines,
            name="edit_lines",
            description="Edit specific lines in a file by replacing them with new content. More precise than rewriting the entire file.",
            args_schema=EditLinesInput
        ),
        StructuredTool.from_function(
            coroutine=_edit_file,
            name="edit_file",
            description="Surgical edit: replace old_string with new_string. old_string must be UNIQUE in the file. Include surrounding context if needed.",
            args_schema=EditFileInput
        ),
        StructuredTool.from_function(
            coroutine=_read_architecture,
            name="read_architecture",
            description="Read ARCHITECTURE.md - the shared doc tracking current codebase state. Read this at session start!"
        ),
        StructuredTool.from_function(
            coroutine=_update_architecture,
            name="update_architecture",
            description="Update a section in ARCHITECTURE.md. Use after making significant changes to document what was built.",
            args_schema=UpdateArchitectureInput
        ),
    ]
