#!/usr/bin/env python3
"""
55Digital AI Toolkit - Spend Today Check
=============================================================
Purpose  : For every client, read today's Google Ads spend (in the account's own
           timezone) so the dashboard can show a green $ icon (spending) or a red
           one (no spend today) next to the website globe on the client cards.
           Read-only, one small GAQL query per account. Stdlib + google-ads.

Setup    : none. Customer IDs, timezone, currency, optional campaign_ids and
           credentials_file come from the client registry.
Usage    : python3 scripts/spend_today.py <slug>   one client
           python3 scripts/spend_today.py --all    every non-archived client
Output   : clients/<slug>/data/spend_today.json  {t, date, cost, currency}
           (overwritten on every run; a failed query leaves the old file, the
           dashboard greys the icon when the file is older than 3 hours)
Env      : PPC_CLIENT_REGISTRY_MODULE / PPC_CLIENTS_DIR - use another client registry
           and clients folder for a second dashboard, same as site_check.py.
Changelog: 2026-12-31  Initial version.
"""

import importlib
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
CLIENTS = importlib.import_module(os.environ.get("PPC_CLIENT_REGISTRY_MODULE", "client_registry")).CLIENTS

WORKSPACE = Path(__file__).resolve().parents[1]
CLIENTS_DIR = Path(os.environ.get("PPC_CLIENTS_DIR", WORKSPACE / "clients"))
API_TIMEOUT_S = 60
COUNTRY_TZ = {"PL": "Europe/Warsaw", "UA": "Europe/Kyiv", "DE": "Europe/Berlin", "GB": "Europe/London", "US": "America/New_York"}  # fallback when a client has no "timezone"


def accounts_of(meta):
    """[(customer_id, GAQL filter)] - one unfiltered account unless the registry lists "campaign_ids"."""
    ids = meta.get("campaign_ids")
    if not ids:
        return [(meta["customer_id"], "")]
    return [(cid, f" AND campaign.id IN ({','.join(map(str, v))})") for cid, v in ids.items()]


def spend_today(slug, ga_clients):
    from google.ads.googleads.client import GoogleAdsClient

    meta = CLIENTS[slug]
    cred = meta.get("credentials_file", "google-ads.yaml")
    if cred not in ga_clients:  # one client object per credentials file
        ga_clients[cred] = GoogleAdsClient.load_from_storage(str(WORKSPACE / cred))
    ga = ga_clients[cred].get_service("GoogleAdsService")
    try:
        tz = ZoneInfo(meta.get("timezone") or "")
    except Exception:  # missing or not an IANA name (e.g. "warsaw") -> country default
        tz = ZoneInfo(COUNTRY_TZ.get(meta.get("country", ""), "UTC"))
    today = datetime.now(tz).date().isoformat()
    micros = 0
    for cid, only in accounts_of(meta):
        q = f"SELECT metrics.cost_micros FROM campaign WHERE segments.date = '{today}'{only}"
        micros += sum(r.metrics.cost_micros for r in ga.search(customer_id=cid, query=q, timeout=API_TIMEOUT_S))
    out = {"t": datetime.now().isoformat(timespec="seconds"), "date": today,
           "cost": round(micros / 1e6, 2), "currency": meta.get("currency", "")}
    p = CLIENTS_DIR / slug / "data" / "spend_today.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(2)
    slugs = ([s for s, m in CLIENTS.items() if m.get("customer_id") and not m.get("archived")]
             if args[0] == "--all" else [args[0]])
    ga_clients, failed = {}, 0
    for slug in slugs:
        if not (CLIENTS_DIR / slug).is_dir():
            continue  # registry entry without a client folder (nothing to show it on)
        try:
            r = spend_today(slug, ga_clients)
            print(f"{slug:16} {r['cost']:>10.2f} {r['currency']}  ({r['date']})")
        except Exception as e:  # noqa: BLE001 - one bad account must not stop the rest
            failed += 1
            print(f"{slug:16} FAILED: {str(e)[:120]}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
