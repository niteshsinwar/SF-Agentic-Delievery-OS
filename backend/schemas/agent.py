from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class ChatMessage(BaseModel):
    """
    A single message in the AI conversation session
    """
    role: str = Field(..., description="Role of the sender (e.g., 'user', 'assistant', 'system')")
    content: str = Field(..., description="The message content")
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class SessionData(BaseModel):
    """
    The full conversation history saved in session.json
    """
    messages: List[ChatMessage] = Field(default_factory=list)
    summary: Optional[str] = Field(None, description="Long-term progressive summary of older messages")
    last_summarized_count: int = Field(0, description="How many messages have been rolled into the summary so far")
    last_updated: datetime = Field(default_factory=datetime.utcnow)

class AgentResponse(BaseModel):
    """
    Standard JSON payload wrapper for websocket agent communication
    """
    type: str = Field(..., description="Type of message (e.g., 'text_chunk', 'output_ready', 'error')")
    data: Optional[str] = Field(None, description="The payload context (e.g., text chunk or filename)")
    error: Optional[str] = None
