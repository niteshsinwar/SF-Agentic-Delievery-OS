"""
Agent Service

Centralized conversation management for all stage agents.

This service handles:
- Loading/saving conversation history (incremental)
- Progressive conversation summarization with token awareness
- Context management (compaction triggers)
- Coordinating with stage processors for message processing

All 4 stage agents depend on this service identically.

Enhanced with Claude Code-level patterns:
- ContextManager for token-aware compaction decisions
- Smart context building for LLM calls
"""

import logging
from typing import AsyncGenerator, List
from datetime import datetime

from core.enums import ProjectStage
from schemas.agent import ChatMessage
from processors import get_stage_registry
from processors.base import ProcessContext

from services.database.database_service import DatabaseService

logger = logging.getLogger(__name__)

# Note: ContextManager and GoalTracker are now handled internally by BaseStageAgent.
# Stage agents (RequirementsGatheringAgent, etc.) inherit these capabilities automatically.


class AgentService:
    """
    Centralized agent service for conversation management.

    This is a capability service used by the WebSocket handler.
    It manages conversation state and delegates processing to stage processors.

    All stage agents (Requirements, Solution, Sprint, Development) use this
    service identically for session persistence and summarization.
    """

    def __init__(self, db_service: DatabaseService):
        self.db_service = db_service
        self._stage_registry = get_stage_registry()

    async def load_conversation(self, project_id: str, stage: ProjectStage) -> List[ChatMessage]:
        """Load existing conversation from database."""
        messages_data = await self.db_service.get_conversation(project_id, stage.value)
        return [
            ChatMessage(
                role=m["role"],
                content=m["content"],
                timestamp=datetime.fromisoformat(m["timestamp"]) if m.get("timestamp") else datetime.utcnow()
            )
            for m in messages_data
        ]

    async def get_session_metadata(self, project_id: str, stage: ProjectStage) -> dict:
        """Get session metadata (summary, last_summarized_count)."""
        return await self.db_service.get_conversation_metadata(project_id, stage.value)

    async def save_message(self, project_id: str, stage: ProjectStage, role: str, content: str):
        """Save a single message to the database (incremental)."""
        await self.db_service.add_message(
            project_id=project_id,
            stage=stage.value,
            role=role,
            content=content
        )

    async def save_conversation(self, project_id: str, stage: ProjectStage, messages: List[ChatMessage]):
        """
        Save full conversation state (legacy - for backward compatibility).
        Prefer save_message() for incremental saves.
        """
        await self.db_service.clear_conversation(project_id, stage.value)
        for msg in messages:
            await self.db_service.add_message(
                project_id=project_id,
                stage=stage.value,
                role=msg.role,
                content=msg.content
            )

    async def clear_conversation(self, project_id: str, stage: ProjectStage) -> bool:
        """Clear conversation state."""
        return await self.db_service.clear_conversation(project_id, stage.value)

    async def update_session_metadata(
        self,
        project_id: str,
        stage: ProjectStage,
        summary: str,
        last_summarized_count: int
    ):
        """Update session summarization metadata."""
        await self.db_service.update_conversation_metadata(
            project_id=project_id,
            stage=stage.value,
            summary=summary,
            last_summarized_count=last_summarized_count
        )

    async def process_message(
        self,
        project_id: str,
        stage: ProjectStage,
        user_message: str,
        input_files: List[str] = None,
        history: List[ChatMessage] = None,
        save_messages: bool = True
    ) -> AsyncGenerator[str, None]:
        """
        Process a user message by delegating to the appropriate stage processor.

        Args:
            project_id: Project ID
            stage: Current stage
            user_message: User's message
            input_files: Optional input files
            history: Full conversation history (for summarization)
            save_messages: Whether to save user/assistant messages to DB

        Flow:
        1. Save user message (incremental)
        2. Load session metadata and run summarizer
        3. Create context and delegate to processor
        4. Collect assistant response and save (incremental)
        5. Update summarization metadata if needed
        """
        from services.agent.summarizer import conversation_summarizer

        # Get the processor for this stage
        processor = self._stage_registry.get(stage)

        if processor is None:
            yield f"Error: No processor registered for stage {stage.value}"
            return

        # 1. Save user message incrementally
        if save_messages:
            await self.save_message(project_id, stage, "user", user_message)
            logger.debug(f"Saved user message for {project_id}/{stage.value}")

        # 2. Load session metadata from DB
        metadata = await self.db_service.get_conversation_metadata(project_id, stage.value)
        previous_summary = metadata["summary"]
        last_summarized_count = metadata["last_summarized_count"]

        # 3. Process conversation memory with sliding window summarizer
        summary_state = await conversation_summarizer.process_conversation(
            full_conversation=history or [],
            previous_summary=previous_summary,
            last_summarized_count=last_summarized_count
        )

        current_summary = summary_state["summary"]
        recent_messages = summary_state["recent_messages"]

        # 4. Create context for the processor
        context = ProcessContext(
            project_id=project_id,
            user_message=user_message,
            input_files=input_files or [],
            history=recent_messages,
            summary=current_summary
        )

        # 5. Delegate to stage processor and collect response
        full_response = ""
        async for chunk in processor.process(context):
            full_response += chunk
            yield chunk

        # 6. Save assistant response incrementally
        if save_messages and full_response:
            # Extract clean text from response (remove system markers)
            clean_response = self._extract_clean_response(full_response)
            if clean_response:
                await self.save_message(project_id, stage, "assistant", clean_response)
                logger.debug(f"Saved assistant response for {project_id}/{stage.value}")

        # 7. Update summarization metadata if needed
        if summary_state["should_summarize"]:
            await self.db_service.update_conversation_metadata(
                project_id=project_id,
                stage=stage.value,
                summary=current_summary,
                last_summarized_count=summary_state["total_summarized"]
            )
            logger.info(f"Updated summary for {project_id}/{stage.value}")

    def _extract_clean_response(self, raw_response: str) -> str:
        """Extract clean text from response, removing system markers."""
        import re
        # Remove system markers like [SYSTEM:NEW_BUBBLE], [SYSTEM:FILE_GENERATED:...]
        clean = re.sub(r'\[SYSTEM:[^\]]+\]', '', raw_response)
        # Remove tool output blocks (already shown to user)
        clean = re.sub(r'\*\*Tool \[[^\]]+\]:\*\*\n```[\s\S]*?```', '', clean)
        # Clean up extra whitespace
        clean = re.sub(r'\n{3,}', '\n\n', clean).strip()
        return clean

