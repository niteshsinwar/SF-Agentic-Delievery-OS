"""
Jira Service

Handles all Jira operations via REST API:
- Issue CRUD (create, read, update, delete)
- Sprint management
- Board/Kanban views
- Project configuration
"""

from .jira_service import JiraService, get_jira_service

__all__ = ["JiraService", "get_jira_service"]
