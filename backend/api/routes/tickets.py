"""
Tickets API Routes (SaaS Jira Version)

Uses JiraService directly to fetch and manipulate tickets from Atlassian Jira.
"""

from fastapi import APIRouter, Path as FastAPIPath
from typing import Any, List, Dict

from schemas.common import BaseResponse
from services.jira import get_jira_service

router = APIRouter()

@router.get("/", response_model=BaseResponse[List[Dict[str, Any]]])
async def get_project_tickets(
    project_id: str = FastAPIPath(..., description="The project ID"),
) -> Any:
    """Get all tickets for a project from Jira."""
    jira = get_jira_service(project_id)
    issues = await jira.get_issues()
    
    formatted_tickets = []
    for issue in issues:
        fields = issue.get("fields", {})
        formatted_tickets.append({
            "ticketId": issue.get("key"),
            "title": fields.get("summary"),
            "description": fields.get("description", {}),
            "status": fields.get("status", {}).get("name", "todo").lower(),
            "priority": fields.get("priority", {}).get("name", "medium").lower(),
        })
        
    return BaseResponse(
        success=True,
        data=formatted_tickets,
        message=f"Found {len(formatted_tickets)} Jira issues"
    )

@router.get("/kanban", response_model=BaseResponse[Dict[str, Any]])
async def get_kanban_board(
    project_id: str = FastAPIPath(..., description="The project ID"),
) -> Any:
    """Get tickets organized as a Kanban board from Jira."""
    try:
        jira = get_jira_service(project_id)
        issues = await jira.get_issues()
        
        # Initialize default columns
        columns = {
            "todo": {"id": "todo", "status": "todo", "title": "To Do", "tickets": []},
            "in_progress": {"id": "in_progress", "status": "in_progress", "title": "In Progress", "tickets": []},
            "in_review": {"id": "in_review", "status": "in_review", "title": "In Review", "tickets": []},
            "done": {"id": "done", "status": "done", "title": "Done", "tickets": []},
        }

        total_tickets = len(issues)

        for issue in issues:
            fields = issue.get("fields", {})
            raw_status = fields.get("status", {}).get("name", "To Do").lower()
            
            # Map Jira status to simple Kanban columns
            status_map = {
                "to do": "todo",
                "open": "todo",
                "in progress": "in_progress",
                "in review": "in_review",
                "done": "done",
                "closed": "done"
            }
            
            mapped_status = status_map.get(raw_status, "todo")
            if mapped_status not in columns:
                mapped_status = "todo"
                
            formatted_ticket = {
                "ticketId": issue.get("key"),
                "title": fields.get("summary"),
                "status": mapped_status,
                "priority": fields.get("priority", {}).get("name", "Medium").lower()
            }
            
            columns[mapped_status]["tickets"].append(formatted_ticket)

        return BaseResponse(
            success=True,
            data={
                "totalTickets": total_tickets,
                "columns": list(columns.values())
            },
            message="Kanban board loaded from Jira"
        )
    except Exception as e:
        return BaseResponse(
            success=False,
            data={"totalTickets": 0, "columns": []},
            message=str(e)
        )

@router.post("/", response_model=BaseResponse[Dict[str, Any]])
async def create_ticket(
    request_data: Dict[str, Any],
    project_id: str = FastAPIPath(..., description="The project ID"),
) -> Any:
    """Create a new ticket in Jira."""
    jira = get_jira_service(project_id)
    
    issue_type_map = {"task": "Task", "story": "Story", "bug": "Bug", "epic": "Epic"}
    jira_type = issue_type_map.get(str(request_data.get("ticketType", "task")).lower(), "Task")

    priority_map = {"low": "Low", "medium": "Medium", "high": "High", "critical": "Highest"}
    jira_priority = priority_map.get(str(request_data.get("priority", "medium")).lower(), "Medium")
                
    ticket = await jira.create_issue(
        summary=request_data.get("title", "Untitled Ticket"),
        description=request_data.get("description", ""),
        issue_type=jira_type,
        priority=jira_priority,
        labels=request_data.get("labels", [])
    )
    
    return BaseResponse(
        success=True,
        data={"ticketId": ticket.get("key")},
        message="Ticket created in Jira"
    )

@router.patch("/{ticket_id}", response_model=BaseResponse[Dict[str, Any]])
async def update_ticket(
    updates: Dict[str, Any],
    project_id: str = FastAPIPath(..., description="The project ID"),
    ticket_id: str = FastAPIPath(..., description="The ticket ID"),
) -> Any:
    """Update a Jira ticket (including status drops)."""
    jira = get_jira_service(project_id)
    
    # Map simple status strings to Jira transition names if necessary
    status_update = updates.get("status")
    if status_update:
        status_map = {
            "todo": "To Do",
            "in_progress": "In Progress",
            "in_review": "In Review",
            "done": "Done"
        }
        status_update = status_map.get(status_update, status_update)
        
    await jira.update_issue(
        issue_key=ticket_id,
        summary=updates.get("title"),
        description=updates.get("description"),
        status=status_update
    )
    
    return BaseResponse(
        success=True,
        data={"updated": True},
        message="Ticket updated in Jira"
    )

@router.delete("/{ticket_id}", response_model=BaseResponse[Dict[str, bool]])
async def delete_ticket(
    project_id: str = FastAPIPath(..., description="The project ID"),
    ticket_id: str = FastAPIPath(..., description="The ticket ID"),
) -> Any:
    """Delete a Jira ticket."""
    jira = get_jira_service(project_id)
    success = await jira.delete_issue(ticket_id)
    
    return BaseResponse(
        success=success,
        data={"deleted": success},
        message="Ticket deleted from Jira" if success else "Failed to delete ticket"
    )
