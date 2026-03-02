"""
Services Layer

Resource wrappers that handle external systems:
- database: PostgreSQL operations
- github: GitHub REST API
- jira: Jira REST API
- salesforce: Salesforce/SFDX operations
- agent: LLM/conversation management
"""

from .database import DatabaseService, get_database_service
from .github import GitHubAPIService, get_github_service
from .jira import JiraService, get_jira_service

__all__ = [
    "DatabaseService",
    "get_database_service",
    "GitHubAPIService",
    "get_github_service",
    "JiraService",
    "get_jira_service",
]
