from typing import List, Dict, Any, Optional
from core.config import settings
from schemas.agent import ChatMessage
import logging
import asyncio

logger = logging.getLogger(__name__)

class ConversationSummarizer:
    """
    Progressive conversation summarization using sliding window.
    
    Trigger: Every CONVERSATION_SUMMARY_TRIGGER messages (e.g., 20)
    Summarize: Oldest N messages + previous summary
    Keep: Last CONVERSATION_SUMMARY_WINDOW messages raw (e.g., 10)
    """

    def __init__(self):
        self.trigger_count = getattr(settings, 'CONVERSATION_SUMMARY_TRIGGER', 20)
        self.window_size = getattr(settings, 'CONVERSATION_SUMMARY_WINDOW', 10)
        self.provider = getattr(settings, 'LLM_PROVIDER', 'openai').lower()
        self.max_tokens = 500
        
        # Lazy load llm client to prevent circular imports during server boot
        self._llm = None

    def _get_llm(self):
        if not self._llm:
            # Import our factory dynamically
            from processors.stage_requirements_gathering.agent_config.llm_factory import get_llm
            self._llm = get_llm(provider=self.provider, temperature=0.3) # Low temperature for factual summarization
        return self._llm

    def format_messages_for_summary(
        self,
        messages: List[ChatMessage],
        previous_summary: Optional[str] = None
    ) -> str:
        """Format messages for LLM summarization"""
        formatted = []

        if previous_summary:
            formatted.append(f"**PREVIOUS SUMMARY:**\n{previous_summary}\n")

        formatted.append("**MESSAGES TO SUMMARIZE:**\n")
        for i, msg in enumerate(messages, 1):
            formatted.append(f"{i}. [{msg.role}]: {msg.content}")

        return "\n".join(formatted)

    async def generate_summary(
        self,
        messages: List[ChatMessage],
        previous_summary: Optional[str] = None
    ) -> str:
        """
        Generate conversation summary using LLM.
        """
        formatted_messages = self.format_messages_for_summary(messages, previous_summary)

        system_prompt = (
            "You are a conversation summarizer. Create a concise summary of the conversation "
            "that captures:\n"
            "1. Main topics discussed\n"
            "2. Key decisions or conclusions\n"
            "3. Important context for future messages\n"
            "4. User goals and agent responses\n\n"
            "Keep the summary brief (3-5 sentences max) and factual. "
            "If a previous summary exists, integrate it with the new messages to maintain continuity."
        )

        user_prompt = f"{formatted_messages}\n\nProvide a concise summary:"

        try:
            llm = self._get_llm()
            
            # Using standard LangChain message formats
            from langchain_core.messages import SystemMessage, HumanMessage
            msgs = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt)
            ]
            
            response = await llm.ainvoke(msgs)
            summary = response.content if hasattr(response, 'content') else str(response)
            
            logger.info(f"Generated summary ({len(summary)} chars)")
            return summary.strip()

        except Exception as e:
            logger.error(f"Summary generation failed: {e}")
            # Fallback: simple concatenation
            return f"Discussion topics: {', '.join([msg.content[:50] for msg in messages[:3]])}..."

    async def process_conversation(
        self,
        full_conversation: List[ChatMessage],
        previous_summary: Optional[str] = None,
        last_summarized_count: int = 0
    ) -> Dict[str, Any]:
        """
        Sliding window summarization logic returning state dictionary.
        """
        message_count = len(full_conversation)

        # 1. Check if we've hit trigger count
        if message_count < self.trigger_count:
            return {
                "summary": previous_summary,
                "recent_messages": full_conversation,
                "total_summarized": last_summarized_count,
                "should_summarize": False
            }

        # 2. Check if there are enough new messages to trigger re-summarization
        messages_that_can_be_summarized = message_count - self.window_size
        unsummarized_count = messages_that_can_be_summarized - last_summarized_count

        if unsummarized_count < self.window_size:
            recent_messages = full_conversation[-self.window_size:]
            return {
                "summary": previous_summary,
                "recent_messages": recent_messages,
                "total_summarized": last_summarized_count,
                "should_summarize": False
            }

        # 3. TRIGGER: We have enough messages to summarize
        start_idx = last_summarized_count
        end_idx = start_idx + self.window_size
        messages_to_summarize = full_conversation[start_idx:end_idx]

        # 4. Await LLM Summarization
        new_summary = await self.generate_summary(messages_to_summarize, previous_summary)

        recent_messages = full_conversation[-self.window_size:]
        new_total_summarized = end_idx

        logger.info(f"Summarization TRIGGERED: Total messsages: {message_count}, Summarized {start_idx}-{end_idx}")

        return {
            "summary": new_summary,
            "recent_messages": recent_messages,
            "total_summarized": new_total_summarized,
            "should_summarize": True
        }

# Global singleton
conversation_summarizer = ConversationSummarizer()
