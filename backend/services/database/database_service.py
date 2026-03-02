"""
Database Service

Unified service for all PostgreSQL operations.
Handles: Projects, Integrations, Stage History, Conversations, Artifacts.

This replaces:
- WorkspaceService (eliminated)
- ProjectService (eliminated)
- FileManagementService (for metadata - actual files in GitHub)
"""

import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional

from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .connection import get_db_context
from .models import Project, ProjectIntegration, StageHistory, Conversation, StageArtifact, DevelopmentState
from .encryption import encrypt_credentials, decrypt_credentials
from core.enums import ProjectStage, STAGE_ORDER
from core.exceptions import ProjectNotFoundError, InvalidProjectConfigurationError


class DatabaseService:
    """
    Unified database service.

    Provides all database operations for the application.
    """

    # ═══════════════════════════════════════════════════════════════════════════
    # PROJECT OPERATIONS
    # ═══════════════════════════════════════════════════════════════════════════

    async def list_projects(self) -> List[Dict[str, Any]]:
        """List all projects with details including stageHistory."""
        async with get_db_context() as db:
            result = await db.execute(
                select(Project)
                .options(selectinload(Project.stage_history))
                .order_by(Project.created_at.desc())
            )
            projects = result.scalars().all()

            items = []
            for p in projects:
                # Build stage history
                stage_history = [
                    {
                        "stage": sh.stage_name,
                        "status": sh.status,
                        "startedAt": sh.started_at.isoformat(),
                        "completedAt": sh.completed_at.isoformat() if sh.completed_at else None,
                    }
                    for sh in sorted(p.stage_history, key=lambda x: x.started_at)
                ]

                items.append({
                    "id": str(p.id),
                    "details": {
                        "projectId": str(p.id),
                        "projectName": p.project_name,
                        "projectOwner": p.project_owner,
                        "currentStage": p.current_stage,
                        "stageHistory": stage_history,
                        "timelineToComplete": p.timeline_weeks,
                        "projectStartDate": p.start_date.isoformat() if p.start_date else None,
                        "createdAt": p.created_at.isoformat(),
                        "updatedAt": p.updated_at.isoformat(),
                    }
                })

            return items

    async def create_project(
        self,
        project_name: str,
        project_owner: Optional[str] = None,
        timeline_weeks: Optional[int] = None,
        start_date: Optional[datetime] = None,
        integrations: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Create a new project."""
        async with get_db_context() as db:
            now = datetime.utcnow()
            project_id = uuid.uuid4()

            # Create project
            project = Project(
                id=project_id,
                project_name=project_name,
                project_owner=project_owner,
                current_stage=ProjectStage.REQUIREMENTS_GATHERING.value,
                timeline_weeks=timeline_weeks,
                start_date=start_date,
                created_at=now,
                updated_at=now,
            )
            db.add(project)

            # Create initial stage history
            stage_history = StageHistory(
                project_id=project_id,
                stage_name=ProjectStage.REQUIREMENTS_GATHERING.value,
                status="in_progress",
                started_at=now,
            )
            db.add(stage_history)

            # Store integrations if provided
            if integrations:
                await self._store_integrations(db, project_id, integrations)

            await db.commit()

        return await self.get_project(str(project_id))

    async def get_project(self, project_id: str) -> Dict[str, Any]:
        """Get project with full details."""
        async with get_db_context() as db:
            result = await db.execute(
                select(Project)
                .options(
                    selectinload(Project.stage_history),
                    selectinload(Project.integrations),
                    selectinload(Project.artifacts),
                )
                .where(Project.id == uuid.UUID(project_id))
            )
            project = result.scalar_one_or_none()

            if not project:
                raise ProjectNotFoundError(project_id)

            # Build stage history
            stage_history = [
                {
                    "stage": sh.stage_name,
                    "status": sh.status,
                    "startedAt": sh.started_at.isoformat(),
                    "completedAt": sh.completed_at.isoformat() if sh.completed_at else None,
                }
                for sh in sorted(project.stage_history, key=lambda x: x.started_at)
            ]

            # Build integrations dict
            integrations = await self._get_integrations_dict(project.integrations)

            # Get stage artifacts from GitHub (source of truth)
            current_stage = project.current_stage
            input_files = []
            output_files = []

            # Try to fetch from GitHub if integrations configured
            try:
                from services.github import get_github_service
                github = await get_github_service(project_id)

                # Get input files
                try:
                    input_artifacts = await github.get_stage_artifacts(
                        stage=current_stage,
                        branch=github.default_branch,
                        artifact_type="input"
                    )
                    for artifact in input_artifacts:
                        if artifact.get("type") in ("file", "blob"):
                            filename = artifact.get("name") or artifact.get("path", "").split("/")[-1]
                            input_files.append(filename)
                except Exception:
                    pass  # No input folder yet

                # Get output files
                try:
                    output_artifacts = await github.get_stage_artifacts(
                        stage=current_stage,
                        branch=github.default_branch,
                        artifact_type="output"
                    )
                    for artifact in output_artifacts:
                        if artifact.get("type") in ("file", "blob"):
                            filename = artifact.get("name") or artifact.get("path", "").split("/")[-1]
                            output_files.append(filename)
                except Exception:
                    pass  # No output folder yet

            except Exception:
                # Fallback to database if GitHub not configured
                for artifact in project.artifacts:
                    if artifact.stage_name == current_stage:
                        if artifact.file_type == "input":
                            input_files.append(artifact.file_name)
                        elif artifact.file_type == "output":
                            output_files.append(artifact.file_name)

            # Check conversation exists
            conv_result = await db.execute(
                select(Conversation)
                .where(Conversation.project_id == uuid.UUID(project_id))
                .where(Conversation.stage_name == current_stage)
                .limit(1)
            )
            has_conversation = conv_result.scalar_one_or_none() is not None

            return {
                "project": {
                    "projectId": str(project.id),
                    "projectName": project.project_name,
                    "projectOwner": project.project_owner,
                    "currentStage": project.current_stage,
                    "stageHistory": stage_history,
                    "timelineToComplete": project.timeline_weeks,
                    "projectStartDate": project.start_date.isoformat() if project.start_date else None,
                    "integrations": integrations,
                    "createdAt": project.created_at.isoformat(),
                    "updatedAt": project.updated_at.isoformat(),
                },
                "stageData": {
                    "inputFiles": input_files,
                    "outputFiles": output_files,
                    "hasConversation": has_conversation,
                }
            }

    async def update_project(
        self,
        project_id: str,
        project_name: Optional[str] = None,
        project_owner: Optional[str] = None,
        timeline_weeks: Optional[int] = None,
        start_date: Optional[datetime] = None,
        integrations: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Update project metadata and integrations."""
        async with get_db_context() as db:
            result = await db.execute(
                select(Project).where(Project.id == uuid.UUID(project_id))
            )
            project = result.scalar_one_or_none()

            if not project:
                raise ProjectNotFoundError(project_id)

            # Update fields
            if project_name is not None:
                project.project_name = project_name
            if project_owner is not None:
                project.project_owner = project_owner
            if timeline_weeks is not None:
                project.timeline_weeks = timeline_weeks
            if start_date is not None:
                project.start_date = start_date

            project.updated_at = datetime.utcnow()

            # Update integrations if provided
            if integrations is not None:
                await self._store_integrations(
                    db, uuid.UUID(project_id), integrations, update_existing=True
                )

            await db.commit()

        return await self.get_project(project_id)

    async def delete_project(self, project_id: str) -> bool:
        """Delete a project and all related data."""
        async with get_db_context() as db:
            await db.execute(
                delete(Project).where(Project.id == uuid.UUID(project_id))
            )
            await db.commit()
        return True

    async def get_current_stage(self, project_id: str) -> str:
        """Get current stage value."""
        async with get_db_context() as db:
            result = await db.execute(
                select(Project.current_stage).where(Project.id == uuid.UUID(project_id))
            )
            stage_value = result.scalar_one_or_none()

            if not stage_value:
                raise ProjectNotFoundError(project_id)

            return stage_value

    async def approve_stage(self, project_id: str) -> Dict[str, Any]:
        """Approve current stage and advance to next."""
        async with get_db_context() as db:
            result = await db.execute(
                select(Project).where(Project.id == uuid.UUID(project_id))
            )
            project = result.scalar_one_or_none()

            if not project:
                raise ProjectNotFoundError(project_id)

            current_stage_enum = ProjectStage(project.current_stage)

            # Find next stage
            try:
                current_idx = STAGE_ORDER.index(current_stage_enum)
            except ValueError:
                raise InvalidProjectConfigurationError("Current stage is not in STAGE_ORDER.")

            if current_idx >= len(STAGE_ORDER) - 1:
                raise InvalidProjectConfigurationError("Project is already at the final stage.")

            next_stage = STAGE_ORDER[current_idx + 1]
            now = datetime.utcnow()

            # Mark current stage as completed
            await db.execute(
                update(StageHistory)
                .where(StageHistory.project_id == uuid.UUID(project_id))
                .where(StageHistory.stage_name == current_stage_enum.value)
                .where(StageHistory.completed_at.is_(None))
                .values(completed_at=now, status="completed")
            )

            # Add new stage history
            new_history = StageHistory(
                project_id=uuid.UUID(project_id),
                stage_name=next_stage.value,
                status="in_progress",
                started_at=now,
            )
            db.add(new_history)

            # Update project
            project.current_stage = next_stage.value
            project.updated_at = now

            await db.commit()

        return await self.get_project(project_id)

    # ═══════════════════════════════════════════════════════════════════════════
    # INTEGRATION OPERATIONS
    # ═══════════════════════════════════════════════════════════════════════════

    async def get_integration(
        self, project_id: str, integration_type: str
    ) -> Dict[str, Any]:
        """
        Get decrypted integration credentials.

        Use this when calling external APIs (GitHub, Jira, Salesforce).
        """
        async with get_db_context() as db:
            result = await db.execute(
                select(ProjectIntegration)
                .where(ProjectIntegration.project_id == uuid.UUID(project_id))
                .where(ProjectIntegration.integration_type == integration_type)
            )
            integration = result.scalar_one_or_none()

            if not integration:
                return {}

            config = integration.config or {}
            credentials = decrypt_credentials(integration.credentials_encrypted or "")

            return {**config, **credentials}

    async def _store_integrations(
        self,
        db: AsyncSession,
        project_id: uuid.UUID,
        integrations: Dict[str, Any],
        update_existing: bool = False,
    ) -> None:
        """Store integration credentials."""
        for int_type, int_data in integrations.items():
            if not int_data:
                continue

            # Normalize integration type
            if int_type == "github":
                int_type = "git"

            # Separate config from credentials
            config = {}
            credentials = {}

            if int_type == "git":
                config = {
                    "repositoryUrl": int_data.get("repositoryUrl"),
                    "branch": int_data.get("branch", "main"),
                }
                if int_data.get("pat"):
                    credentials["pat"] = int_data["pat"]

            elif int_type == "jira":
                config = {
                    "host": int_data.get("host"),
                    "projectKey": int_data.get("projectKey"),
                    "email": int_data.get("email"),
                }
                if int_data.get("accessToken"):
                    credentials["accessToken"] = int_data["accessToken"]

            elif int_type == "salesforce":
                config = {
                    "username": int_data.get("username"),
                    "url": int_data.get("url") or int_data.get("instance_url"),
                    "alias": int_data.get("alias"),  # SF CLI org alias
                }
                if int_data.get("accessToken"):
                    credentials["accessToken"] = int_data["accessToken"]

            # Check if exists
            if update_existing:
                result = await db.execute(
                    select(ProjectIntegration)
                    .where(ProjectIntegration.project_id == project_id)
                    .where(ProjectIntegration.integration_type == int_type)
                )
                existing = result.scalar_one_or_none()

                if existing:
                    existing.config = config
                    if credentials:
                        existing.credentials_encrypted = encrypt_credentials(credentials)
                    existing.updated_at = datetime.utcnow()
                    continue

            # Create new
            integration = ProjectIntegration(
                project_id=project_id,
                integration_type=int_type,
                config=config,
                credentials_encrypted=encrypt_credentials(credentials) if credentials else None,
            )
            db.add(integration)

    async def _get_integrations_dict(
        self, integrations: List[ProjectIntegration]
    ) -> Dict[str, Any]:
        """Convert integration records to dict (without exposing credentials)."""
        result = {}

        for integration in integrations:
            config = integration.config or {}
            credentials = decrypt_credentials(integration.credentials_encrypted or "")

            int_data = {**config}

            # Indicate if credentials exist (don't expose values)
            if integration.integration_type == "git":
                int_data["pat_encrypted"] = bool(credentials.get("pat"))
            elif integration.integration_type == "jira":
                int_data["access_token_encrypted"] = bool(credentials.get("accessToken"))
            elif integration.integration_type == "salesforce":
                int_data["access_token_encrypted"] = bool(credentials.get("accessToken"))

            result[integration.integration_type] = int_data

        return result

    # ═══════════════════════════════════════════════════════════════════════════
    # CONVERSATION OPERATIONS
    # ═══════════════════════════════════════════════════════════════════════════

    async def get_conversation(
        self, project_id: str, stage: str
    ) -> List[Dict[str, Any]]:
        """Get conversation history for a stage."""
        async with get_db_context() as db:
            result = await db.execute(
                select(Conversation)
                .where(Conversation.project_id == uuid.UUID(project_id))
                .where(Conversation.stage_name == stage)
                .order_by(Conversation.created_at)
            )
            messages = result.scalars().all()

            return [
                {
                    "role": m.role,
                    "content": m.content,
                    "timestamp": m.created_at.isoformat(),
                }
                for m in messages
            ]

    async def add_message(
        self, project_id: str, stage: str, role: str, content: str
    ) -> Dict[str, Any]:
        """Add a message to conversation."""
        async with get_db_context() as db:
            message = Conversation(
                project_id=uuid.UUID(project_id),
                stage_name=stage,
                role=role,
                content=content,
                created_at=datetime.utcnow(),
            )
            db.add(message)
            await db.commit()

            return {
                "role": message.role,
                "content": message.content,
                "timestamp": message.created_at.isoformat(),
            }

    async def clear_conversation(self, project_id: str, stage: str) -> bool:
        """Clear conversation history for a stage."""
        async with get_db_context() as db:
            await db.execute(
                delete(Conversation)
                .where(Conversation.project_id == uuid.UUID(project_id))
                .where(Conversation.stage_name == stage)
            )
            # Also reset summarization metadata in StageHistory
            await db.execute(
                update(StageHistory)
                .where(StageHistory.project_id == uuid.UUID(project_id))
                .where(StageHistory.stage_name == stage)
                .values(conversation_summary=None, last_summarized_count=0)
            )
            await db.commit()
        return True

    async def get_conversation_metadata(self, project_id: str, stage: str) -> Dict[str, Any]:
        """Get conversation summarization metadata from StageHistory."""
        async with get_db_context() as db:
            result = await db.execute(
                select(StageHistory)
                .where(StageHistory.project_id == uuid.UUID(project_id))
                .where(StageHistory.stage_name == stage)
                .limit(1)
            )
            history = result.scalar_one_or_none()
            if not history:
                return {"summary": None, "last_summarized_count": 0}
            
            return {
                "summary": history.conversation_summary,
                "last_summarized_count": history.last_summarized_count
            }

    async def update_conversation_metadata(
        self, project_id: str, stage: str, summary: str, last_summarized_count: int
    ) -> bool:
        """Update conversation summarization metadata in StageHistory."""
        async with get_db_context() as db:
            await db.execute(
                update(StageHistory)
                .where(StageHistory.project_id == uuid.UUID(project_id))
                .where(StageHistory.stage_name == stage)
                .values(
                    conversation_summary=summary,
                    last_summarized_count=last_summarized_count,
                    updated_at=datetime.utcnow() # Note: StageHistory doesn't have updated_at yet, but good practice
                )
            )
            await db.commit()
        return True

    # ═══════════════════════════════════════════════════════════════════════════
    # ARTIFACT OPERATIONS
    # ═══════════════════════════════════════════════════════════════════════════

    async def add_artifact(
        self,
        project_id: str,
        stage: str,
        file_type: str,
        file_name: str,
        github_path: str,
        github_sha: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Register a stage artifact (file stored in GitHub)."""
        async with get_db_context() as db:
            artifact = StageArtifact(
                project_id=uuid.UUID(project_id),
                stage_name=stage,
                file_type=file_type,
                file_name=file_name,
                github_path=github_path,
                github_sha=github_sha,
            )
            db.add(artifact)
            await db.commit()

            return {
                "id": str(artifact.id),
                "fileName": artifact.file_name,
                "githubPath": artifact.github_path,
                "type": artifact.file_type,
            }

    async def get_artifacts(
        self, project_id: str, stage: str, file_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get artifacts for a stage."""
        async with get_db_context() as db:
            query = (
                select(StageArtifact)
                .where(StageArtifact.project_id == uuid.UUID(project_id))
                .where(StageArtifact.stage_name == stage)
            )

            if file_type:
                query = query.where(StageArtifact.file_type == file_type)

            result = await db.execute(query.order_by(StageArtifact.created_at))
            artifacts = result.scalars().all()

            return [
                {
                    "id": str(a.id),
                    "fileName": a.file_name,
                    "githubPath": a.github_path,
                    "githubSha": a.github_sha,
                    "type": a.file_type,
                }
                for a in artifacts
            ]


    # ═══════════════════════════════════════════════════════════════════════════
    # DEVELOPMENT STATE OPERATIONS
    # ═══════════════════════════════════════════════════════════════════════════

    async def get_development_state(self, project_id: str) -> Dict[str, Any]:
        """Get development state for a project."""
        async with get_db_context() as db:
            result = await db.execute(
                select(DevelopmentState).where(
                    DevelopmentState.project_id == uuid.UUID(project_id)
                )
            )
            state = result.scalar_one_or_none()

            if not state:
                return {
                    "active_ticket_id": None,
                    "active_ticket_summary": None,
                    "feature_branch": None,
                    "deployment_success": False,
                    "last_deployment_at": None,
                    "last_deployment_message": None,
                    "pr_url": None,
                    "pr_number": None,
                }

            return {
                "active_ticket_id": state.active_ticket_id,
                "active_ticket_summary": state.active_ticket_summary,
                "feature_branch": state.feature_branch,
                "deployment_success": state.deployment_success,
                "last_deployment_at": state.last_deployment_at.isoformat() if state.last_deployment_at else None,
                "last_deployment_message": state.last_deployment_message,
                "pr_url": state.pr_url,
                "pr_number": state.pr_number,
            }

    async def set_active_ticket(
        self,
        project_id: str,
        ticket_id: str,
        ticket_summary: Optional[str] = None,
        feature_branch: Optional[str] = None
    ) -> Dict[str, Any]:
        """Set the active ticket for development."""
        async with get_db_context() as db:
            result = await db.execute(
                select(DevelopmentState).where(
                    DevelopmentState.project_id == uuid.UUID(project_id)
                )
            )
            state = result.scalar_one_or_none()

            branch = feature_branch or f"feature/{ticket_id}"
            now = datetime.utcnow()

            if state:
                # Only reset deployment state if switching to a DIFFERENT ticket
                if state.active_ticket_id != ticket_id:
                    state.deployment_success = False
                    state.pr_url = None
                    state.pr_number = None

                state.active_ticket_id = ticket_id
                state.active_ticket_summary = ticket_summary
                state.feature_branch = branch
                state.updated_at = now
            else:
                state = DevelopmentState(
                    project_id=uuid.UUID(project_id),
                    active_ticket_id=ticket_id,
                    active_ticket_summary=ticket_summary,
                    feature_branch=branch,
                    deployment_success=False,
                    created_at=now,
                    updated_at=now,
                )
                db.add(state)

            await db.commit()

        return await self.get_development_state(project_id)

    async def clear_active_ticket(self, project_id: str) -> Dict[str, Any]:
        """Clear the active ticket (after PR is created or user deselects)."""
        async with get_db_context() as db:
            result = await db.execute(
                select(DevelopmentState).where(
                    DevelopmentState.project_id == uuid.UUID(project_id)
                )
            )
            state = result.scalar_one_or_none()

            if state:
                state.active_ticket_id = None
                state.active_ticket_summary = None
                state.feature_branch = None
                state.deployment_success = False
                state.updated_at = datetime.utcnow()
                await db.commit()

        return await self.get_development_state(project_id)

    async def update_deployment_status(
        self,
        project_id: str,
        success: bool,
        message: Optional[str] = None
    ) -> Dict[str, Any]:
        """Update deployment status (enables/disables PR button)."""
        async with get_db_context() as db:
            result = await db.execute(
                select(DevelopmentState).where(
                    DevelopmentState.project_id == uuid.UUID(project_id)
                )
            )
            state = result.scalar_one_or_none()

            now = datetime.utcnow()

            if state:
                state.deployment_success = success
                state.last_deployment_at = now
                state.last_deployment_message = message
                state.updated_at = now
            else:
                state = DevelopmentState(
                    project_id=uuid.UUID(project_id),
                    deployment_success=success,
                    last_deployment_at=now,
                    last_deployment_message=message,
                    created_at=now,
                    updated_at=now,
                )
                db.add(state)

            await db.commit()

        return await self.get_development_state(project_id)

    async def set_pr_created(
        self,
        project_id: str,
        pr_url: str,
        pr_number: int
    ) -> Dict[str, Any]:
        """Record that a PR was created."""
        async with get_db_context() as db:
            result = await db.execute(
                select(DevelopmentState).where(
                    DevelopmentState.project_id == uuid.UUID(project_id)
                )
            )
            state = result.scalar_one_or_none()

            if state:
                state.pr_url = pr_url
                state.pr_number = pr_number
                state.updated_at = datetime.utcnow()
                await db.commit()

        return await self.get_development_state(project_id)


# Singleton
_db_service: Optional[DatabaseService] = None


def get_database_service() -> DatabaseService:
    """Get or create database service instance."""
    global _db_service
    if _db_service is None:
        _db_service = DatabaseService()
    return _db_service
