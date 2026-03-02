"""
Base Stage Agent - Claude Code-level agentic architecture.

This base class provides:
1. Context Management - Token counting, auto-compaction, tool result compression
2. Goal Tracking - Task decomposition and progress tracking
3. Smart Tools - Surgical edits, intelligent file reading
4. Streaming - Real-time response streaming with bubble markers
5. Session Management - History preservation and summarization

All 4 stage agents inherit from this base and only override:
- get_tools(): Return stage-specific tools
- get_system_prompt(): Return stage-specific prompt
"""

import re
import logging
import asyncio
from abc import ABC, abstractmethod
from typing import AsyncGenerator, Dict, Any, List, Optional

from langgraph.prebuilt import create_react_agent
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage, BaseMessage

from .context_manager import ContextManager, TokenBudget
from .goal_tracker import GoalTracker

logger = logging.getLogger(__name__)

# Transient errors that should be retried
TRANSIENT_ERRORS = [
    "overloaded_error",
    "rate_limit",
    "timeout",
    "connection",
    "529",  # Anthropic overloaded status code
    "503",  # Service unavailable
    "504",  # Gateway timeout
]

MAX_RETRIES = 3
INITIAL_BACKOFF = 2  # seconds


class BaseStageAgent(ABC):
    """
    Base class for all stage agents with Claude Code-level capabilities.

    Features:
    - Automatic context management (compaction when needed)
    - Goal decomposition and tracking
    - Smart tool result compression
    - Streaming with UI markers
    - Session persistence support

    Subclasses must implement:
    - get_tools(): Return list of LangChain tools for this stage
    - get_system_prompt(): Return system prompt for this stage
    """

    def __init__(
        self,
        project_id: str,
        stage: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7
    ):
        self.project_id = project_id
        self.stage = stage
        self.provider = provider
        self.model = model
        self.temperature = temperature

        # Initialize LLM
        self.llm = self._create_llm()

        # Initialize Claude Code-level components
        self.context_manager = ContextManager(
            budget=TokenBudget(),
            llm=self.llm
        )
        self.goal_tracker = GoalTracker(llm=self.llm)

        # Conversation state
        self.conversation_history: List[BaseMessage] = []
        self.session_summary: Optional[str] = None

        # Initialize tools and agent
        self.tools = self.get_tools()
        self._agent = self._create_agent()

    def _create_llm(self):
        """Create LLM instance using shared factory."""
        from .llm_factory import get_llm
        return get_llm(
            provider=self.provider,
            model=self.model,
            temperature=self.temperature
        )

    @abstractmethod
    def get_tools(self) -> List[Any]:
        """Return tools for this stage. Must be implemented by subclass."""
        pass

    @abstractmethod
    def get_system_prompt(self) -> str:
        """Return system prompt for this stage. Must be implemented by subclass."""
        pass

    def _create_agent(self):
        """Create LangGraph ReAct agent with tools."""
        if self.tools:
            return create_react_agent(
                model=self.llm,
                tools=self.tools,
                prompt=self.get_system_prompt()
            )
        return None

    def _build_context_messages(self) -> List[BaseMessage]:
        """
        Build messages for LLM call with context management.

        Includes:
        1. System prompt with stage context
        2. Session summary (if exists)
        3. Goal context (current progress)
        4. Preserved context (decisions, goals)
        5. Recent conversation history
        """
        messages = []

        # Base system prompt
        system_content = self.get_system_prompt()

        # Add session summary if exists
        if self.session_summary:
            system_content += f"\n\n## Prior Conversation Summary\n{self.session_summary}"

        # Add goal tracking context
        goal_context = self.goal_tracker.get_goal_context()
        if goal_context:
            system_content += f"\n\n{goal_context}"

        # Add preserved context from context manager
        preserved = self.context_manager.get_preserved_context()
        if preserved:
            system_content += f"\n\n{preserved}"

        messages.append(SystemMessage(content=system_content))

        # Add conversation history
        messages.extend(self.conversation_history)

        return messages

    async def respond(self, user_message: str) -> Dict[str, Any]:
        """
        Process user message and return response.

        Flow:
        1. Extract goals from user message
        2. Check if compaction needed
        3. Build context messages
        4. Invoke agent
        5. Process response and update tracking
        """
        # Extract goals from user message
        self.context_manager.extract_goals(user_message)

        # Decompose into trackable goals if complex
        if len(user_message) > 50:
            await self.goal_tracker.decompose_task(user_message, self.stage)
            self.goal_tracker.start_next_goal()

        # Add to history
        self.conversation_history.append(HumanMessage(content=user_message))

        # Check if compaction needed
        if self.context_manager.should_compact(self.conversation_history, self.session_summary):
            compacted_history, new_summary = await self.context_manager.compact(
                self.conversation_history,
                self.session_summary
            )
            self.conversation_history = compacted_history
            self.session_summary = new_summary
            logger.info(f"Context compacted: {len(compacted_history)} messages + summary")

        try:
            if self._agent:
                # Use LangGraph agent
                result = await self._agent.ainvoke({
                    "messages": self._build_context_messages()
                })

                messages = result.get("messages", [])
                if messages:
                    last_message = messages[-1]
                    response_text = self._extract_text(last_message)
                    self.conversation_history = self._extract_conversation_history(messages)

                    # Track file operations
                    self.context_manager.extract_file_operations(response_text)
                else:
                    response_text = "I apologize, but I couldn't generate a response."
            else:
                # Direct LLM call (no tools)
                result = await self.llm.ainvoke(self._build_context_messages())
                response_text = result.content if hasattr(result, 'content') else str(result)
                self.conversation_history.append(AIMessage(content=response_text))

            # Extract file generation marker
            file_marker = self._extract_file_marker(response_text)

            return {
                "text": response_text,
                "project_id": self.project_id,
                "stage": self.stage,
                "file_generated": file_marker,
                "goals": self.goal_tracker.to_dict()
            }

        except Exception as e:
            logger.error(f"Agent error: {e}")
            return {
                "text": f"I encountered an error: {str(e)}",
                "project_id": self.project_id,
                "stage": self.stage,
                "error": str(e)
            }

    async def stream_response(self, user_message: str) -> AsyncGenerator[str, None]:
        """
        Stream response using LangGraph astream_events.

        Features:
        - Real-time token streaming
        - Tool execution visibility
        - Auto goal completion on tool success
        - Context management integration
        """
        # Pre-processing
        self.context_manager.extract_goals(user_message)

        if len(user_message) > 50:
            await self.goal_tracker.decompose_task(user_message, self.stage)
            self.goal_tracker.start_next_goal()

        self.conversation_history.append(HumanMessage(content=user_message))

        # Check compaction - summarize old messages, keep recent ones verbatim
        if self.context_manager.should_compact(self.conversation_history, self.session_summary):
            compacted_history, new_summary = await self.context_manager.compact(
                self.conversation_history,
                self.session_summary
            )
            self.conversation_history = compacted_history
            self.session_summary = new_summary
            logger.info(f"Context compacted: {len(compacted_history)} recent messages + summary")

        # Retry loop for transient API errors
        for attempt in range(MAX_RETRIES):
            try:
                if self._agent:
                    in_ai_bubble = False

                    async for event in self._agent.astream_events(
                        {"messages": self._build_context_messages()},
                        version="v2",
                        config={"recursion_limit": 100}
                    ):
                        kind = event["event"]

                        if kind == "on_chat_model_stream":
                            chunk = event["data"].get("chunk")
                            if chunk is None:
                                continue
                            text = self._extract_chunk_text(chunk)
                            if text:
                                if not in_ai_bubble:
                                    yield "[SYSTEM:NEW_BUBBLE]"
                                    in_ai_bubble = True
                                yield text

                        elif kind == "on_tool_start":
                            in_ai_bubble = False
                            tool_name = event.get("name", "unknown_tool")
                            yield "[SYSTEM:NEW_BUBBLE]"
                            yield f"**Tool [{tool_name}]:**\n```\n"

                        elif kind == "on_tool_end":
                            in_ai_bubble = False
                            tool_name = event.get("name", "unknown_tool")
                            output = event["data"].get("output")
                            output_str = self._extract_event_output(output)

                            # Compress large tool outputs
                            compressed = self.context_manager.compress_tool_result(output_str, tool_name)
                            yield f"{compressed}\n```"

                            # Auto-complete goals based on tool results
                            if self.goal_tracker.auto_complete_from_tool_result(tool_name, output_str):
                                current = self.goal_tracker.get_current_goal()
                                if current:
                                    yield f"\n✅ Goal completed: {current.description}"
                                self.goal_tracker.start_next_goal()

                            # Detect file generation
                            if "Successfully wrote" in output_str or "ok" in output_str.lower():
                                match = re.search(r"Successfully wrote (\S+)", output_str)
                                if match:
                                    yield f"\n[SYSTEM:FILE_GENERATED:{match.group(1)}]"

                        elif kind == "on_chain_end" and event.get("name") == "LangGraph":
                            output = event["data"].get("output", {})
                            if isinstance(output, dict) and "messages" in output:
                                self.conversation_history = self._extract_conversation_history(output["messages"])

                else:
                    # No agent - direct LLM streaming
                    full_response = ""
                    async for chunk in self.llm.astream(self._build_context_messages()):
                        if hasattr(chunk, "content") and chunk.content:
                            full_response += chunk.content
                            yield chunk.content
                    self.conversation_history.append(AIMessage(content=full_response))

                # Success - exit retry loop
                return

            except Exception as e:
                error_str = str(e)
                last_error = e

                # Check if this is a transient error that should be retried
                is_transient = any(err in error_str.lower() for err in TRANSIENT_ERRORS)

                if is_transient and attempt < MAX_RETRIES - 1:
                    backoff = INITIAL_BACKOFF * (2 ** attempt)
                    logger.warning(f"Transient API error (attempt {attempt + 1}/{MAX_RETRIES}): {error_str}. Retrying in {backoff}s...")
                    yield f"\n⏳ API temporarily unavailable. Retrying in {backoff} seconds..."
                    await asyncio.sleep(backoff)
                    continue
                else:
                    # Non-transient error or max retries reached
                    logger.error(f"Stream error after {attempt + 1} attempts: {e}")

                    # Format user-friendly error message
                    if "overloaded" in error_str.lower():
                        yield "\n\n⚠️ **API Overloaded**: The AI service is temporarily at capacity. Please wait a moment and try again."
                    elif "rate_limit" in error_str.lower():
                        yield "\n\n⚠️ **Rate Limited**: Too many requests. Please wait a moment before continuing."
                    else:
                        yield f"\n\n❌ **Error:** {error_str}"
                    return

    def _extract_conversation_history(self, messages: List[BaseMessage]) -> List[BaseMessage]:
        """Extract human and AI messages from full message list."""
        history = []
        for msg in messages:
            if isinstance(msg, (HumanMessage, AIMessage)):
                history.append(msg)
        return history

    def _extract_text(self, message: Any) -> str:
        """Extract text content from various message formats."""
        if hasattr(message, 'content'):
            content = message.content
            if isinstance(content, str):
                return content
            elif isinstance(content, list):
                parts = []
                for item in content:
                    if isinstance(item, str):
                        parts.append(item)
                    elif isinstance(item, dict) and 'text' in item:
                        parts.append(item['text'])
                return " ".join(parts)
        return str(message) if message else ""

    def _extract_chunk_text(self, chunk: Any) -> str:
        """Extract text from a streaming AIMessageChunk."""
        content = getattr(chunk, "content", "")
        if isinstance(content, str):
            return content
        elif isinstance(content, list):
            return "".join(
                item.get("text", "")
                for item in content
                if isinstance(item, dict) and item.get("type") == "text"
            )
        return ""

    def _extract_event_output(self, output: Any) -> str:
        """Extract string result from tool event output."""
        if output is None:
            return ""
        if hasattr(output, "content"):
            content = output.content
            if isinstance(content, str):
                return content
            elif isinstance(content, list):
                return "".join(
                    item.get("text", str(item)) if isinstance(item, dict) else str(item)
                    for item in content
                )
        if isinstance(output, str):
            return output
        return str(output)

    def _extract_file_marker(self, text: str) -> Optional[str]:
        """Extract file generation marker from response."""
        match = re.search(r'\[SYSTEM:FILE_GENERATED:(\S+)\]', text)
        return match.group(1) if match else None

    def set_history(self, history: List[Any]) -> None:
        """Set conversation history from external source (e.g., database)."""
        self.conversation_history = []
        for msg in history:
            role = getattr(msg, "role", None) or (msg.get("role") if hasattr(msg, "get") else None)
            content = getattr(msg, "content", None) or (msg.get("content", "") if hasattr(msg, "get") else "")

            if role == "user":
                self.conversation_history.append(HumanMessage(content=content))
            elif role == "assistant":
                self.conversation_history.append(AIMessage(content=content))

    def set_session_summary(self, summary: Optional[str]) -> None:
        """Set session summary from external source."""
        self.session_summary = summary

    def reset(self) -> None:
        """Reset all agent state."""
        self.conversation_history = []
        self.session_summary = None
        self.context_manager.clear()
        self.goal_tracker.reset()

    def get_context_stats(self) -> Dict[str, Any]:
        """Get current context statistics."""
        stats = self.context_manager.get_stats()
        return {
            "total_tokens": stats.total_tokens,
            "usage_percent": stats.usage_percent,
            "message_count": len(self.conversation_history),
            "goals": self.goal_tracker.to_dict()
        }
