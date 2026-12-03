"""
Google OAuth2 authentication and service builder.
Handles OAuth flow, token storage, token refresh, and building Google API service objects.
"""

import os
from pathlib import Path
from google.oauth2.credentials import Credentials
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

# Where tokens get stored
# Override with GW_TOKEN_DIR to run one server instance per Google account
TOKEN_DIR = Path(os.environ.get("GW_TOKEN_DIR", Path.home() / ".gw-mcp")).expanduser()
TOKEN_FILE = TOKEN_DIR / "token.json"
CREDS_FILE = TOKEN_DIR / "credentials.json"

# All scopes needed for full workspace access
SCOPES = [
    "https://mail.google.com/",
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/presentations",
    "https://www.googleapis.com/auth/forms.body",
    "https://www.googleapis.com/auth/forms.responses.readonly",
    "https://www.googleapis.com/auth/tasks",
    "https://www.googleapis.com/auth/contacts",
    "https://www.googleapis.com/auth/meetings.space.created",
    "https://www.googleapis.com/auth/meetings.space.readonly",
]

# Service cache so we don't rebuild on every call
_service_cache: dict = {}


_REAUTH_MSG = (
    "Run auth setup from a terminal, then restart the MCP server:\n"
    "  cd /Users/spramanik/Projects/google-workspace-mcp\n"
    f"  GW_TOKEN_DIR={TOKEN_DIR} uv run auth_setup.py"
)


def _get_credentials() -> Credentials:
    """Get valid OAuth2 credentials, refreshing silently or raising with clear instructions."""
    creds = None

    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except RefreshError:
                TOKEN_FILE.unlink(missing_ok=True)
                raise RuntimeError(
                    "Token refresh failed (token expired or revoked).\n" + _REAUTH_MSG
                )
            TOKEN_DIR.mkdir(parents=True, exist_ok=True)
            TOKEN_FILE.write_text(creds.to_json())
        else:
            raise RuntimeError("No valid token found.\n" + _REAUTH_MSG)

    return creds


def get_service(service_name: str, version: str):
    """Build and cache a Google API service object."""
    cache_key = f"{service_name}:{version}"
    if cache_key not in _service_cache:
        creds = _get_credentials()
        _service_cache[cache_key] = build(service_name, version, credentials=creds)
    return _service_cache[cache_key]


def clear_cache():
    """Clear the service cache (useful after re-auth)."""
    _service_cache.clear()
