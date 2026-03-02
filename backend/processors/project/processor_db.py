"""
Project Processor (PostgreSQL Version)

Stage-agnostic processor for project management operations.
Uses DatabaseService directly - no intermediate ProjectService.

Architecture:
    API Route → ProjectProcessor → DatabaseService → PostgreSQL
"""

from datetime import datetime
from typing import Dict, Any, List, Optional

from core.logger import service_logger
from services.database import get_database_service
from schemas.project import ProjectCreateRequest, ProjectUpdateRequest


def _parse_date(date_str: Optional[str]) -> Optional[datetime]:
    """Parse date string to datetime."""
    if not date_str:
        return None
    try:
        # Try ISO format first
        return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    except ValueError:
        try:
            # Try YYYY-MM-DD format
            return datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            return None


class ProjectProcessor:
    """
    PostgreSQL-backed processor for project-level operations.

    Handles:
    - Project CRUD operations
    - Project settings management
    - Project listing and filtering
    """

    def __init__(self):
        self._db = get_database_service()
        self._logger = service_logger.get_child("project_processor")

    async def list_projects(self) -> List[Dict[str, Any]]:
        """List all projects."""
        self._logger.info("Listing all projects")
        projects = await self._db.list_projects()
        self._logger.info(f"Found {len(projects)} projects")
        return projects

    async def create_project(self, request: ProjectCreateRequest) -> Dict[str, Any]:
        """Create a new project."""
        self._logger.info(f"Creating project: {request.projectName}")

        # Extract integrations dict
        integrations = None
        if request.integrations:
            integrations = (
                request.integrations
                if isinstance(request.integrations, dict)
                else request.integrations.model_dump()
            )

        # Parse start_date from string if provided
        start_date = _parse_date(request.projectStartDate)

        result = await self._db.create_project(
            project_name=request.projectName,
            project_owner=request.projectOwner,
            timeline_weeks=request.timelineToComplete,
            start_date=start_date,
            integrations=integrations,
        )

        self._logger.info(f"Created project: {result['project']['projectId']}")
        return result

    async def get_project(self, project_id: str) -> Dict[str, Any]:
        """Get project details."""
        self._logger.debug(f"Getting project: {project_id}")
        return await self._db.get_project(project_id)

    async def update_project(
        self, project_id: str, request: ProjectUpdateRequest
    ) -> Dict[str, Any]:
        """Update project settings."""
        self._logger.info(f"Updating project: {project_id}")

        # Extract integrations dict
        integrations = None
        if request.integrations is not None:
            integrations = (
                request.integrations
                if isinstance(request.integrations, dict)
                else request.integrations.model_dump()
            )

        # Handle start_date - can be string or datetime from schema
        start_date = request.projectStartDate
        if isinstance(start_date, str):
            start_date = _parse_date(start_date)

        result = await self._db.update_project(
            project_id=project_id,
            project_name=request.projectName,
            project_owner=request.projectOwner,
            timeline_weeks=request.timelineToComplete,
            start_date=start_date,
            integrations=integrations,
        )

        self._logger.info(f"Updated project: {project_id}")
        return result

    async def delete_project(self, project_id: str) -> bool:
        """Delete a project."""
        self._logger.info(f"Deleting project: {project_id}")
        result = await self._db.delete_project(project_id)
        self._logger.info(f"Deleted project: {project_id}")
        return result

    async def approve_stage(self, project_id: str) -> Dict[str, Any]:
        """Approve current stage and move to next."""
        self._logger.info(f"Approving stage for project: {project_id}")
        return await self._db.approve_stage(project_id)

    async def get_integration(
        self, project_id: str, integration_type: str
    ) -> Dict[str, Any]:
        """
        Get decrypted integration credentials.

        Use this when calling external APIs (GitHub, Jira, Salesforce).
        """
        self._logger.debug(f"Getting {integration_type} credentials for project: {project_id}")
        return await self._db.get_integration(project_id, integration_type)

    # ═══════════════════════════════════════════════════════════════════════════
    # CONVERSATION OPERATIONS (passed through to DB service)
    # ═══════════════════════════════════════════════════════════════════════════

    async def get_conversation(
        self, project_id: str, stage: str
    ) -> List[Dict[str, Any]]:
        """Get conversation history for a stage."""
        return await self._db.get_conversation(project_id, stage)

    async def add_message(
        self, project_id: str, stage: str, role: str, content: str
    ) -> Dict[str, Any]:
        """Add a message to conversation."""
        return await self._db.add_message(project_id, stage, role, content)

    async def clear_conversation(self, project_id: str, stage: str) -> bool:
        """Clear conversation history for a stage."""
        return await self._db.clear_conversation(project_id, stage)

    # ═══════════════════════════════════════════════════════════════════════════
    # ARTIFACT OPERATIONS (passed through to DB service)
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
        """Register a stage artifact."""
        return await self._db.add_artifact(
            project_id, stage, file_type, file_name, github_path, github_sha
        )

    async def get_artifacts(
        self, project_id: str, stage: str, file_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get artifacts for a stage."""
        return await self._db.get_artifacts(project_id, stage, file_type)


# Singleton
_processor: Optional[ProjectProcessor] = None


def get_project_processor() -> ProjectProcessor:
    """Get or create project processor instance."""
    global _processor
    if _processor is None:
        _processor = ProjectProcessor()
    return _processor
