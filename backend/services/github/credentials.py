"""
GitHub Credentials Management

Handles secure storage and retrieval of GitHub credentials.
"""

import os
import json
import base64
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict
from cryptography.fernet import Fernet


@dataclass
class GitHubCredentials:
    """GitHub repository credentials"""
    repo_url: str                        # https://github.com/org/repo.git
    access_token: Optional[str] = None   # Personal Access Token
    username: Optional[str] = None       # GitHub username
    default_branch: str = "main"


class GitHubCredentialManager:
    """
    Manages GitHub credentials storage.

    Credentials are stored encrypted in project_details.json
    under integrations.github field.
    """

    def __init__(self, workspace_path: str):
        self.workspace_path = Path(workspace_path)
        self._fernet = self._init_encryption()

    def _init_encryption(self) -> Fernet:
        """Initialize encryption with key from env or file."""
        key = os.getenv("GITHUB_ENCRYPTION_KEY")

        if not key:
            key_file = self.workspace_path / ".github_key"
            if key_file.exists():
                key = key_file.read_text().strip()
            else:
                key = Fernet.generate_key().decode()
                key_file.write_text(key)
                os.chmod(key_file, 0o600)

        return Fernet(key.encode() if isinstance(key, str) else key)

    def _encrypt(self, data: str) -> str:
        """Encrypt sensitive data."""
        if not data:
            return ""
        encrypted = self._fernet.encrypt(data.encode())
        return base64.urlsafe_b64encode(encrypted).decode()

    def _decrypt(self, encrypted_data: str) -> str:
        """Decrypt sensitive data."""
        if not encrypted_data:
            return ""
        try:
            decoded = base64.urlsafe_b64decode(encrypted_data.encode())
            return self._fernet.decrypt(decoded).decode()
        except Exception:
            return ""

    def _get_project_path(self, project_id: str) -> Path:
        return self.workspace_path / project_id / "project_details.json"

    def _load_project(self, project_id: str) -> Dict[str, Any]:
        path = self._get_project_path(project_id)
        if not path.exists():
            raise ValueError(f"Project not found: {project_id}")
        with open(path, 'r') as f:
            return json.load(f)

    def _save_project(self, project_id: str, data: Dict[str, Any]):
        path = self._get_project_path(project_id)
        with open(path, 'w') as f:
            json.dump(data, f, indent=2, default=str)

    def store(self, project_id: str, credentials: GitHubCredentials) -> bool:
        """Store GitHub credentials (token encrypted)."""
        project = self._load_project(project_id)

        if "integrations" not in project:
            project["integrations"] = {}

        project["integrations"]["github"] = {
            "repo_url": credentials.repo_url,
            "username": credentials.username,
            "default_branch": credentials.default_branch,
            "access_token_encrypted": self._encrypt(credentials.access_token) if credentials.access_token else ""
        }

        self._save_project(project_id, project)
        return True

    def get(self, project_id: str) -> Optional[GitHubCredentials]:
        """Retrieve GitHub credentials."""
        project = self._load_project(project_id)
        github_data = project.get("integrations", {}).get("github")

        if not github_data:
            return None

        return GitHubCredentials(
            repo_url=github_data.get("repo_url", ""),
            access_token=self._decrypt(github_data.get("access_token_encrypted", "")),
            username=github_data.get("username"),
            default_branch=github_data.get("default_branch", "main")
        )

    def exists(self, project_id: str) -> bool:
        """Check if GitHub credentials exist."""
        try:
            project = self._load_project(project_id)
            github_data = project.get("integrations", {}).get("github", {})
            return bool(github_data.get("repo_url"))
        except Exception:
            return False

    def clear(self, project_id: str) -> bool:
        """Clear GitHub credentials."""
        project = self._load_project(project_id)
        if "integrations" in project:
            project["integrations"].pop("github", None)
            self._save_project(project_id, project)
        return True
