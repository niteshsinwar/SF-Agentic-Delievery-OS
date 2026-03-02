"""
GitHub Service

Handles all GitHub operations via REST API:
- Repository management
- Branch operations
- File operations (create, read, update)
- Pull request management
- Conveyor artifact storage
"""

from .github_api_service import GitHubAPIService, get_github_service
from .credentials import GitHubCredentials, GitHubCredentialManager

__all__ = [
    "GitHubAPIService",
    "get_github_service",
    "GitHubCredentials",
    "GitHubCredentialManager",
]
