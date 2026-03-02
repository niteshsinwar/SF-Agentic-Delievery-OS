"""
Solution Design Agent

Extends BaseStageAgent with Claude Code-level capabilities:
- Context management (token counting, compaction)
- Goal tracking (task decomposition)
- Smart tools (surgical edits, cross-stage file access)

This agent is a collaborative Salesforce Solution Architect who:
- Partners with users to design optimal solutions
- Presents options for architectural decisions
- Validates feasibility against platform constraints
- Never hallucates - asks when uncertain
"""

from typing import List, Optional, Any

from services.agent import BaseStageAgent
from .tools import get_solution_design_tools
from .prompts import SYSTEM_PROMPT


class SolutionDesignAgent(BaseStageAgent):
    """
    AI Agent for Solution Design stage.

    Inherits from BaseStageAgent:
    - Context management with auto-compaction
    - Goal tracking and decomposition
    - Streaming with tool visibility
    - Session persistence support

    Stage-specific:
    - Cross-stage file tools (read BRD from requirements)
    - Salesforce architect system prompt
    - Collaborative design approach
    """

    def __init__(
        self,
        project_id: str,
        stage: str,
        provider: Optional[str] = None,
        model: Optional[str] = None
    ):
        super().__init__(
            project_id=project_id,
            stage=stage,
            provider=provider,
            model=model,
            temperature=0.7
        )

    def get_tools(self) -> List[Any]:
        """
        Return smart tools for Solution Design.

        Tools:
        - list_files: List files from requirements or design stage
        - read_file: Read BRD or design docs with smart chunking
        - edit_file: Surgical edits to design documents
        - write_file: Create new design documents
        """
        return get_solution_design_tools(
            project_id=self.project_id,
            stage=self.stage
        )

    def get_system_prompt(self) -> str:
        """Return Solution Design system prompt."""
        return SYSTEM_PROMPT


# Backward compatibility
__all__ = ["SolutionDesignAgent"]
