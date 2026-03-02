"""
Requirements Gathering Agent

Extends BaseStageAgent with Claude Code-level capabilities:
- Context management (token counting, compaction)
- Goal tracking (task decomposition)
- Smart tools (surgical edits, intelligent file reading)

This agent helps users gather, analyze, and document project requirements.
"""

from typing import List, Optional, Any

from services.agent import BaseStageAgent, get_smart_tools
from .prompts import SYSTEM_PROMPT


class RequirementsGatheringAgent(BaseStageAgent):
    """
    AI Agent for Requirements Gathering stage.

    Inherits from BaseStageAgent:
    - Context management with auto-compaction
    - Goal tracking and decomposition
    - Streaming with tool visibility
    - Session persistence support

    Stage-specific:
    - Smart file tools (list, read, edit, write)
    - Requirements-focused system prompt
    """

    def __init__(
        self,
        project_id: str,
        stage: str,
        provider: Optional[str] = None,
        model: Optional[str] = None
    ):
        # Initialize base with stage context
        super().__init__(
            project_id=project_id,
            stage=stage,
            provider=provider,
            model=model,
            temperature=0.7
        )

    def get_tools(self) -> List[Any]:
        """
        Return smart tools for Requirements Gathering.

        Tools:
        - list_files: List input/output files
        - read_file: Read with smart chunking
        - edit_file: Surgical old_string → new_string
        - write_file: Create new files
        """
        return get_smart_tools(
            project_id=self.project_id,
            stage=self.stage,
            context_manager=self.context_manager
        )

    def get_system_prompt(self) -> str:
        """Return Requirements Gathering system prompt."""
        return SYSTEM_PROMPT


# Backward compatibility alias
__all__ = ["RequirementsGatheringAgent"]
