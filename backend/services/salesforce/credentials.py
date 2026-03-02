"""
Salesforce Credentials Management

Handles secure storage and retrieval of Salesforce org credentials.
"""

import os
import json
import base64
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass
from cryptography.fernet import Fernet


@dataclass
class SalesforceCredentials:
    """Salesforce org credentials"""
    instance_url: str                    # https://mycompany--dev.sandbox.my.salesforce.com
    username: Optional[str] = None       # user@company.com.sandbox
    access_token: Optional[str] = None   # OAuth access token
    refresh_token: Optional[str] = None  # For token refresh
    client_id: Optional[str] = None      # Connected App consumer key
    client_secret: Optional[str] = None  # Connected App consumer secret
    org_alias: Optional[str] = None      # CLI alias (e.g., "dev-sandbox")
    org_type: str = "sandbox"            # sandbox, production, scratch


class SalesforceCredentialManager:
    """
    Manages Salesforce credentials storage.

    Credentials are stored encrypted in project_details.json
    under integrations.salesforce field.
    """

    def __init__(self, workspace_path: str):
        self.workspace_path = Path(workspace_path)
        self._fernet = self._init_encryption()

    def _init_encryption(self) -> Fernet:
        """Initialize encryption."""
        key = os.getenv("SALESFORCE_ENCRYPTION_KEY")

        if not key:
            key_file = self.workspace_path / ".salesforce_key"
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

    def store(self, project_id: str, credentials: SalesforceCredentials) -> bool:
        """Store Salesforce credentials (sensitive fields encrypted)."""
        project = self._load_project(project_id)

        if "integrations" not in project:
            project["integrations"] = {}

        sf_data = {
            "instance_url": credentials.instance_url,
            "username": credentials.username,
            "org_alias": credentials.org_alias,
            "org_type": credentials.org_type,
            "client_id": credentials.client_id,
        }

        # Encrypt sensitive fields
        if credentials.access_token:
            sf_data["access_token_encrypted"] = self._encrypt(credentials.access_token)
        if credentials.refresh_token:
            sf_data["refresh_token_encrypted"] = self._encrypt(credentials.refresh_token)
        if credentials.client_secret:
            sf_data["client_secret_encrypted"] = self._encrypt(credentials.client_secret)

        project["integrations"]["salesforce"] = sf_data
        self._save_project(project_id, project)
        return True

    def get(self, project_id: str) -> Optional[SalesforceCredentials]:
        """Retrieve Salesforce credentials."""
        project = self._load_project(project_id)
        sf_data = project.get("integrations", {}).get("salesforce")

        if not sf_data:
            return None

        return SalesforceCredentials(
            instance_url=sf_data.get("instance_url", ""),
            username=sf_data.get("username"),
            access_token=self._decrypt(sf_data.get("access_token_encrypted", "")),
            refresh_token=self._decrypt(sf_data.get("refresh_token_encrypted", "")),
            client_id=sf_data.get("client_id"),
            client_secret=self._decrypt(sf_data.get("client_secret_encrypted", "")),
            org_alias=sf_data.get("org_alias"),
            org_type=sf_data.get("org_type", "sandbox")
        )

    def exists(self, project_id: str) -> bool:
        """Check if Salesforce credentials exist."""
        try:
            project = self._load_project(project_id)
            sf_data = project.get("integrations", {}).get("salesforce", {})
            return bool(sf_data.get("instance_url"))
        except Exception:
            return False

    def is_authorized(self, project_id: str) -> bool:
        """Check if org is authorized (has valid access token)."""
        creds = self.get(project_id)
        return bool(creds and creds.access_token)

    def clear(self, project_id: str) -> bool:
        """Clear Salesforce credentials."""
        project = self._load_project(project_id)
        if "integrations" in project:
            project["integrations"].pop("salesforce", None)
            self._save_project(project_id, project)
        return True

    def update_tokens(
        self,
        project_id: str,
        access_token: str,
        refresh_token: Optional[str] = None
    ) -> bool:
        """Update OAuth tokens after refresh."""
        creds = self.get(project_id)
        if not creds:
            return False

        creds.access_token = access_token
        if refresh_token:
            creds.refresh_token = refresh_token

        return self.store(project_id, creds)
