"""
Projects API Routes (v2 - PostgreSQL)

Uses ProjectProcessor → DatabaseService → PostgreSQL
No intermediate service layer.
"""

from fastapi import APIRouter, Path as FastAPIPath
from typing import Any, List, Dict

from processors.project.processor_db import get_project_processor
from schemas.common import BaseResponse
from schemas.project import ProjectCreateRequest, ProjectUpdateRequest

router = APIRouter()


@router.get("/", response_model=BaseResponse[List[Dict[str, Any]]])
async def list_projects() -> Any:
    """List all projects."""
    processor = get_project_processor()
    projects = await processor.list_projects()
    return BaseResponse(
        success=True,
        data=projects,
        message=f"Found {len(projects)} projects"
    )


@router.post("/", response_model=BaseResponse[Dict[str, Any]])
async def create_project(request: ProjectCreateRequest) -> Any:
    """Create a new project."""
    processor = get_project_processor()
    project = await processor.create_project(request)
    return BaseResponse(
        success=True,
        data=project,
        message="Project created successfully"
    )


@router.get("/{project_id}", response_model=BaseResponse[Dict[str, Any]])
async def get_project(
    project_id: str = FastAPIPath(..., description="The project ID"),
) -> Any:
    """Get project details with stage context."""
    processor = get_project_processor()
    project = await processor.get_project(project_id)
    return BaseResponse(
        success=True,
        data=project,
        message="Project retrieved successfully"
    )


@router.put("/{project_id}", response_model=BaseResponse[Dict[str, Any]])
async def update_project(
    request: ProjectUpdateRequest,
    project_id: str = FastAPIPath(..., description="The project ID"),
) -> Any:
    """Update project settings."""
    processor = get_project_processor()
    project = await processor.update_project(project_id, request)
    return BaseResponse(
        success=True,
        data=project,
        message="Project updated successfully"
    )


@router.patch("/{project_id}/settings", response_model=BaseResponse[Dict[str, Any]])
async def update_project_settings(
    request: ProjectUpdateRequest,
    project_id: str = FastAPIPath(..., description="The project ID"),
) -> Any:
    """Partial update of project settings."""
    processor = get_project_processor()
    project = await processor.update_project(project_id, request)
    return BaseResponse(
        success=True,
        data=project,
        message="Project settings updated successfully"
    )


@router.delete("/{project_id}", response_model=BaseResponse[Dict[str, bool]])
async def delete_project(
    project_id: str = FastAPIPath(..., description="The project ID"),
) -> Any:
    """Delete a project."""
    processor = get_project_processor()
    await processor.delete_project(project_id)
    return BaseResponse(
        success=True,
        data={"deleted": True},
        message="Project deleted successfully"
    )


@router.post("/{project_id}/approve", response_model=BaseResponse[Dict[str, Any]])
async def approve_stage(
    project_id: str = FastAPIPath(..., description="The project ID"),
) -> Any:
    """Approve current stage and advance to next."""
    processor = get_project_processor()
    project = await processor.approve_stage(project_id)
    return BaseResponse(
        success=True,
        data=project,
        message="Stage approved successfully"
    )


# ═══════════════════════════════════════════════════════════════════════════════
# CONVERSATION ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════════

@router.get(
    "/{project_id}/stages/{stage}/conversation",
    response_model=BaseResponse[List[Dict[str, Any]]]
)
async def get_conversation(
    project_id: str = FastAPIPath(..., description="The project ID"),
    stage: str = FastAPIPath(..., description="The stage name"),
) -> Any:
    """Get conversation history for a stage."""
    processor = get_project_processor()
    messages = await processor.get_conversation(project_id, stage)
    return BaseResponse(
        success=True,
        data=messages,
        message=f"Found {len(messages)} messages"
    )


@router.delete(
    "/{project_id}/stages/{stage}/chat",
    response_model=BaseResponse[Dict[str, bool]]
)
async def clear_conversation(
    project_id: str = FastAPIPath(..., description="The project ID"),
    stage: str = FastAPIPath(..., description="The stage name"),
) -> Any:
    """Clear conversation history for a stage."""
    processor = get_project_processor()
    await processor.clear_conversation(project_id, stage)
    return BaseResponse(
        success=True,
        data={"cleared": True},
        message="Conversation cleared successfully"
    )


# ═══════════════════════════════════════════════════════════════════════════════
# ARTIFACT ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════════

@router.get(
    "/{project_id}/stages/{stage}/artifacts",
    response_model=BaseResponse[List[Dict[str, Any]]]
)
async def get_artifacts(
    project_id: str = FastAPIPath(..., description="The project ID"),
    stage: str = FastAPIPath(..., description="The stage name"),
    file_type: str = None,
) -> Any:
    """Get artifacts for a stage."""
    processor = get_project_processor()
    artifacts = await processor.get_artifacts(project_id, stage, file_type)
    return BaseResponse(
        success=True,
        data=artifacts,
        message=f"Found {len(artifacts)} artifacts"
    )
