
"""
Development Agent

Extends BaseStageAgent with Claude Code-level capabilities:
- Context management (token counting, compaction)
- Goal tracking (task decomposition)
- Smart tools (surgical edits, architecture doc)

This agent is an Expert Salesforce Developer who:
- Works on one ticket at a time (ticket-focused)
- Reads/updates shared ARCHITECTURE.md for continuity
- Has deep platform expertise (Apex, LWC, Flows, Objects)
- Asks user when something is unclear or missing
"""

from typing import List, Optional, Any

from services.agent import BaseStageAgent
from .tools import get_development_tools
from .prompts import SYSTEM_PROMPT


class DevelopmentAgent(BaseStageAgent):
    """
    AI Agent for Development stage.

    Inherits from BaseStageAgent:
    - Context management with auto-compaction
    - Goal tracking and decomposition
    - Streaming with tool visibility
    - Session persistence support

    Stage-specific:
    - Ticket-focused context (works on one ticket at a time)
    - Feature branch operations
    - Shared ARCHITECTURE.md for session continuity
    - Salesforce platform expertise
    """

    def __init__(
        self,
        project_id: str,
        stage: str,
        ticket_id: Optional[str] = None,
        ticket_summary: Optional[str] = None,
        feature_branch: Optional[str] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None
    ):
        # Store ticket context before calling super().__init__
        self.ticket_id = ticket_id
        self.ticket_summary = ticket_summary

        # Feature branch defaults to feature/{ticket_id} or main
        if feature_branch:
            self.feature_branch = feature_branch
        elif ticket_id:
            self.feature_branch = f"feature/{ticket_id}"
        else:
            self.feature_branch = "main"

        super().__init__(
            project_id=project_id,
            stage=stage,
            provider=provider,
            model=model,
            temperature=0.7
        )

    def get_tools(self) -> List[Any]:
        """
        Return tools for Development.

        Tools:
        - read_file: Read file with line numbers
        - write_file: Create/replace file (auto-commits)
        - edit_file: Surgical edit (old_string → new_string)
        - edit_lines: Line-based editing
        - list_files: List files with optional filter
        - search_files: Search by filename
        - read_lines: Read specific lines
        - delete_file: Delete file
        - read_architecture: Read ARCHITECTURE.md
        - update_architecture: Update ARCHITECTURE.md section
        """
        return get_development_tools(
            project_id=self.project_id,
            branch=self.feature_branch,
            ticket_id=self.ticket_id
        )

    def get_system_prompt(self) -> str:
        """Return Development system prompt with ticket context."""
        prompt = SYSTEM_PROMPT

        # Add ticket context if available
        if self.ticket_id:
            ticket_context = f"""

## CURRENT ASSIGNMENT

**Ticket:** {self.ticket_id}
**Branch:** {self.feature_branch}
"""
            if self.ticket_summary:
                ticket_context += f"""**Task:** {self.ticket_summary}

Focus on implementing this specific requirement.
The ticket contains all context you need.
If something referenced doesn't exist, ask the user.
"""
            prompt = prompt + ticket_context

        return prompt


# Factory function for consistency
def get_dev_tools(project_id: str, branch: str, ticket_id: Optional[str] = None) -> List[Any]:
    """Factory function to get Development tools."""
    return get_development_tools(project_id=project_id, branch=branch, ticket_id=ticket_id)


# Backward compatibility
__all__ = ["DevelopmentAgent", "get_dev_tools"]
