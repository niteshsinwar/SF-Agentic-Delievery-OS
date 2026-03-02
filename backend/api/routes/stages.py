"""
Stages API Routes

Provides endpoints for fetching stage configurations and metadata.
This allows the frontend to dynamically render stage-specific UI.
"""

from typing import List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from processors import get_stage_registry


router = APIRouter()


class StageViewResponse(BaseModel):
    """View configuration for a stage."""
    id: str
    label: str


class StageConfigResponse(BaseModel):
    """Stage configuration for frontend consumption."""
    stage_id: str
    display_name: str
    description: str
    icon: str
    views: List[StageViewResponse]
    requires_output_for_approval: bool
    approval_button_label: str
    has_chat: bool
    has_file_upload: bool
    has_output_files: bool


@router.get("/", response_model=List[StageConfigResponse])
async def get_all_stages():
    """
    Get configurations for all registered stages.

    Returns stage configs in the order defined by STAGE_ORDER.
    Frontend can use this to dynamically render stage UI.
    """
    registry = get_stage_registry()
    configs = registry.get_all_configs()

    return [
        StageConfigResponse(
            stage_id=config.stage_id,
            display_name=config.display_name,
            description=config.description,
            icon=config.icon,
            views=[StageViewResponse(id=v["id"], label=v["label"]) for v in config.views],
            requires_output_for_approval=config.requires_output_for_approval,
            approval_button_label=config.approval_button_label,
            has_chat=config.has_chat,
            has_file_upload=config.has_file_upload,
            has_output_files=config.has_output_files
        )
        for config in configs
    ]


@router.get("/order", response_model=List[str])
async def get_stage_order():
    """
    Get the ordered list of stage IDs.

    Returns stages in workflow order for navigation.
    """
    registry = get_stage_registry()
    return registry.get_stage_order()


@router.get("/{stage_id}", response_model=StageConfigResponse)
async def get_stage_config(stage_id: str):
    """
    Get configuration for a specific stage.

    Args:
        stage_id: The stage identifier (e.g., "requirements_gathering")

    Returns:
        Stage configuration or 404 if not found
    """
    from core.enums import ProjectStage

    registry = get_stage_registry()

    try:
        stage_enum = ProjectStage(stage_id)
    except ValueError:
        raise HTTPException(status_code=404, detail=f"Stage '{stage_id}' not found")

    config = registry.get_config(stage_enum)

    if config is None:
        raise HTTPException(status_code=404, detail=f"Stage '{stage_id}' not registered")

    return StageConfigResponse(
        stage_id=config.stage_id,
        display_name=config.display_name,
        description=config.description,
        icon=config.icon,
        views=[StageViewResponse(id=v["id"], label=v["label"]) for v in config.views],
        requires_output_for_approval=config.requires_output_for_approval,
        approval_button_label=config.approval_button_label,
        has_chat=config.has_chat,
        has_file_upload=config.has_file_upload,
        has_output_files=config.has_output_files
    )
