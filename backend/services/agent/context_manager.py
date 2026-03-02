"""
Context Manager - Claude Code-level context management.

Handles:
- Token counting and tracking
- Auto-compaction when context approaches limit
- Tool result compression
- Goal extraction and preservation
- Key decision tracking

This enhances the existing ConversationSummarizer with:
- Proactive token budgeting (not just trigger-based)
- Intelligent tool result compression
- Critical context preservation (goals, decisions)

Based on Claude Code's context management patterns.
"""

import re
import json
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, BaseMessage


@dataclass
class TokenBudget:
    """Token budget configuration.

    IMPORTANT: These values are tuned for practical use, not theoretical limits.
    While Claude supports 200K tokens, we compact much earlier to:
    - Prevent API overload errors
    - Keep responses fast and focused
    - Maintain conversation quality
    """
    max_tokens: int = 30_000  # Practical limit for good performance
    compact_threshold: float = 0.7  # Trigger compaction at 70% (~21K tokens)
    reserved_for_response: int = 4_000  # Reserve for model response
    min_recent_turns: int = 6  # Keep last 6 turns verbatim
    max_tool_result_tokens: int = 2_000  # Compress results larger than this


@dataclass
class ContextStats:
    """Current context statistics."""
    total_tokens: int = 0
    message_count: int = 0
    tool_result_tokens: int = 0
    summary_tokens: int = 0
    usage_percent: float = 0.0


