"""
Requirements Gathering Stage Processor

First stage in the workflow. Handles:
- Collecting project requirements from user
- Analyzing input documents
- Generating requirements documentation

Now uses real agentic AI via agent_config/
"""

import asyncio
from datetime import datetime
from typing import AsyncGenerator

from core.enums import ProjectStage, FileCategory
from core.config import settings

# SaaS Migration (eliminated local filesystem interactions)

from processors.base import BaseStage, StageConfig, ProcessContext

# Import the agent from agent_config
from .agent_config import RequirementsGatheringAgent


class RequirementsGatheringStage(BaseStage):
    """
    Requirements Gathering stage processor.

    Uses:
    - RequirementsGatheringAgent: Real agentic AI with file tools
    - FileManagementService: For reading input files and saving outputs
    """

    stage = ProjectStage.REQUIREMENTS_GATHERING

    def __init__(self):
        # Initialize the agent (lazy load on first use)
        self._agent = None

    def _get_agent(self, project_id: str) -> RequirementsGatheringAgent:
        """Get or create agent instance with project context."""
        # Create new agent
        return RequirementsGatheringAgent(
            project_id=project_id,
            stage=self.stage.value
        )

    def get_config(self) -> StageConfig:
        return StageConfig(
            stage_id=self.stage.value,
            display_name="Requirements Gathering",
            description="Collect and analyze project requirements",
            icon="📋",
            views=[],
            requires_output_for_approval=True,
            approval_button_label="Approve Requirements",
            has_chat=True,
            has_file_upload=True,
            has_output_files=True,
        )

    async def process(self, context: ProcessContext) -> AsyncGenerator[str, None]:
        """
        Process requirements gathering message using real AI agent.

        The agent has:
        - READ access to input folder
        - READ+WRITE access to output folder
        """
        # Get agent for this project
        agent = self._get_agent(context.project_id)
        
        # Inject the historical chat to maintain the LLM's cross-turn memory
        if hasattr(agent, "set_history"):
            agent.set_history(context.history)
            
        if hasattr(agent, "session_summary"):
            agent.session_summary = context.summary

        # Build context for agent
        input_files_info = ""
        if context.input_files:
            input_files_info = f"\n\nAvailable input files: {', '.join(context.input_files)}"

        # Full prompt for agent
        full_prompt = f"{context.user_message}{input_files_info}"

        # Stream response from agent
        async for chunk in agent.stream_response(full_prompt):
            # Check for file generation markers
            if chunk.startswith("[SYSTEM:FILE_GENERATED:"):
                yield chunk
            else:
                yield chunk

    def _save_output(self, project_id: str, filename: str, content: str) -> None:
        """Save output file to stage output directory."""
        output_dir = self._workspace.base_path / project_id / self.stage.value / FileCategory.OUTPUT.value
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / filename).write_text(content)

    def on_enter(self, project_id: str) -> None:
        """Initialize stage folders when project enters."""
        pass  # Folders created by ProjectService

    def on_exit(self, project_id: str) -> None:
        """Cleanup when project exits this stage."""
        pass  # No cleanup needed
