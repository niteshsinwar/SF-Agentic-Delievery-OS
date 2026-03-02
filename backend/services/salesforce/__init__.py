"""
Salesforce Service

Handles all Salesforce operations:
- SFDX project management
- Org authorization
- Metadata retrieval and deployment
- Credential management
"""

from .sfdx_service import SFDXService
from .credentials import SalesforceCredentials, SalesforceCredentialManager

__all__ = [
    "SFDXService",
    "SalesforceCredentials",
    "SalesforceCredentialManager"
]
