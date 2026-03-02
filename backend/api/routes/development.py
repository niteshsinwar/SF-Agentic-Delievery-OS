"""
Development Stage API Routes (Simplified - GitHub API-Driven)

NO local workspace - all operations via GitHub API.
Deployment uses temp clone approach.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from processors.stage_development.processor import DevelopmentStage
from schemas.common import BaseResponse

router = APIRouter()


# === Request/Response Models ===

class DevelopmentStatusResponse(BaseModel):
    """Response schema for development status endpoint."""
    status: str  # "ready" | "pending" | "error"
    git_initialized: bool
    sfdx_initialized: bool
    org_authorized: bool
    current_branch: str
    message: Optional[str] = None
    # Ticket & chat state
    active_ticket: Optional[str] = None
    active_ticket_summary: Optional[str] = None
    chat_enabled: bool = False
    deploy_enabled: bool = False
    pr_enabled: bool = False
    # Deployment state
    deployment_success: bool = False
    last_deployment_at: Optional[str] = None
    last_deployment_message: Optional[str] = None
    # PR state
    pr_url: Optional[str] = None
    pr_number: Optional[int] = None


class DeployRequest(BaseModel):
    run_tests: bool = True
    check_only: bool = False


# === Helper Functions ===

def get_development_stage() -> DevelopmentStage:
    return DevelopmentStage()


# === Status Endpoints ===

@router.get("/{project_id}/development/status", response_model=DevelopmentStatusResponse)
async def get_development_status(
    project_id: str,
    dev_stage: DevelopmentStage = Depends(get_development_stage)
) -> DevelopmentStatusResponse:
    """Get current development status."""
    try:
        status_data = await dev_stage.get_status(project_id)
        return DevelopmentStatusResponse(**status_data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# === Ticket Selection ===

@router.post("/{project_id}/development/ticket/{ticket_id}/workspace")
async def select_ticket(
    project_id: str,
    ticket_id: str,
    dev_stage: DevelopmentStage = Depends(get_development_stage)
):
    """
    Select a ticket to work on.
    Creates feature branch if needed and enables chat.
    """
    try:
        result = await dev_stage.set_active_ticket(project_id, ticket_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{project_id}/development/ticket")
async def clear_ticket(
    project_id: str,
    dev_stage: DevelopmentStage = Depends(get_development_stage)
):
    """Clear the active ticket (disables chat)."""
    try:
        result = await dev_stage.clear_active_ticket(project_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# === Branch Endpoints ===

@router.get("/{project_id}/development/branches")
async def list_branches(
    project_id: str,
    dev_stage: DevelopmentStage = Depends(get_development_stage)
):
    """List all git branches from GitHub."""
    try:
        result = await dev_stage.get_branches(project_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# === Kanban Board ===

@router.get("/{project_id}/development/kanban")
async def get_kanban_board(
    project_id: str,
    dev_stage: DevelopmentStage = Depends(get_development_stage)
):
    """Get Kanban board data from Jira."""
    try:
        data = await dev_stage.get_kanban_data(project_id)
        return data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# === Deployment ===

@router.post("/{project_id}/development/deploy")
async def deploy_to_org(
    project_id: str,
    request: DeployRequest = DeployRequest(),
    dev_stage: DevelopmentStage = Depends(get_development_stage)
):
    """
    Deploy to Salesforce org.
    Uses temp clone approach - no persistent local workspace.
    """
    try:
        result = await dev_stage.deploy_to_org(
            project_id=project_id,
            run_tests=request.run_tests,
            check_only=request.check_only
        )
        return result
    except Exception as e:
        return {
            "success": False,
            "message": f"Deployment error: {str(e)}"
        }


# === Pull Request ===

@router.post("/{project_id}/development/pr")
async def create_pull_request(
    project_id: str,
    dev_stage: DevelopmentStage = Depends(get_development_stage)
):
    """
    Create a pull request for the feature branch.
    Also clears active ticket and moves to "In Review".
    """
    try:
        result = await dev_stage.create_pull_request(project_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# === Legacy/Compatibility Endpoints ===

@router.post("/{project_id}/development/setup")
async def setup_environment(
    project_id: str,
    dev_stage: DevelopmentStage = Depends(get_development_stage)
):
    """Setup endpoint (returns current status)."""
    try:
        return await dev_stage.get_status(project_id)
    except Exception as e:
        return {
            "status": "error",
            "message": str(e),
            "git_initialized": False,
            "sfdx_initialized": False,
            "org_authorized": False,
            "current_branch": "main"
        }


@router.get("/{project_id}/development/package")
async def get_package_xml(
    project_id: str,
    dev_stage: DevelopmentStage = Depends(get_development_stage)
):
    """Get package.xml components from GitHub (from active feature branch)."""
    from services.github import get_github_service

    try:
        github = await get_github_service(project_id)

        # Get the active feature branch from dev state
        status = await dev_stage.get_status(project_id)
        branch = status.get("current_branch", github.default_branch)

        content = await github.get_file("manifest/package.xml", branch)

        if content is None:
            return {"components": [], "message": "No package.xml found"}

        # Parse package.xml
        import xml.etree.ElementTree as ET
        root = ET.fromstring(content.content)
        ns = {"sf": "http://soap.sforce.com/2006/04/metadata"}

        components = []
        for types_elem in root.findall("sf:types", ns):
            type_name = types_elem.find("sf:name", ns)
            if type_name is None:
                continue
            for member in types_elem.findall("sf:members", ns):
                member_name = member.text
                # Skip wildcard entries - they're not specific components
                if member_name and member_name != "*":
                    components.append({
                        "type": type_name.text,
                        "name": member_name
                    })

        return {
            "components": components,
            "message": f"Found {len(components)} components" if components else "No specific components (using wildcards)"
        }
    except Exception as e:
        return {"components": [], "message": str(e)}


@router.post("/{project_id}/development/pull")
async def pull_from_org(project_id: str):
    """Pull from org - not supported in simplified flow."""
    return {
        "success": False,
        "message": "Use SF CLI locally to retrieve from org, then push to GitHub."
    }


@router.get("/{project_id}/development/workspaces")
async def list_workspaces(project_id: str):
    """List workspaces - N/A in simplified flow."""
    return []


@router.delete("/{project_id}/development/workspace")
async def cleanup_workspace(project_id: str):
    """Cleanup workspace - N/A in simplified flow."""
    return {"success": True, "message": "No local workspace to cleanup"}


@router.get("/{project_id}/development/stats")
async def get_stats(project_id: str):
    """Stats endpoint - simplified."""
    return {
        "total_workspaces": 0,
        "message": "Simplified flow - no local workspaces"
    }
