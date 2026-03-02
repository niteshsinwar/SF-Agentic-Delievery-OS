"""
Goal Tracker - Task decomposition and tracking.

Inspired by Claude Code's lead agent pattern that breaks complex tasks
into sub-goals and tracks completion.

Features:
- Decompose user requests into actionable goals
- Track goal status (pending, in_progress, completed, blocked)
- Maintain goal context across conversation turns
- Auto-complete goals based on tool results
- Inject goal context into LLM calls
"""

import re
import json
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime


class GoalStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BLOCKED = "blocked"


@dataclass
class Goal:
    """A single goal/task to accomplish."""
    id: str
    description: str
    status: GoalStatus = GoalStatus.PENDING
    created_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    artifacts: List[str] = field(default_factory=list)  # Files created
    notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "description": self.description,
            "status": self.status.value,
            "artifacts": self.artifacts,
            "notes": self.notes
        }

    def mark_complete(self, artifacts: List[str] = None):
        self.status = GoalStatus.COMPLETED
        self.completed_at = datetime.utcnow()
        if artifacts:
            self.artifacts.extend(artifacts)

    def mark_in_progress(self):
        self.status = GoalStatus.IN_PROGRESS

    def mark_blocked(self, reason: str):
        self.status = GoalStatus.BLOCKED
        self.notes = reason


