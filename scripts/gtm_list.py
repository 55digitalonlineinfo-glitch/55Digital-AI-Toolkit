"""Read-only listing of Google Tag Manager accounts, containers, triggers, tags, variables.

Purpose: see the real trigger / tag / variable names before building anything.
Makes no changes.

Usage:
  .venv/bin/python scripts/gtm_list.py                         # accounts + containers
  .venv/bin/python scripts/gtm_list.py ACCOUNT_ID CONTAINER_ID  # triggers, tags, variables

Requires scripts/.gtm-token.json (run scripts/gtm_auth.py once).

Set GTM_TOKEN_FILE=<file name in scripts/> to use a second Google account's token.

"""
import json
import os
import sys

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

HERE = os.path.dirname(os.path.abspath(__file__))


def service():
    with open(os.path.join(HERE, os.environ.get("GTM_TOKEN_FILE", ".gtm-token.json"))) as f:
        d = json.load(f)
    creds = Credentials(
        None,
        refresh_token=d["refresh_token"],
        token_uri=d["token_uri"],
        client_id=d["client_id"],
        client_secret=d["client_secret"],
        scopes=d["scopes"],
    )
    return build("tagmanager", "v2", credentials=creds, cache_discovery=False)


def main():
    svc = service()
    if len(sys.argv) < 3:
        for acc in svc.accounts().list().execute().get("account", []):
            print(f"ACCOUNT {acc['accountId']}  {acc['name']}")
            conts = svc.accounts().containers().list(parent=acc["path"]).execute().get("container", [])
            for c in conts:
                print(f"   CONTAINER {c['containerId']}  {c['name']}  ({c.get('publicId', '')})  {', '.join(c.get('usageContext', []))}")
        return
    parent = f"accounts/{sys.argv[1]}/containers/{sys.argv[2]}"
    ws = svc.accounts().containers().workspaces().list(parent=parent).execute().get("workspace", [])
    print("WORKSPACES:", ", ".join(f"{w['workspaceId']}:{w['name']}" for w in ws))
    wpath = ws[0]["path"]
    print("\nTRIGGERS")
    for t in svc.accounts().containers().workspaces().triggers().list(parent=wpath).execute().get("trigger", []):
        print(f"  {t['triggerId']:>4}  {t['type']:<22} {t['name']}")
    print("\nTAGS")
    for t in svc.accounts().containers().workspaces().tags().list(parent=wpath).execute().get("tag", []):
        print(f"  {t['tagId']:>4}  {t['type']:<10} {t['name']}")
    print("\nVARIABLES")
    for v in svc.accounts().containers().workspaces().variables().list(parent=wpath).execute().get("variable", []):
        print(f"  {v['variableId']:>4}  {v['type']:<8} {v['name']}")


if __name__ == "__main__":
    main()
