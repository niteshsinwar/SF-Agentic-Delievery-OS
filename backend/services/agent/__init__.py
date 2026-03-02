"""
Agent Service - Claude Code-level agentic infrastructure.

Components:
- AgentService: Conversation management and session persistence
- ConversationSummarizer: Sliding window summarization
- ContextManager: Token counting, compaction, tool result compression
- GoalTracker: Task decomposition and progress tracking
- SmartToolsFactory: Surgical edit_file, smart read_file
"""

from .agent_service import AgentService
from .summarizer import ConversationSummarizer, conversation_summarizer
from .context_manager import ContextManager, TokenBudget, ContextStats
from .goal_tracker import GoalTracker, Goal, GoalStatus
from .smart_tools import SmartToolsFactory, get_smart_tools
from .base_agent import BaseStageAgent
from .llm_factory import get_llm

__all__ = [
    # Core service
    "AgentService",
    # Summarization
    "ConversationSummarizer",
    "conversation_summarizer",
    # Context management
    "ContextManager",
    "TokenBudget",
    "ContextStats",
    # Goal tracking
    "GoalTracker",
    "Goal",
    "GoalStatus",
    # Smart tools
    "SmartToolsFactory",
    "get_smart_tools",
    # Base agent
    "BaseStageAgent",
    # LLM factory
    "get_llm",
]
