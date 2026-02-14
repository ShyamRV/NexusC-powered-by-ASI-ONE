"""
ONE-TIME SCRIPT — Regenerate YouTube OAuth refresh token with both required scopes.

Your old token only has youtube.upload scope.
This script adds the youtube scope needed for setting custom thumbnails.

Usage:
  python get_refresh_token.py

Then copy the printed YOUTUBE_REFRESH_TOKEN into config/.env and delete this file.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent / "config" / ".env")

YOUTUBE_CLIENT_ID     = os.getenv("YOUTUBE_CLIENT_ID")
YOUTUBE_CLIENT_SECRET = os.getenv("YOUTUBE_CLIENT_SECRET")

if not YOUTUBE_CLIENT_ID or not YOUTUBE_CLIENT_SECRET:
    print("ERROR: YOUTUBE_CLIENT_ID or YOUTUBE_CLIENT_SECRET missing in config/.env"); exit(1)

try:
    from google_auth_oauthlib.flow import InstalledAppFlow
except ImportError:
    print("ERROR: Run: pip install google-auth-oauthlib"); exit(1)

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",   # required for setting thumbnails
]

print("\nOpening browser for Google OAuth...")
print("Log in and grant BOTH permissions when prompted.\n")

flow = InstalledAppFlow.from_client_config(
    {"installed": {
        "client_id":     YOUTUBE_CLIENT_ID,
        "client_secret": YOUTUBE_CLIENT_SECRET,
        "redirect_uris": ["urn:ietf:wg:oauth:2.0:oob", "http://localhost"],
        "auth_uri":      "https://accounts.google.com/o/oauth2/auth",
        "token_uri":     "https://oauth2.googleapis.com/token"
    }},
    scopes=SCOPES
)
creds = flow.run_local_server(port=0)

print("\n" + "=" * 60)
print("SUCCESS! Copy this into config/.env:")
print("=" * 60)
print(f"\nYOUTUBE_REFRESH_TOKEN={creds.refresh_token}\n")
print("=" * 60)
print("\nDelete this file after updating config/.env")
