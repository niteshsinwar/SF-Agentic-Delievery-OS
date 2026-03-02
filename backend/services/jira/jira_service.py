"""
Jira Service

HTTP-based Jira API client for issue and sprint management.
Uses project integration credentials from DatabaseService.
"""

import httpx
from typing import List, Dict, Any, Optional
from base64 import b64encode

from services.database import get_database_service


class JiraService:
    """
    Jira REST API client.

    All operations use the Jira Cloud REST API.
    Credentials are loaded from project integrations in PostgreSQL.
    """

    def __init__(self, project_id: str):
        self.project_id = project_id
        self._db = get_database_service()
        self._client: Optional[httpx.AsyncClient] = None
        self._config: Optional[Dict[str, Any]] = None

    async def _ensure_client(self) -> httpx.AsyncClient:
        """Lazy-initialize HTTP client with credentials."""
        if self._client is None:
            self._config = await self._db.get_integration(self.project_id, "jira")

            if not self._config:
                raise ValueError(f"No Jira integration configured for project {self.project_id}")

            host = self._config.get("host", "").rstrip("/")
            email = self._config.get("email", "")
            token = self._config.get("accessToken", "")

            if not all([host, email, token]):
                raise ValueError("Jira integration missing required fields: host, email, accessToken")

            # Basic auth for Jira Cloud
            auth_str = f"{email}:{token}"
            auth_bytes = b64encode(auth_str.encode()).decode()

            self._client = httpx.AsyncClient(
                base_url=f"{host}/rest/api/3",
                headers={
                    "Authorization": f"Basic {auth_bytes}",
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                },
                timeout=30.0,
            )

        return self._client

    @property
    def project_key(self) -> str:
        """Get Jira project key from config."""
        if self._config:
            return self._config.get("projectKey", "")
        return ""

    # ═══════════════════════════════════════════════════════════════════════════
    # ISSUE OPERATIONS
    # ═══════════════════════════════════════════════════════════════════════════

    async def get_issues(self, jql: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get issues from Jira.

        Args:
            jql: JQL query string (defaults to project issues)

        Returns:
            List of issue dictionaries
        """
        client = await self._ensure_client()

        if jql is None:
            jql = f"project = {self.project_key} ORDER BY created DESC"

        # Jira API v3 now uses POST /search/jql instead of GET /search
        response = await client.post(
            "/search/jql",
            json={
                "jql": jql,
                "maxResults": 100,
                "fields": ["summary", "description", "status", "priority", "issuetype", "created", "updated"]
            }
        )
        response.raise_for_status()

        data = response.json()
        return data.get("issues", [])

    async def get_issue(self, issue_key: str) -> Dict[str, Any]:
        """Get a single issue by key."""
        client = await self._ensure_client()
        response = await client.get(f"/issue/{issue_key}")
        response.raise_for_status()
        return response.json()

    async def create_issue(
        self,
        summary: str,
        description: str,
        issue_type: str = "Task",
        priority: Optional[str] = None,
        labels: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Create a new issue.

        Args:
            summary: Issue title
            description: Issue description
            issue_type: Issue type (Task, Story, Bug, etc.)
            priority: Priority name (Low, Medium, High, etc.)
            labels: List of labels

        Returns:
            Created issue data
        """
        client = await self._ensure_client()

        fields = {
            "project": {"key": self.project_key},
            "summary": summary,
            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": description}],
                    }
                ],
            },
            "issuetype": {"name": issue_type},
        }

        if priority:
            fields["priority"] = {"name": priority}

        if labels:
            fields["labels"] = labels

        response = await client.post("/issue", json={"fields": fields})
        response.raise_for_status()
        return response.json()

    async def update_issue(
        self,
        issue_key: str,
        summary: Optional[str] = None,
        description: Optional[str] = None,
        status: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Update an existing issue."""
        client = await self._ensure_client()

        fields = {}
        if summary:
            fields["summary"] = summary
        if description:
            fields["description"] = {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": description}],
                    }
                ],
            }

        if fields:
            response = await client.put(f"/issue/{issue_key}", json={"fields": fields})
            response.raise_for_status()

        # Handle status transition separately
        if status:
            await self._transition_issue(issue_key, status)

        return await self.get_issue(issue_key)

    async def _transition_issue(self, issue_key: str, target_status: str) -> None:
        """Transition issue to a new status."""
        client = await self._ensure_client()

        # Get available transitions
        response = await client.get(f"/issue/{issue_key}/transitions")
        response.raise_for_status()
        transitions = response.json().get("transitions", [])

        # Find matching transition
        transition_id = None
        for t in transitions:
            if t["name"].lower() == target_status.lower():
                transition_id = t["id"]
                break

        if transition_id:
            await client.post(
                f"/issue/{issue_key}/transitions",
                json={"transition": {"id": transition_id}},
            )

    async def delete_issue(self, issue_key: str) -> bool:
        """Delete an issue."""
        client = await self._ensure_client()
        response = await client.delete(f"/issue/{issue_key}")
        return response.status_code == 204

    # ═══════════════════════════════════════════════════════════════════════════
    # KANBAN / BOARD OPERATIONS
    # ═══════════════════════════════════════════════════════════════════════════

    async def get_board_issues(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        Get issues organized by status for Kanban view.

        Returns:
            Dict mapping status names to lists of issues
        """
        issues = await self.get_issues()

        board: Dict[str, List[Dict[str, Any]]] = {}
        for issue in issues:
            status = issue["fields"]["status"]["name"]
            if status not in board:
                board[status] = []
            board[status].append(issue)

        return board

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None


# Singleton cache
_jira_services: Dict[str, JiraService] = {}


def get_jira_service(project_id: str) -> JiraService:
    """Get or create JiraService instance for a project."""
    if project_id not in _jira_services:
        _jira_services[project_id] = JiraService(project_id)
    return _jira_services[project_id]
