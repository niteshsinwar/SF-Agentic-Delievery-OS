"""
Base Stage Interface

Defines the contract all stage processors must implement.
Stages are core architecture - they define the workflow.
Services are capabilities - stages use them as needed.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import AsyncGenerator, List, Dict, Any, Optional

from core.enums import ProjectStage


@dataclass
class StageConfig:
    """
    Stage configuration returned to frontend for dynamic UI rendering.
    """
    stage_id: str
    display_name: str
    description: str
    icon: str = "📋"

    # Available views for this stage (frontend will render these as tabs)
    views: List[Dict[str, str]] = field(default_factory=lambda: [
        {"id": "command_center", "label": "Command Center"}
    ])

    # Approval settings
    requires_output_for_approval: bool = True
    approval_button_label: str = "Approve & Continue"

    # Stage capabilities
    has_chat: bool = True
    has_file_upload: bool = True
    has_output_files: bool = True


@dataclass
class ProcessContext:
    """
    Context passed to stage processor for message handling.
    """
    project_id: str
    user_message: str
    input_files: List[str] = field(default_factory=list)
    history: List[Any] = field(default_factory=list)
    summary: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseStage(ABC):
    """
    Abstract base class for all stage processors.

    Each stage must:
    1. Declare which ProjectStage it handles via `stage` attribute
    2. Implement `get_config()` to return UI configuration
    3. Implement `process()` to handle user messages

    Stages use services for capabilities but own the business logic.
    """

    # Must be set by each stage implementation
    stage: ProjectStage = None

    @abstractmethod
    def get_config(self) -> StageConfig:
        """Return stage configuration for frontend."""
        pass

    @abstractmethod
    async def process(self, context: ProcessContext) -> AsyncGenerator[str, None]:
        """
        Process user message and yield response chunks.

        Yields text chunks for streaming. For system events, yield:
        - [SYSTEM:FILE_GENERATED:filename] when a file is created

        Args:
            context: ProcessContext with project_id, message, files

        Yields:
            str: Response chunks to stream to client
        """
        pass

    def on_enter(self, project_id: str) -> None:
        """Called when project enters this stage. Override if needed."""
        pass

    def on_exit(self, project_id: str) -> None:
        """Called when project exits this stage (approval). Override if needed."""
        pass

    def validate_approval(self, project_id: str) -> tuple[bool, Optional[str]]:
        """
        Validate if stage can be approved.

        Returns:
            tuple: (can_approve, error_message_if_not)
        """
        return True, None
