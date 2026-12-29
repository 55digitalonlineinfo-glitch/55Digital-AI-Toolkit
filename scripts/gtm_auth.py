"""One-time OAuth login for the Google Tag Manager API (read-only to start with).

Purpose: get a separate refresh token for GTM, stored in scripts/.gtm-token.json
(gitignored). Deliberately does NOT touch google-ads.yaml, so the existing Google
Ads / GA4 / Drive token keeps working unchanged.

Setup:
  1. The Tag Manager API must be enabled in the Google Cloud project that owns the
     client_id in google-ads.yaml (APIs & Services > Library > Tag Manager API).
  2. Run:  .venv/bin/python scripts/gtm_auth.py   and approve in the browser using
     the Google account that has access to the GTM container.

To allow creating draft changes later, add the edit scope below and run again:
  https://www.googleapis.com/auth/tagmanager.edit.containers

"""
import json
import os

import yaml
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/tagmanager.readonly",
    "https://www.googleapis.com/auth/tagmanager.edit.containers",
]
HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN_PATH = os.path.join(HERE, ".gtm-token.json")


def main():
    with open(os.path.join(HERE, "..", "google-ads.yaml")) as f:
        cfg = yaml.safe_load(f)
    client_config = {
        "installed": {
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    }
    flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
    creds = flow.run_local_server(port=8080, prompt="consent", access_type="offline")
    data = {
        "client_id": cfg["client_id"],
        "client_secret": cfg["client_secret"],
        "refresh_token": creds.refresh_token,
        "token_uri": "https://oauth2.googleapis.com/token",
        "scopes": SCOPES,
    }
    fd = os.open(TOKEN_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)
    print("Saved GTM token to", TOKEN_PATH, "(scopes:", ", ".join(SCOPES) + ")")


if __name__ == "__main__":
    main()
