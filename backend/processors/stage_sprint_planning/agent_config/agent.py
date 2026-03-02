"""
Sprint Planning Agent

Extends BaseStageAgent with Claude Code-level capabilities:
- Context management (token counting, compaction)
- Goal tracking (task decomposition)
- Smart tools (surgical edits, cross-stage file access)

This agent is an Expert Technical Scrum Master who:
- Creates dependency-ordered, self-contained tickets
- Understands Development Agent works sequentially (ticket-blind)
- Collaborates with users on planning decisions
- Never creates forward dependencies
"""

from typing import List, Optional, Any

from services.agent import BaseStageAgent
from .tools import SprintPlanningToolsFactory
from .prompts import SYSTEM_PROMPT


class SprintPlanningAgent(BaseStageAgent):
    """
    AI Agent for Sprint Planning stage.

    Inherits from BaseStageAgent:
    - Context management with auto-compaction
    - Goal tracking and decomposition
    - Streaming with tool visibility
    - Session persistence support

    Stage-specific:
    - Cross-stage file tools (read SDD from solution_design, BRD from requirements)
    - Jira ticket management tools
    - Expert Scrum Master system prompt
    - Dependency-aware ticket ordering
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
        Return tools for Sprint Planning.

        Tools:
        - list_files: List files from requirements, design, or planning stage
        - read_file: Read SDD, BRD, or planning docs with smart chunking
        - edit_file: Surgical edits to planning documents
        - write_output_file: Create planning documents
        - create_ticket: Create single Jira ticket
        - create_batch_tickets: Create multiple tickets
        - update_ticket: Update existing ticket
        - delete_ticket: Delete ticket
        - list_tickets: List all project tickets
        - get_ticket_stats: Get ticket statistics
        """
        factory = SprintPlanningToolsFactory(
            project_id=self.project_id,
            stage=self.stage
        )
        return factory.get_tools()

    def get_system_prompt(self) -> str:
        """Return Sprint Planning system prompt."""
        return SYSTEM_PROMPT


# Factory function for consistency
def get_sprint_planning_tools(project_id: str, stage: str) -> List[Any]:
    """Factory function to get Sprint Planning tools."""
    factory = SprintPlanningToolsFactory(project_id=project_id, stage=stage)
    return factory.get_tools()


# Backward compatibility
__all__ = ["SprintPlanningAgent", "get_sprint_planning_tools"]
