"""
Sprint Planning Stage Processor

Third stage in the workflow. Handles:
- Reading solution design documents
- Breaking down work into development tickets
- Estimating story points
- Creating sprint backlog
"""

from typing import AsyncGenerator

from core.enums import ProjectStage, FileCategory
from core.config import settings

# SaaS Migration: Replaced FileManagementService and TicketManagementService
from services.jira import get_jira_service

from processors.base import BaseStage, StageConfig, ProcessContext

from .agent_config import SprintPlanningAgent


class SprintPlanningStage(BaseStage):
    """
    Sprint Planning stage processor.

    Uses:
    - SprintPlanningAgent: AI with file tools and ticket tools
    - TicketManagementService: For creating/managing tickets
    """

    stage = ProjectStage.SPRINT_PLANNING

    def __init__(self):
        pass

    def _get_agent(self, project_id: str) -> SprintPlanningAgent:
        """Get agent instance with project context."""
        return SprintPlanningAgent(
            project_id=project_id,
            stage=self.stage.value
        )

    def get_config(self) -> StageConfig:
        return StageConfig(
            stage_id=self.stage.value,
            display_name="Sprint Planning",
            description="Break down solution design into development tickets",
            icon="📋",
            views=[
                {"id": "command_center", "label": "Command Center"},
                {"id": "planning_kanban", "label": "Review Tickets"}
            ],
            requires_output_for_approval=False,
            approval_button_label="Approve Backlog",
            has_chat=True,
            has_file_upload=True,
            has_output_files=True,
        )

    async def process(self, context: ProcessContext) -> AsyncGenerator[str, None]:
        """Process sprint planning message using AI agent."""
        agent = self._get_agent(context.project_id)

        # Inject conversation history
        if hasattr(agent, "set_history"):
            agent.set_history(context.history)

        if hasattr(agent, "session_summary"):
            agent.session_summary = context.summary

        # Build context
        input_files_info = ""
        if context.input_files:
            input_files_info = f"\n\nAvailable input files: {', '.join(context.input_files)}"

        full_prompt = f"{context.user_message}{input_files_info}"

        # Stream response
        async for chunk in agent.stream_response(full_prompt):
            yield chunk

    async def get_backlog_data(self, project_id: str) -> dict:
        """Get ticket backlog data for UI directly from Jira."""
        try:
            jira = get_jira_service(project_id)
            issues = await jira.get_issues()
            
            stats = {
                "total": len(issues),
                "by_status": {"todo": 0, "in_progress": 0, "in_review": 0, "done": 0},
                "total_story_points": 0
            }
            
            formatted_tickets = []
            
            for index, issue in enumerate(issues):
                fields = issue.get("fields", {})
                status = fields.get("status", {}).get("name", "todo").lower()
                status_mapped = status if status in stats["by_status"] else "todo"
                
                stats["by_status"][status_mapped] += 1
                
                formatted_tickets.append({
                    "ticketId": issue.get("key"),
                    "title": fields.get("summary"),
                    "status": status_mapped,
                    "priority": fields.get("priority", {}).get("name", "medium").lower(),
                    "storyPoints": 3  # Dummy mapped since we appended to desc
                })
                
            return {
                "tickets": formatted_tickets,
                "stats": stats
            }
        except Exception as e:
            return {"tickets": [], "stats": {"total": 0, "by_status": {}, "total_story_points": 0}}


    def on_enter(self, project_id: str) -> None:
        """Called when entering this stage."""
        pass

    def on_exit(self, project_id: str) -> None:
        """Called when exiting this stage - tickets ready for development."""
        pass

    async def validate_approval(self, project_id: str) -> tuple[bool, str]:
        """Validate that stage can be approved."""
        try:
            jira = get_jira_service(project_id)
            issues = await jira.get_issues()
            if not issues:
                return False, "No Jira tickets created. Create at least one ticket before proceeding."
            return True, None
        except Exception as e:
            return False, f"Jira integration error: {str(e)}"
