"""
SQLAlchemy models for Conveyor OS.

Tables:
- projects: Project metadata
- project_integrations: Per-project integration credentials (encrypted)
- stage_history: Stage progress tracking
- conversations: Chat history per project/stage
- stage_artifacts: File references (actual files on GitHub)
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Column,
    String,
    Integer,
    DateTime,
    Text,
    ForeignKey,
    Enum as SQLEnum,
    JSON,
    Boolean,
    Index,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from .connection import Base


class Project(Base):
    """
    Project metadata table.

    Replaces the old project_details.json file storage.
    """

    __tablename__ = "projects"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_name = Column(String(255), nullable=False)
    project_owner = Column(String(255), nullable=True)
    current_stage = Column(String(50), nullable=False, default="requirements_gathering")
    timeline_weeks = Column(Integer, nullable=True)
    start_date = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    integrations = relationship("ProjectIntegration", back_populates="project", cascade="all, delete-orphan")
    stage_history = relationship("StageHistory", back_populates="project", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="project", cascade="all, delete-orphan")
    artifacts = relationship("StageArtifact", back_populates="project", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_projects_current_stage", "current_stage"),
    )


class ProjectIntegration(Base):
    """
    Per-project integration credentials.

    Stores Git, Jira, Salesforce credentials (encrypted).
    Each project can have multiple integrations.
    """

    __tablename__ = "project_integrations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    integration_type = Column(String(50), nullable=False)  # 'github', 'jira', 'salesforce'

    # Configuration (non-sensitive)
    config = Column(JSON, nullable=True)  # repo_url, branch, host, project_key, etc.

    # Encrypted credentials
    credentials_encrypted = Column(Text, nullable=True)  # Encrypted JSON blob

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="integrations")

    __table_args__ = (
        Index("ix_project_integrations_project_type", "project_id", "integration_type", unique=True),
    )


class StageHistory(Base):
    """
    Stage progress tracking.

    Records when each stage was started and completed.
    """

    __tablename__ = "stage_history"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    stage_name = Column(String(50), nullable=False)
    status = Column(String(20), nullable=False, default="in_progress")  # 'in_progress', 'completed'
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)
    approved_by = Column(String(255), nullable=True)

    # Conversation Summarization State
    conversation_summary = Column(Text, nullable=True)
    last_summarized_count = Column(Integer, default=0, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="stage_history")

    __table_args__ = (
        Index("ix_stage_history_project_stage", "project_id", "stage_name"),
    )


class Conversation(Base):
    """
    Chat history per project/stage.

    Stores conversation messages between user and AI.
    """

    __tablename__ = "conversations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    stage_name = Column(String(50), nullable=False)
    role = Column(String(20), nullable=False)  # 'user', 'assistant', 'system'
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="conversations")

    __table_args__ = (
        Index("ix_conversations_project_stage", "project_id", "stage_name"),
    )


class StageArtifact(Base):
    """
    Stage artifact metadata.

    Tracks files stored in GitHub for each stage.
    Actual file content lives in GitHub, this table stores references.
    """

    __tablename__ = "stage_artifacts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    stage_name = Column(String(50), nullable=False)
    file_type = Column(String(20), nullable=False)  # 'input', 'output'
    file_name = Column(String(255), nullable=False)
    github_path = Column(String(500), nullable=False)  # Full path in GitHub repo
    github_sha = Column(String(40), nullable=True)  # Git SHA for version tracking
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="artifacts")

    __table_args__ = (
        Index("ix_stage_artifacts_project_stage", "project_id", "stage_name"),
    )


class DevelopmentState(Base):
    """
    Development stage state tracking.

    Tracks:
    - Active ticket being worked on
    - Feature branch for that ticket
    - Deployment status (enables/disables PR button)
    """

    __tablename__ = "development_state"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, unique=True)

    # Active work context
    active_ticket_id = Column(String(50), nullable=True)  # e.g., "SCRUM-123"
    active_ticket_summary = Column(Text, nullable=True)  # Ticket title/summary for context
    feature_branch = Column(String(255), nullable=True)  # e.g., "feature/SCRUM-123"

    # Deployment tracking
    deployment_success = Column(Boolean, default=False, nullable=False)  # Enables PR button when True
    last_deployment_at = Column(DateTime, nullable=True)
    last_deployment_message = Column(Text, nullable=True)  # Success/error message

    # PR tracking
    pr_url = Column(String(500), nullable=True)  # GitHub PR URL if created
    pr_number = Column(Integer, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    project = relationship("Project", backref="development_state")
