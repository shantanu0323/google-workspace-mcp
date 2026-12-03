"""
Standalone auth setup script. Run this from a terminal BEFORE starting the MCP server.

Usage:
    uv run auth_setup.py
    uv run auth_setup.py --client-secrets ~/Downloads/client_secret.json

Opens a browser for Google OAuth, saves the token to ~/.gw-mcp/token.json
(or $GW_TOKEN_DIR/token.json when GW_TOKEN_DIR is set).
Re-run any time the token is revoked or the MCP server reports auth errors.
"""

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

TOKEN_DIR = Path(os.environ.get("GW_TOKEN_DIR", Path.home() / ".gw-mcp")).expanduser()
TOKEN_FILE = TOKEN_DIR / "token.json"
CREDS_FILE = TOKEN_DIR / "credentials.json"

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


def main():
    parser = argparse.ArgumentParser(description="Set up Google OAuth token for gw-mcp")
    parser.add_argument(
        "--client-secrets",
        metavar="PATH",
        help="Path to client_secret_*.json downloaded from Google Cloud Console. "
             f"Copies it to {TOKEN_DIR}/credentials.json and uses it for auth.",
    )
    args = parser.parse_args()

    TOKEN_DIR.mkdir(parents=True, exist_ok=True)

    # If a client secrets file was provided, copy it into place
    if args.client_secrets:
        src = Path(args.client_secrets).expanduser().resolve()
        if not src.exists():
            print(f"Error: file not found: {src}", file=sys.stderr)
            sys.exit(1)
        shutil.copy(src, CREDS_FILE)
        print(f"Copied client secrets to {CREDS_FILE}")

    if not CREDS_FILE.exists():
        print(
            f"Error: no credentials file found at {CREDS_FILE}\n"
            "Either:\n"
            "  1. Run with --client-secrets /path/to/client_secret.json\n"
            f"  2. Manually place your credentials.json at {CREDS_FILE}",
            file=sys.stderr,
        )
        sys.exit(1)

    # Validate the credentials file has the expected shape
    try:
        creds_data = json.loads(CREDS_FILE.read_text())
        if "installed" not in creds_data and "web" not in creds_data:
            print(
                f"Error: {CREDS_FILE} doesn't look like an OAuth client secret file.\n"
                "It should have an 'installed' or 'web' key at the top level.\n"
                "Download a fresh copy from Google Cloud Console → Credentials → your OAuth 2.0 Client ID → Download JSON.",
                file=sys.stderr,
            )
            sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Error: {CREDS_FILE} is not valid JSON: {e}", file=sys.stderr)
        sys.exit(1)

    print("Opening browser for Google OAuth...")
    print("Sign in with your Google account and approve all requested permissions.\n")

    flow = InstalledAppFlow.from_client_secrets_file(str(CREDS_FILE), SCOPES)
    # prompt='consent' forces a new refresh token every time (critical — without it,
    # Google may not return a refresh token if the user already authorized the app)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")

    TOKEN_FILE.write_text(creds.to_json())
    print(f"\nAuth successful. Token saved to {TOKEN_FILE}")
    print("You can now start the MCP server.")


if __name__ == "__main__":
    main()
