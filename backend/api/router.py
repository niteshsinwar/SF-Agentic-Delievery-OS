from fastapi import APIRouter
from .routes import health, stages, development, projects_v2, tickets, files, analytics
from ws.handlers import agent_handler

api_router = APIRouter()

# Register the standard health check
api_router.include_router(health.router, tags=["system"])

# Register the domain routers (PostgreSQL-backed)
api_router.include_router(projects_v2.router, prefix="/projects", tags=["projects"])
api_router.include_router(stages.router, prefix="/stages", tags=["stages"])

# Register File Routes (GitHub-backed)
api_router.include_router(files.router, prefix="/projects", tags=["files"])

# Register Ticket Routes (Jira-backed)
api_router.include_router(tickets.router, prefix="/projects/{project_id}/tickets", tags=["tickets"])

# Register websocket routers
api_router.include_router(agent_handler.router, prefix="/ws", tags=["websockets"])

# Register development routers
api_router.include_router(development.router, prefix="/projects", tags=["development"])

# Register analytics routers
api_router.include_router(analytics.router, prefix="/analytics", tags=["analytics"])