class ContextManager:
    """
    Manages conversation context like Claude Code.

    Key features:
    1. Token counting - Estimates tokens for context budgeting
    2. Auto-compaction detection - Triggers when context fills up
    3. Tool result compression - Truncates large outputs intelligently
    4. Goal extraction - Preserves user intent across turns
    5. Decision tracking - Remembers important decisions

    Works alongside ConversationSummarizer for full context management.
    """

    def __init__(
        self,
        budget: Optional[TokenBudget] = None,
        llm: Optional[Any] = None
    ):
        self.budget = budget or TokenBudget()
        self.llm = llm

        # Extracted context to preserve
        self.goals: List[str] = []
        self.key_decisions: List[str] = []
        self.files_modified: List[str] = []

        # Stats
        self._stats = ContextStats()

    def estimate_tokens(self, text: str) -> int:
        """
        Estimate token count for text.
        Uses ~4 chars per token as rough estimate.
        """
        if not text:
            return 0
        return len(text) // 4

    def estimate_messages_tokens(self, messages: List[Any]) -> int:
        """Estimate total tokens for a list of messages."""
        total = 0
        for msg in messages:
            content = getattr(msg, 'content', str(msg))
            if isinstance(content, str):
                total += self.estimate_tokens(content) + 10  # +10 for role overhead
            elif isinstance(content, list):
                total += sum(self.estimate_tokens(str(item)) for item in content) + 10
        return total

    def should_compact(self, messages: List[Any], summary: Optional[str] = None) -> bool:
        """Check if compaction is needed based on token budget."""
        total = self.estimate_messages_tokens(messages)
        if summary:
            total += self.estimate_tokens(summary)

        threshold = int(self.budget.max_tokens * self.budget.compact_threshold)
        self._stats.total_tokens = total
        self._stats.usage_percent = (total / self.budget.max_tokens) * 100
        return total > threshold

    def compress_tool_result(self, result: str, tool_name: str) -> str:
        """
        Compress large tool results intelligently.

        Strategies by tool type:
        - File reads: Keep start/end, truncate middle
        - List results: Show count + first/last items
        - JSON: Summarize structure
        """
        tokens = self.estimate_tokens(result)

        if tokens <= self.budget.max_tool_result_tokens:
            return result

        # Compression strategies by tool type
        if tool_name in ["read_input_file", "read_output_file", "read_file"]:
            return self._compress_file_content(result, tool_name)
        elif tool_name in ["list_input_files", "list_output_files", "list_files"]:
            return self._compress_list_result(result)
        else:
            return self._truncate_with_markers(result)

    def _compress_file_content(self, content: str, tool_name: str) -> str:
        """Compress file content - keep start, end, truncate middle."""
        max_chars = self.budget.max_tool_result_tokens * 4

        if len(content) <= max_chars:
            return content

        lines = content.split('\n')
        if len(lines) > 20:
            # Keep first 15 and last 10 lines for code context
            first_lines = lines[:15]
            last_lines = lines[-10:]
            truncated_count = len(lines) - 25

            return '\n'.join(first_lines) + \
                   f"\n\n... [{truncated_count} lines truncated for context management] ...\n\n" + \
                   '\n'.join(last_lines)
        else:
            # For shorter content, keep beginning and end
            first_part = int(max_chars * 0.4)
            last_part = int(max_chars * 0.3)
            return content[:first_part] + \
                   f"\n\n... [{len(content) - first_part - last_part} chars truncated] ...\n\n" + \
                   content[-last_part:]

    def _compress_list_result(self, result: str) -> str:
        """Compress list results - show count + samples."""
        try:
            data = json.loads(result)
            if isinstance(data, dict) and "files" in data:
                files = data["files"]
                if len(files) > 10:
                    data["files"] = files[:5] + [{"note": f"... and {len(files) - 5} more files"}]
                    data["total_count"] = len(files)
                return json.dumps(data, indent=2)
        except json.JSONDecodeError:
            pass

        return self._truncate_with_markers(result)

    def _truncate_with_markers(self, text: str, max_tokens: int = None) -> str:
        """Generic truncation with clear markers."""
        max_tokens = max_tokens or self.budget.max_tool_result_tokens
        max_chars = max_tokens * 4

        if len(text) <= max_chars:
            return text

        half = max_chars // 2
        return text[:half] + f"\n\n... [truncated {len(text) - max_chars} chars] ...\n\n" + text[-half:]

    def extract_goals(self, user_message: str) -> List[str]:
        """Extract goals/tasks from user message for preservation."""
        task_patterns = [
            r"(?:please|can you|i need you to|help me)\s+(.+?)(?:\.|$)",
            r"(?:create|generate|write|build|implement)\s+(.+?)(?:\.|$)",
            r"(?:analyze|review|check|read)\s+(.+?)(?:\.|$)",
        ]

        content_lower = user_message.lower()
        extracted = []

        for pattern in task_patterns:
            matches = re.findall(pattern, content_lower, re.IGNORECASE)
            for match in matches[:2]:
                goal = match.strip()
                if len(goal) > 10 and goal not in self.goals:
                    extracted.append(goal[:200])

        # Add to persistent goals
        for goal in extracted:
            if goal not in self.goals:
                self.goals.append(goal)

        # Keep only recent goals
        self.goals = self.goals[-5:]
        return extracted

    def extract_file_operations(self, assistant_response: str) -> List[str]:
        """Extract file operations from assistant response."""
        patterns = [
            r'(?:wrote|created|saved|generated)\s+(\S+\.(?:md|txt|json|yaml|apex|cls))',
            r'Successfully wrote\s+(\S+)',
            r'\[SYSTEM:FILE_GENERATED:(\S+)\]',
        ]

        files = []
        for pattern in patterns:
            matches = re.findall(pattern, assistant_response, re.IGNORECASE)
            files.extend(matches)

        # Track files modified
        for f in files:
            if f not in self.files_modified:
                self.files_modified.append(f)

        self.files_modified = self.files_modified[-10:]  # Keep last 10
        return files

    def record_decision(self, decision: str) -> None:
        """Record an important decision for preservation across compactions."""
        if decision and decision not in self.key_decisions:
            self.key_decisions.append(decision[:300])
            self.key_decisions = self.key_decisions[-10:]

    def get_preserved_context(self) -> str:
        """Get preserved context string to inject into compacted conversations."""
        parts = []

        if self.goals:
            goals_text = "\n".join(f"- {g}" for g in self.goals)
            parts.append(f"## Active Goals\n{goals_text}")

        if self.key_decisions:
            decisions_text = "\n".join(f"- {d}" for d in self.key_decisions[-5:])
            parts.append(f"## Key Decisions\n{decisions_text}")

        if self.files_modified:
            files_text = ", ".join(self.files_modified[-5:])
            parts.append(f"## Recent Files Modified\n{files_text}")

        return "\n\n".join(parts) if parts else ""

    def get_stats(self) -> ContextStats:
        """Get current context statistics."""
        return self._stats

    async def compact(self, messages: List[BaseMessage] = None, summary: str = None) -> Tuple[List[BaseMessage], str]:
        """
        Compact conversation context when approaching token limit.

        Strategy:
        1. Keep last N turns verbatim (min_recent_turns)
        2. Summarize older messages
        3. Compress any large tool outputs in remaining history
        4. Preserve key goals and decisions

        Returns:
            Tuple of (compacted messages, updated summary)
        """
        if not messages:
            return [], summary or ""

        # If under limit, no compaction needed
        if not self.should_compact(messages, summary):
            return messages, summary or ""

        # Calculate split point - keep recent turns verbatim
        min_keep = self.budget.min_recent_turns * 2  # *2 for user+assistant pairs
        if len(messages) <= min_keep:
            # Can't compact further, just compress tool outputs
            return self._compress_messages(messages), summary or ""

        # Split into older (to summarize) and recent (to keep)
        older_messages = messages[:-min_keep]
        recent_messages = messages[-min_keep:]

        # Generate summary of older messages
        new_summary = await self._generate_compaction_summary(older_messages, summary)

        # Compress tool outputs in recent messages
        compacted_recent = self._compress_messages(recent_messages)

        return compacted_recent, new_summary

    async def _generate_compaction_summary(
        self,
        messages: List[BaseMessage],
        previous_summary: Optional[str]
    ) -> str:
        """Generate a summary of messages for compaction."""
        if not self.llm:
            # Fallback: simple concatenation
            content_parts = []
            for msg in messages[:5]:  # Just first 5
                content = getattr(msg, 'content', str(msg))
                if isinstance(content, str):
                    content_parts.append(content[:200])
            return f"Previous context: {'; '.join(content_parts)}..."

        try:
            # Prepare messages for summarization
            context_text = ""
            if previous_summary:
                context_text = f"Previous summary: {previous_summary}\n\n"

            context_text += "Messages to summarize:\n"
            for i, msg in enumerate(messages):
                role = "User" if isinstance(msg, HumanMessage) else "Assistant"
                content = getattr(msg, 'content', str(msg))
                if isinstance(content, str):
                    context_text += f"{role}: {content[:500]}...\n"

            # Ask LLM to summarize
            from langchain_core.messages import SystemMessage as SysMsg, HumanMessage as HumMsg
            prompt_messages = [
                SysMsg(content="You are a conversation summarizer. Create a very concise summary (2-3 sentences) that captures the key points and decisions. Focus on what was accomplished and any important context."),
                HumMsg(content=f"{context_text}\n\nProvide a concise summary:")
            ]

            result = await self.llm.ainvoke(prompt_messages)
            return result.content if hasattr(result, 'content') else str(result)
        except Exception as e:
            # Fallback on error
            return previous_summary or "Context compacted due to length."

    def _compress_messages(self, messages: List[BaseMessage]) -> List[BaseMessage]:
        """Compress tool outputs in messages."""
        compressed = []
        for msg in messages:
            content = getattr(msg, 'content', '')
            if isinstance(content, str) and len(content) > self.budget.max_tool_result_tokens * 4:
                # This is a large message, compress it
                compressed_content = self._truncate_with_markers(content, self.budget.max_tool_result_tokens)
                if isinstance(msg, HumanMessage):
                    compressed.append(HumanMessage(content=compressed_content))
                elif isinstance(msg, AIMessage):
                    compressed.append(AIMessage(content=compressed_content))
                else:
                    compressed.append(msg)
            else:
                compressed.append(msg)
        return compressed

    def clear(self) -> None:
        """Clear all tracked context."""
        self.goals = []
        self.key_decisions = []
        self.files_modified = []
        self._stats = ContextStats()
