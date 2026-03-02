"""
Encryption utilities for sensitive credential storage.

Uses Fernet symmetric encryption from cryptography library.
Encryption key is derived from DATABASE_URL to keep it simple.
In production, use a proper key management service (AWS KMS, HashiCorp Vault, etc.)
"""

import os
import json
import base64
import hashlib
from typing import Any, Dict, Optional

from cryptography.fernet import Fernet


def _get_encryption_key() -> bytes:
    """
    Generate encryption key from DATABASE_URL.

    In production, use a proper secret management solution.
    """
    secret = os.getenv("DATABASE_URL", "default-secret-key-change-me")
    # Hash to get consistent 32 bytes, then base64 encode for Fernet
    key_bytes = hashlib.sha256(secret.encode()).digest()
    return base64.urlsafe_b64encode(key_bytes)


_fernet: Optional[Fernet] = None


def _get_fernet() -> Fernet:
    """Get or create Fernet instance."""
    global _fernet
    if _fernet is None:
        _fernet = Fernet(_get_encryption_key())
    return _fernet


def encrypt_credentials(credentials: Dict[str, Any]) -> str:
    """
    Encrypt credentials dictionary to a string.

    Args:
        credentials: Dictionary with sensitive data (tokens, passwords)

    Returns:
        Base64-encoded encrypted string
    """
    if not credentials:
        return ""

    json_str = json.dumps(credentials)
    encrypted = _get_fernet().encrypt(json_str.encode())
    return encrypted.decode()


def decrypt_credentials(encrypted_str: str) -> Dict[str, Any]:
    """
    Decrypt credentials string back to dictionary.

    Args:
        encrypted_str: Base64-encoded encrypted string

    Returns:
        Dictionary with credentials
    """
    if not encrypted_str:
        return {}

    try:
        decrypted = _get_fernet().decrypt(encrypted_str.encode())
        return json.loads(decrypted.decode())
    except Exception:
        # Log error in production
        return {}
