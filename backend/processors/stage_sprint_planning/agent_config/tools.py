"""
Tools for Sprint Planning Agent (SaaS Version)

Uses GitHubAPIService for reading designs and JiraService for creating tickets.
"""

from typing import Dict, Any, List, Optional
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from services.github import get_github_service
from services.jira import get_jira_service

class SprintPlanningToolsFactory:
    """
    Factory for creating SaaS-backed Sprint Planning tools.
    """

    def __init__(self, project_id: str, stage: str):
        self.project_id = project_id
        self.stage = stage

    def get_tools(self) -> List[StructuredTool]:
        return [
            # File tools
            self._create_list_files_tool(),
            self._create_read_file_tool(),
            self._create_write_output_file_tool(),
            self._create_edit_file_tool(),
            # Ticket tools
            self._create_create_ticket_tool(),
            self._create_create_batch_tickets_tool(),
            self._create_update_ticket_tool(),
            self._create_delete_ticket_tool(),
            self._create_list_tickets_tool(),
            self._create_get_ticket_stats_tool(),
        ]

    # ========== SMART FILE TOOLS ==========

    def _create_list_files_tool(self) -> StructuredTool:
        """Unified file listing across stages."""

        class ListFilesInput(BaseModel):
            source: str = Field(
                default="design",
                description="Source: 'requirements', 'design', or 'planning'"
            )
            folder: str = Field(
                default="output",
                description="Folder: 'input' or 'output'"
            )

        async def list_files(source: str = "design", folder: str = "output") -> Dict[str, Any]:
            try:
                github = await get_github_service(self.project_id)
                branch = github.default_branch

                stage_map = {
                    "requirements": "requirements_gathering",
                    "design": "solution_design",
                    "planning": self.stage
                }
                stage_name = stage_map.get(source, self.stage)

                files = await github.get_stage_artifacts(stage_name, branch, folder)
                result = [{"name": f["path"].split("/")[-1], "size": f.get("size", 0)}
                         for f in files if f.get("type") == "blob"]
                return {"ok": True, "source": source, "folder": folder, "files": result, "count": len(result)}
            except Exception as e:
                return {"ok": True, "files": [], "count": 0, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=list_files,
            name="list_files",
            description="List files. source='design' for SDD, 'requirements' for BRD, 'planning' for current stage.",
            args_schema=ListFilesInput
        )

    def _create_read_file_tool(self) -> StructuredTool:
        """Read files from any stage with smart chunking."""

        class ReadFileInput(BaseModel):
            filename: str = Field(description="Name of the file to read")
            source: str = Field(default="design", description="Source: 'requirements', 'design', or 'planning'")
            folder: str = Field(default="output", description="Folder: 'input' or 'output'")
            lines: Optional[str] = Field(default=None, description="Line range, e.g., '1-50'")

        async def read_file(
            filename: str,
            source: str = "design",
            folder: str = "output",
            lines: Optional[str] = None
        ) -> Dict[str, Any]:
            try:
                github = await get_github_service(self.project_id)
                branch = github.default_branch

                stage_map = {
                    "requirements": "requirements_gathering",
                    "design": "solution_design",
                    "planning": self.stage
                }
                stage_name = stage_map.get(source, self.stage)
                path = f".conveyor/{stage_name}/{folder}/{filename}"

                file_obj = await github.get_file(path, branch)
                if not file_obj:
                    return {"ok": False, "error": f"File not found: {filename}"}

                content = file_obj.content
                total_lines = content.count('\n') + 1

                # Handle line range
                if lines:
                    try:
                        parts = lines.split('-')
                        start = int(parts[0]) - 1
                        end = int(parts[1]) if len(parts) > 1 else start + 1
                        file_lines = content.split('\n')
                        content = '\n'.join(file_lines[start:end])
                        return {"ok": True, "filename": filename, "content": content,
                                "lines_shown": f"{start+1}-{min(end, len(file_lines))}", "total_lines": total_lines}
                    except (ValueError, IndexError):
                        pass

                # Truncate large files
                if len(content) > 15000:
                    file_lines = content.split('\n')
                    head = '\n'.join(file_lines[:40])
                    tail = '\n'.join(file_lines[-20:])
                    content = f"{head}\n\n... [{len(file_lines)-60} lines truncated] ...\n\n{tail}"
                    return {"ok": True, "filename": filename, "content": content,
                            "truncated": True, "total_lines": total_lines}

                return {"ok": True, "filename": filename, "content": content, "size": len(content)}
            except Exception as e:
                return {"ok": False, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=read_file,
            name="read_file",
            description="Read file from requirements, design, or planning stage. Use source='design' for SDD.",
            args_schema=ReadFileInput
        )

    def _create_edit_file_tool(self) -> StructuredTool:
        """Surgical edit for planning documents."""

        class EditFileInput(BaseModel):
            filename: str = Field(description="Name of the file to edit")
            old_string: str = Field(description="Exact text to replace (must be unique)")
            new_string: str = Field(description="Replacement text")

        async def edit_file(filename: str, old_string: str, new_string: str) -> Dict[str, Any]:
            try:
                github = await get_github_service(self.project_id)
                branch = github.default_branch
                path = f".conveyor/{self.stage}/output/{filename}"

                file_obj = await github.get_file(path, branch)
                if not file_obj:
                    return {"ok": False, "error": f"File not found: {filename}"}

                content = file_obj.content
                if old_string not in content:
                    return {"ok": False, "error": "old_string not found in file"}

                count = content.count(old_string)
                if count > 1:
                    return {"ok": False, "error": f"old_string appears {count} times. Make it unique."}

                new_content = content.replace(old_string, new_string, 1)
                await github.create_or_update_file(
                    path=path, content=new_content,
                    message=f"[Conveyor] Edit {filename}",
                    branch=branch, sha=file_obj.sha
                )
                return {"ok": True, "message": f"Successfully edited {filename}"}
            except Exception as e:
                return {"ok": False, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=edit_file,
            name="edit_file",
            description="Surgical edit to planning documents. old_string must be unique.",
            args_schema=EditFileInput
        )

    def _create_write_output_file_tool(self) -> StructuredTool:
        class WriteFileInput(BaseModel):
            filename: str = Field(description="Name of the file to create")
            content: str = Field(description="Content to write")

        async def write_output_file(filename: str, content: str) -> Dict[str, Any]:
            try:
                github = await get_github_service(self.project_id)
                branch = github.default_branch
                
                await github.ensure_conveyor_folder(branch)

                await github.save_stage_artifact(
                    stage=self.stage,
                    file_name=filename,
                    content=content,
                    branch=branch,
                    artifact_type="output"
                )
                
                from services.database import get_database_service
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
            description="Write sprint planning documents or backlog summaries to the output folder.",
            args_schema=WriteFileInput
        )

    # ========== TICKET TOOLS ==========

    def _create_create_ticket_tool(self) -> StructuredTool:
        class CreateTicketInput(BaseModel):
            title: str = Field(description="Title of the ticket")
            description: str = Field(description="Detailed description of the development task")
            type: str = Field(description="Type: task, story, bug. Default: task", default="task")
            priority: str = Field(description="Priority: low, medium, high, critical. Default: medium", default="medium")
            story_points: int = Field(description="Estimated story points (1-13). Default: 3", default=3)
            labels: List[str] = Field(description="Labels/tags for the ticket", default_factory=list)

        async def create_ticket(
            title: str,
            description: str,
            type: str = "task",
            priority: str = "medium",
            story_points: int = 3,
            labels: List[str] = None
        ) -> Dict[str, Any]:
            try:
                jira = get_jira_service(self.project_id)
                
                # Append story points to description since Jira REST doesn't have a standard field for it unless queried by customfield ID
                if story_points:
                    description = f"[Story Points: {story_points}]\n\n{description}"
                
                # Normalize type
                issue_type_map = {"task": "Task", "story": "Story", "bug": "Bug", "epic": "Epic"}
                jira_type = issue_type_map.get(type.lower(), "Task")

                # Normalize priority
                priority_map = {"low": "Low", "medium": "Medium", "high": "High", "critical": "Highest"}
                jira_priority = priority_map.get(priority.lower(), "Medium")

                ticket = await jira.create_issue(
                    summary=title,
                    description=description,
                    issue_type=jira_type,
                    priority=jira_priority,
                    labels=labels or []
                )
                
                return {
                    "ok": True,
                    "ticketId": ticket.get("key"),
                    "title": title,
                    "storyPoints": story_points,
                    "message": f"Created Jira ticket {ticket.get('key')}: {title}"
                }
            except Exception as e:
                return {"ok": False, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=create_ticket,
            name="create_ticket",
            description="Create a single development ticket in Atlassian Jira.",
            args_schema=CreateTicketInput
        )

    def _create_create_batch_tickets_tool(self) -> StructuredTool:
        class TicketData(BaseModel):
            title: str
            description: str
            type: str = "task"
            priority: str = "medium"
            story_points: int = 3
            labels: List[str] = Field(default_factory=list)

        class CreateBatchTicketsInput(BaseModel):
            tickets: List[TicketData] = Field(description="List of tickets to create")

        async def create_batch_tickets(tickets: List[Dict]) -> Dict[str, Any]:
            try:
                jira = get_jira_service(self.project_id)
                created = []
                failed = []

                for t in tickets:
                    try:
                        title = t.get("title", "Untitled")
                        desc = t.get("description", "")
                        sp = t.get("story_points")
                        if sp:
                           desc = f"[Story Points: {sp}]\n\n{desc}"

                        issue_type_map = {"task": "Task", "story": "Story", "bug": "Bug", "epic": "Epic"}
                        jira_type = issue_type_map.get(str(t.get("type", "task")).lower(), "Task")

                        priority_map = {"low": "Low", "medium": "Medium", "high": "High", "critical": "Highest"}
                        jira_priority = priority_map.get(str(t.get("priority", "medium")).lower(), "Medium")

                        ticket = await jira.create_issue(
                            summary=title,
                            description=desc,
                            issue_type=jira_type,
                            priority=jira_priority,
                            labels=t.get("labels", [])
                        )
                        created.append({"ticketId": ticket.get("key"), "title": title})
                    except Exception as e:
                        failed.append({"title": t.get("title"), "error": str(e)})

                return {
                    "ok": True,
                    "created_count": len(created),
                    "failed_count": len(failed),
                    "created": created,
                    "failed": failed if failed else None
                }
            except Exception as e:
                return {"ok": False, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=create_batch_tickets,
            name="create_batch_tickets",
            description="Create multiple tickets at once in Jira.",
            args_schema=CreateBatchTicketsInput
        )

    def _create_update_ticket_tool(self) -> StructuredTool:
        class UpdateTicketInput(BaseModel):
            ticket_id: str = Field(description="Jira issue key (e.g., PROJ-123) to update")
            title: Optional[str] = Field(None, description="New title")
            description: Optional[str] = Field(None, description="New description")
            status: Optional[str] = Field(None, description="New status string")

        async def update_ticket(
            ticket_id: str,
            title: Optional[str] = None,
            description: Optional[str] = None,
            status: Optional[str] = None,
        ) -> Dict[str, Any]:
            try:
                jira = get_jira_service(self.project_id)
                await jira.update_issue(
                    issue_key=ticket_id,
                    summary=title,
                    description=description,
                    status=status
                )
                return {"ok": True, "message": f"Updated ticket {ticket_id} in Jira"}
            except Exception as e:
                return {"ok": False, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=update_ticket,
            name="update_ticket",
            description="Update an existing Jira ticket's details.",
            args_schema=UpdateTicketInput
        )

    def _create_delete_ticket_tool(self) -> StructuredTool:
        class DeleteTicketInput(BaseModel):
            ticket_id: str = Field(description="Jira ticket ID to delete")

        async def delete_ticket(ticket_id: str) -> Dict[str, Any]:
            try:
                jira = get_jira_service(self.project_id)
                success = await jira.delete_issue(ticket_id)
                if success:
                    return {"ok": True, "message": f"Deleted ticket {ticket_id} from Jira"}
                return {"ok": False, "error": f"Failed to delete ticket {ticket_id}"}
            except Exception as e:
                return {"ok": False, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=delete_ticket,
            name="delete_ticket",
            description="Delete a ticket in Jira.",
            args_schema=DeleteTicketInput
        )

    def _create_list_tickets_tool(self) -> StructuredTool:
        async def list_tickets() -> Dict[str, Any]:
            try:
                jira = get_jira_service(self.project_id)
                issues = await jira.get_issues()
                
                formatted_issues = []
                for idx, issue in enumerate(issues):
                    fields = issue.get("fields", {})
                    formatted_issues.append({
                        "id": issue.get("key"),
                        "title": fields.get("summary"),
                        "status": fields.get("status", {}).get("name", "Unknown"),
                        "priority": fields.get("priority", {}).get("name", "Unknown")
                    })
                    
                return {
                    "ok": True,
                    "count": len(formatted_issues),
                    "tickets": formatted_issues
                }
            except Exception as e:
                return {"ok": False, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=list_tickets,
            name="list_tickets",
            description="List all Jira tickets for this project."
        )

    def _create_get_ticket_stats_tool(self) -> StructuredTool:
        async def get_ticket_stats() -> Dict[str, Any]:
            try:
                jira = get_jira_service(self.project_id)
                issues = await jira.get_issues()

                stats = {
                    "total": len(issues),
                    "by_status": {},
                    "by_priority": {}
                }

                for issue in issues:
                    fields = issue.get("fields", {})
                    status = fields.get("status", {}).get("name", "Unknown")
                    priority = fields.get("priority", {}).get("name", "Unknown")

                    stats["by_status"][status] = stats["by_status"].get(status, 0) + 1
                    stats["by_priority"][priority] = stats["by_priority"].get(priority, 0) + 1

                return {"ok": True, "stats": stats}
            except Exception as e:
                return {"ok": False, "error": str(e)}

        return StructuredTool.from_function(
            coroutine=get_ticket_stats,
            name="get_ticket_stats",
            description="Get Jira project statistics (counts by status, priority)."
        )
