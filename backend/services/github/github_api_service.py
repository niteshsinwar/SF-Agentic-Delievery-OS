"""
GitHub API Service

Pure HTTP-based GitHub operations - no local git commands.
All operations are performed via GitHub REST API.

This replaces the local git-based GitHubService.
"""

import base64
import httpx
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum


class BranchType(str, Enum):
    FEATURE = "feature"
    BUGFIX = "bugfix"
    HOTFIX = "hotfix"


@dataclass
class FileContent:
    """File content from GitHub."""
    path: str
    content: str
    sha: str
    encoding: str = "utf-8"


@dataclass
class CommitInfo:
    """Commit details."""
    sha: str
    message: str
    author: str
    date: str
    branch: str


@dataclass
class BranchInfo:
    """Branch details."""
    name: str
    sha: str
    protected: bool = False


@dataclass
class PullRequestInfo:
    """Pull request details."""
    number: int
    title: str
    state: str
    head_branch: str
    base_branch: str
    url: str


class GitHubAPIService:
    """
    GitHub operations via REST API.

    No local git repository - all operations are remote.
    Designed to work with a feature branch per project.
    """

    BASE_URL = "https://api.github.com"

    def __init__(self, owner: str, repo: str, token: str, default_branch: str = "main"):
        """
        Initialize GitHub API service.

        Args:
            owner: Repository owner (user or org)
            repo: Repository name
            token: GitHub Personal Access Token
            default_branch: Default branch name (usually 'main')
        """
        self.owner = owner
        self.repo = repo
        self.token = token
        self.default_branch = default_branch
        self._client: Optional[httpx.AsyncClient] = None

    @classmethod
    def from_repo_url(cls, repo_url: str, token: str, default_branch: str = "main") -> "GitHubAPIService":
        """
        Create service from repository URL.

        Args:
            repo_url: Full GitHub URL (e.g., https://github.com/owner/repo)
            token: GitHub PAT
            default_branch: Default branch name
        """
        # Parse URL: https://github.com/owner/repo or https://github.com/owner/repo.git
        url = repo_url.rstrip("/").rstrip(".git")
        parts = url.split("/")
        owner = parts[-2]
        repo = parts[-1]

        return cls(owner, repo, token, default_branch)

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.BASE_URL,
                headers={
                    "Authorization": f"Bearer {self.token}",
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28",
                },
                timeout=30.0,
            )
        return self._client

    async def close(self):
        """Close HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    def _repo_path(self, path: str = "") -> str:
        """Build repository API path."""
        base = f"/repos/{self.owner}/{self.repo}"
        return f"{base}/{path}" if path else base

    # === Repository Info ===

    async def get_repo_info(self) -> Dict[str, Any]:
        """Get repository information."""
        client = await self._get_client()
        response = await client.get(self._repo_path())
        response.raise_for_status()
        return response.json()

    async def is_repo_accessible(self) -> bool:
        """Check if repository is accessible with current credentials."""
        try:
            await self.get_repo_info()
            return True
        except httpx.HTTPStatusError:
            return False

    # === Branch Operations ===

    async def list_branches(self) -> List[BranchInfo]:
        """List all branches."""
        client = await self._get_client()
        response = await client.get(self._repo_path("branches"))
        response.raise_for_status()

        return [
            BranchInfo(
                name=b["name"],
                sha=b["commit"]["sha"],
                protected=b.get("protected", False),
            )
            for b in response.json()
        ]

    async def get_branch(self, branch: str) -> Optional[BranchInfo]:
        """Get specific branch info."""
        client = await self._get_client()
        try:
            response = await client.get(self._repo_path(f"branches/{branch}"))
            response.raise_for_status()
            b = response.json()
            return BranchInfo(
                name=b["name"],
                sha=b["commit"]["sha"],
                protected=b.get("protected", False),
            )
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            raise

    async def branch_exists(self, branch: str) -> bool:
        """Check if branch exists."""
        return await self.get_branch(branch) is not None

    async def create_branch(
        self,
        branch_name: str,
        from_branch: Optional[str] = None,
        branch_type: Optional[BranchType] = None,
    ) -> BranchInfo:
        """
        Create a new branch.

        Args:
            branch_name: Name for the new branch (or just the ticket/feature name)
            from_branch: Branch to create from (defaults to default_branch)
            branch_type: Optional type prefix (feature/, bugfix/, etc.)
        """
        from_branch = from_branch or self.default_branch

        # Build full branch name
        if branch_type:
            full_name = f"{branch_type.value}/{branch_name}"
        else:
            full_name = branch_name

        # Get SHA of source branch
        source = await self.get_branch(from_branch)
        if not source:
            raise GitHubAPIError(f"Source branch '{from_branch}' not found")

        # Create branch via refs API
        client = await self._get_client()
        response = await client.post(
            self._repo_path("git/refs"),
            json={
                "ref": f"refs/heads/{full_name}",
                "sha": source.sha,
            },
        )

        if response.status_code == 422:
            # Branch already exists
            existing = await self.get_branch(full_name)
            if existing:
                return existing
            raise GitHubAPIError(f"Failed to create branch: {response.text}")

        response.raise_for_status()
        return BranchInfo(name=full_name, sha=source.sha)

    async def delete_branch(self, branch: str) -> bool:
        """Delete a branch."""
        client = await self._get_client()
        response = await client.delete(self._repo_path(f"git/refs/heads/{branch}"))

        if response.status_code == 204:
            return True
        if response.status_code == 422:
            # Branch doesn't exist or is protected
            return False
        response.raise_for_status()
        return True

    # === File Operations ===

    async def get_file(self, path: str, branch: Optional[str] = None) -> Optional[FileContent]:
        """
        Get file content from repository.

        Args:
            path: File path in repository
            branch: Branch to read from (defaults to default_branch)
        """
        branch = branch or self.default_branch
        client = await self._get_client()

        try:
            response = await client.get(
                self._repo_path(f"contents/{path}"),
                params={"ref": branch},
            )
            response.raise_for_status()
            data = response.json()

            if data.get("type") != "file":
                return None

            content = data.get("content", "")
            if data.get("encoding") == "base64":
                content = base64.b64decode(content).decode("utf-8")

            return FileContent(
                path=data["path"],
                content=content,
                sha=data["sha"],
            )
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            raise

    async def list_files(
        self, path: str = "", branch: Optional[str] = None, recursive: bool = False
    ) -> List[Dict[str, Any]]:
        """
        List files in a directory.

        Args:
            path: Directory path (empty for root)
            branch: Branch to list from
            recursive: If True, uses tree API for recursive listing
        """
        branch = branch or self.default_branch
        client = await self._get_client()

        if recursive:
            # Use tree API for recursive listing
            response = await client.get(
                self._repo_path(f"git/trees/{branch}"),
                params={"recursive": "1"},
            )
            response.raise_for_status()
            tree = response.json().get("tree", [])

            if path:
                # Filter to specific path
                path = path.rstrip("/") + "/"
                tree = [t for t in tree if t["path"].startswith(path)]

            return tree
        else:
            # Use contents API for single directory
            response = await client.get(
                self._repo_path(f"contents/{path}"),
                params={"ref": branch},
            )
            response.raise_for_status()
            return response.json()

    async def create_or_update_file(
        self,
        path: str,
        content: str,
        message: str,
        branch: Optional[str] = None,
        sha: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Create or update a file.

        Args:
            path: File path in repository
            content: File content (string)
            message: Commit message
            branch: Branch to commit to
            sha: Current file SHA (required for updates)
        """
        branch = branch or self.default_branch
        client = await self._get_client()

        # If no SHA provided, try to get existing file
        if sha is None:
            existing = await self.get_file(path, branch)
            if existing:
                sha = existing.sha

        # Base64 encode content
        content_b64 = base64.b64encode(content.encode()).decode()

        payload = {
            "message": message,
            "content": content_b64,
            "branch": branch,
        }

        if sha:
            payload["sha"] = sha

        response = await client.put(
            self._repo_path(f"contents/{path}"),
            json=payload,
        )
        response.raise_for_status()
        return response.json()

    async def delete_file(
        self,
        path: str,
        message: str,
        branch: Optional[str] = None,
        sha: Optional[str] = None,
    ) -> bool:
        """Delete a file."""
        branch = branch or self.default_branch
        client = await self._get_client()

        # Get SHA if not provided
        if sha is None:
            existing = await self.get_file(path, branch)
            if not existing:
                return False
            sha = existing.sha

        # Use request() method since delete() doesn't support json parameter
        response = await client.request(
            "DELETE",
            self._repo_path(f"contents/{path}"),
            json={
                "message": message,
                "sha": sha,
                "branch": branch,
            },
        )

        return response.status_code == 200

    # === Commit Operations ===

    async def get_commits(
        self, branch: Optional[str] = None, limit: int = 10, path: Optional[str] = None
    ) -> List[CommitInfo]:
        """
        Get recent commits.

        Args:
            branch: Branch to get commits from
            limit: Maximum number of commits
            path: Filter to commits affecting this path
        """
        branch = branch or self.default_branch
        client = await self._get_client()

        params = {"sha": branch, "per_page": limit}
        if path:
            params["path"] = path

        response = await client.get(self._repo_path("commits"), params=params)
        response.raise_for_status()

        return [
            CommitInfo(
                sha=c["sha"][:8],
                message=c["commit"]["message"].split("\n")[0],
                author=c["commit"]["author"]["name"],
                date=c["commit"]["author"]["date"],
                branch=branch,
            )
            for c in response.json()
        ]

    # === Pull Request Operations ===

    async def create_pull_request(
        self,
        title: str,
        head_branch: str,
        base_branch: Optional[str] = None,
        body: str = "",
    ) -> PullRequestInfo:
        """Create a pull request."""
        base_branch = base_branch or self.default_branch
        client = await self._get_client()

        response = await client.post(
            self._repo_path("pulls"),
            json={
                "title": title,
                "head": head_branch,
                "base": base_branch,
                "body": body,
            },
        )
        response.raise_for_status()
        pr = response.json()

        return PullRequestInfo(
            number=pr["number"],
            title=pr["title"],
            state=pr["state"],
            head_branch=pr["head"]["ref"],
            base_branch=pr["base"]["ref"],
            url=pr["html_url"],
        )

    async def list_pull_requests(
        self, state: str = "open", head_branch: Optional[str] = None
    ) -> List[PullRequestInfo]:
        """List pull requests."""
        client = await self._get_client()

        params = {"state": state}
        if head_branch:
            params["head"] = f"{self.owner}:{head_branch}"

        response = await client.get(self._repo_path("pulls"), params=params)
        response.raise_for_status()

        return [
            PullRequestInfo(
                number=pr["number"],
                title=pr["title"],
                state=pr["state"],
                head_branch=pr["head"]["ref"],
                base_branch=pr["base"]["ref"],
                url=pr["html_url"],
            )
            for pr in response.json()
        ]

    async def merge_pull_request(
        self,
        pr_number: int,
        merge_method: str = "squash",
        commit_message: Optional[str] = None,
    ) -> bool:
        """Merge a pull request."""
        client = await self._get_client()

        payload = {"merge_method": merge_method}
        if commit_message:
            payload["commit_message"] = commit_message

        response = await client.put(
            self._repo_path(f"pulls/{pr_number}/merge"),
            json=payload,
        )

        return response.status_code == 200

    # === Conveyor-Specific Operations ===

    async def ensure_conveyor_folder(self, branch: str) -> bool:
        """
        Ensure .conveyor/ folder exists in branch.

        Creates .conveyor/.gitkeep if folder doesn't exist.
        """
        existing = await self.get_file(".conveyor/.gitkeep", branch)
        if existing:
            return True

        await self.create_or_update_file(
            path=".conveyor/.gitkeep",
            content="# Conveyor OS artifacts folder\n",
            message="Initialize Conveyor OS artifacts folder",
            branch=branch,
        )
        return True

    async def save_stage_artifact(
        self,
        stage: str,
        file_name: str,
        content: str,
        branch: str,
        artifact_type: str = "output",
    ) -> Dict[str, Any]:
        """
        Save a stage artifact to GitHub.

        Artifacts are stored in .conveyor/{stage}/{type}/{file_name}
        """
        path = f".conveyor/{stage}/{artifact_type}/{file_name}"

        return await self.create_or_update_file(
            path=path,
            content=content,
            message=f"[Conveyor] Update {stage} {artifact_type}: {file_name}",
            branch=branch,
        )

    async def get_stage_artifacts(
        self, stage: str, branch: str, artifact_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get artifacts for a stage.

        Args:
            stage: Stage name
            branch: Branch to read from
            artifact_type: 'input', 'output', or None for all
        """
        if artifact_type:
            path = f".conveyor/{stage}/{artifact_type}"
        else:
            path = f".conveyor/{stage}"

        try:
            return await self.list_files(path, branch, recursive=True)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return []
            raise


class GitHubAPIError(Exception):
    """GitHub API error."""
    pass


# Factory function cache
_github_services: Dict[str, GitHubAPIService] = {}


async def get_github_service(project_id: str) -> GitHubAPIService:
    """
    Get or create GitHubAPIService for a project.

    Loads credentials from DatabaseService.
    """
    from services.database import get_database_service

    if project_id not in _github_services:
        db = get_database_service()
        creds = await db.get_integration(project_id, "git")

        if not creds:
            raise GitHubAPIError(f"No GitHub integration for project {project_id}")

        repo_url = creds.get("repositoryUrl", "")
        token = creds.get("pat", "")
        branch = creds.get("branch", "main")

        if not repo_url:
            raise GitHubAPIError(f"No repository URL configured for project {project_id}")

        # Use from_repo_url to parse owner/repo from URL
        _github_services[project_id] = GitHubAPIService.from_repo_url(
            repo_url=repo_url,
            token=token,
            default_branch=branch,
        )

    return _github_services[project_id]