class GoalTracker:
    """
    Tracks goals/tasks throughout a conversation session.

    Usage:
    1. User sends complex request
    2. GoalTracker decomposes into sub-goals
    3. Agent works through goals one by one
    4. Tool results auto-complete relevant goals
    5. Goal context injected into each LLM call
    """

    def __init__(self, llm: Optional[Any] = None):
        self.llm = llm
        self.goals: List[Goal] = []
        self._goal_counter = 0

    def _generate_id(self) -> str:
        """Generate unique goal ID."""
        self._goal_counter += 1
        return f"goal_{self._goal_counter}"

    async def decompose_task(self, user_message: str, stage: str = "") -> List[Goal]:
        """
        Decompose user request into sub-goals.

        Uses LLM for complex requests, pattern matching for simple ones.
        """
        # First, try pattern-based extraction for common requests
        simple_goals = self._extract_simple_goals(user_message, stage)
        if simple_goals:
            self.goals.extend(simple_goals)
            return simple_goals

        # For complex requests, use LLM decomposition
        if self.llm and len(user_message) > 100:
            return await self._llm_decompose(user_message, stage)

        # Fallback: create single goal from message
        goal = Goal(
            id=self._generate_id(),
            description=user_message[:200]
        )
        self.goals.append(goal)
        return [goal]

    def _extract_simple_goals(self, message: str, stage: str) -> List[Goal]:
        """Extract goals from common request patterns."""
        goals = []
        message_lower = message.lower()

        # Requirements Gathering patterns
        if stage == "requirements_gathering":
            if "read" in message_lower and "file" in message_lower:
                goals.append(Goal(
                    id=self._generate_id(),
                    description="Read and analyze input files"
                ))

            if any(word in message_lower for word in ["create", "generate", "write"]):
                if "brd" in message_lower or "requirement" in message_lower:
                    goals.append(Goal(
                        id=self._generate_id(),
                        description="Generate Business Requirements Document"
                    ))
                elif "document" in message_lower:
                    goals.append(Goal(
                        id=self._generate_id(),
                        description="Create requirements documentation"
                    ))

        # Solution Design patterns
        elif stage == "solution_design":
            if "architecture" in message_lower or "design" in message_lower:
                goals.append(Goal(
                    id=self._generate_id(),
                    description="Create solution architecture document"
                ))
            if "erd" in message_lower or "data model" in message_lower:
                goals.append(Goal(
                    id=self._generate_id(),
                    description="Design entity relationship diagram"
                ))

        # Sprint Planning patterns
        elif stage == "sprint_planning":
            if "ticket" in message_lower or "jira" in message_lower:
                if "create" in message_lower:
                    goals.append(Goal(
                        id=self._generate_id(),
                        description="Create development tickets in Jira"
                    ))
                elif "list" in message_lower or "show" in message_lower:
                    goals.append(Goal(
                        id=self._generate_id(),
                        description="List existing tickets"
                    ))

        # Development patterns
        elif stage == "development":
            if any(word in message_lower for word in ["implement", "code", "build", "create"]):
                goals.append(Goal(
                    id=self._generate_id(),
                    description="Implement requested functionality"
                ))
            if "test" in message_lower:
                goals.append(Goal(
                    id=self._generate_id(),
                    description="Create test class"
                ))

        return goals

    async def _llm_decompose(self, message: str, stage: str) -> List[Goal]:
        """Use LLM to decompose complex request into goals."""
        from langchain_core.messages import HumanMessage

        prompt = f"""Break down this user request into 2-4 concrete, actionable goals.
Each goal should be:
- Specific and measurable
- Achievable in the current stage: {stage}
- Independent enough to track separately

User Request: {message}

Return a JSON array of goals:
[
  {{"description": "Goal 1 description"}},
  {{"description": "Goal 2 description"}}
]

Only return the JSON array, no other text."""

        try:
            result = await self.llm.ainvoke([HumanMessage(content=prompt)])
            content = result.content if hasattr(result, 'content') else str(result)

            # Extract JSON from response
            json_match = re.search(r'\[[\s\S]*\]', content)
            if json_match:
                goal_data = json.loads(json_match.group())
                goals = []
                for item in goal_data[:4]:  # Max 4 goals
                    goal = Goal(
                        id=self._generate_id(),
                        description=item.get("description", "")[:200]
                    )
                    goals.append(goal)
                    self.goals.append(goal)
                return goals
        except Exception:
            pass

        # Fallback
        goal = Goal(id=self._generate_id(), description=message[:200])
        self.goals.append(goal)
        return [goal]

    def get_current_goal(self) -> Optional[Goal]:
        """Get the currently active goal (first in_progress or pending)."""
        for goal in self.goals:
            if goal.status == GoalStatus.IN_PROGRESS:
                return goal

        for goal in self.goals:
            if goal.status == GoalStatus.PENDING:
                return goal

        return None

    def start_next_goal(self) -> Optional[Goal]:
        """Start the next pending goal."""
        for goal in self.goals:
            if goal.status == GoalStatus.PENDING:
                goal.mark_in_progress()
                return goal
        return None

    def complete_goal(self, goal_id: str, artifacts: List[str] = None) -> bool:
        """Mark a goal as completed."""
        for goal in self.goals:
            if goal.id == goal_id:
                goal.mark_complete(artifacts)
                return True
        return False

    def complete_current_goal(self, artifacts: List[str] = None) -> bool:
        """Complete the currently in-progress goal."""
        current = self.get_current_goal()
        if current and current.status == GoalStatus.IN_PROGRESS:
            current.mark_complete(artifacts)
            return True
        return False

    def auto_complete_from_tool_result(self, tool_name: str, result: str) -> bool:
        """
        Automatically complete goals based on tool results.

        E.g., if write_output_file succeeds with "brd_v1.md",
        complete the "Generate BRD" goal.
        """
        current = self.get_current_goal()
        if not current:
            return False

        # Check for file creation success
        if tool_name in ["write_output_file", "write_file", "edit_file"]:
            if "successfully" in result.lower() or "ok" in result.lower():
                # Extract filename
                match = re.search(r'(?:wrote|created|saved)\s+(\S+)', result, re.IGNORECASE)
                artifacts = [match.group(1)] if match else []
                current.mark_complete(artifacts)
                return True

        # Check for ticket creation
        if tool_name == "create_ticket":
            if "created" in result.lower():
                match = re.search(r'([A-Z]+-\d+)', result)
                artifacts = [match.group(1)] if match else []
                current.mark_complete(artifacts)
                return True

        return False

    def get_goal_context(self) -> str:
        """Get goal context string to inject into LLM calls."""
        if not self.goals:
            return ""

        lines = ["## Current Task Progress"]

        for goal in self.goals:
            status_icon = {
                GoalStatus.PENDING: "⏳",
                GoalStatus.IN_PROGRESS: "🔄",
                GoalStatus.COMPLETED: "✅",
                GoalStatus.BLOCKED: "🚫"
            }.get(goal.status, "•")

            line = f"{status_icon} {goal.description}"
            if goal.artifacts:
                line += f" → {', '.join(goal.artifacts)}"
            lines.append(line)

        current = self.get_current_goal()
        if current:
            lines.append(f"\n**Currently working on:** {current.description}")

        return "\n".join(lines)

    def get_pending_goals(self) -> List[Goal]:
        """Get all pending goals."""
        return [g for g in self.goals if g.status == GoalStatus.PENDING]

    def get_completed_goals(self) -> List[Goal]:
        """Get all completed goals."""
        return [g for g in self.goals if g.status == GoalStatus.COMPLETED]

    def all_goals_complete(self) -> bool:
        """Check if all goals are completed."""
        return all(g.status == GoalStatus.COMPLETED for g in self.goals)

    def reset(self) -> None:
        """Reset all goal tracking."""
        self.goals = []
        self._goal_counter = 0

    def to_dict(self) -> Dict[str, Any]:
        """Export goals as dictionary."""
        return {
            "goals": [g.to_dict() for g in self.goals],
            "current_goal": self.get_current_goal().to_dict() if self.get_current_goal() else None,
            "all_complete": self.all_goals_complete()
        }
