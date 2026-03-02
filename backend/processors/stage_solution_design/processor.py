"""
Solution Design Stage Processor

Second stage in the workflow. Handles:
- Analyzing requirements from previous stage
- Generating detailed architectural documentation
- Creating ERDs, Integration Maps, ADRs

NOTE: Ticket creation has been moved to Sprint Planning stage.
"""

from typing import AsyncGenerator

from core.enums import ProjectStage, FileCategory
from core.config import settings

# SaaS Migration: Replaced FileManagementService with GitHubAPIService

from processors.base import BaseStage, StageConfig, ProcessContext

# Import the agent from agent_config
from .agent_config import SolutionDesignAgent


class SolutionDesignStage(BaseStage):
    """
    Solution Design stage processor.

    Uses:
    - SolutionDesignAgent: AI with file tools for creating architecture docs
    - FileManagementService: Folder initialization

    NOTE: This stage creates architecture documents only.
    Ticket creation is handled by Sprint Planning stage.
    """

    stage = ProjectStage.SOLUTION_DESIGN

    def __init__(self):
        pass

    def _get_agent(self, project_id: str) -> SolutionDesignAgent:
        """Get agent instance with project context."""
        return SolutionDesignAgent(
            project_id=project_id,
            stage=self.stage.value
        )

    def get_config(self) -> StageConfig:
        return StageConfig(
            stage_id=self.stage.value,
            display_name="Solution Design",
            description="Design Salesforce architecture and create technical documentation",
            icon="🏗️",
            views=[],
            requires_output_for_approval=True,
            approval_button_label="Approve Design",
            has_chat=True,
            has_file_upload=True,
            has_output_files=True,
        )

    async def process(self, context: ProcessContext) -> AsyncGenerator[str, None]:
        """Process solution design message using AI agent."""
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

    def _save_output(self, project_id: str, filename: str, content: str) -> None:
        """Fallback save output file method."""
        output_dir = self._workspace.base_path / project_id / self.stage.value / FileCategory.OUTPUT.value
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / filename).write_text(content)

    def on_exit(self, project_id: str) -> None:
        """Called when exiting this stage."""
        pass
