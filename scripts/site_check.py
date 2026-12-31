#!/usr/bin/env python3
"""
55Digital AI Toolkit - Website Uptime Check
=============================================================
Purpose  : Check that each client's website answers (HTTP) and keep a history, so the dashboard
           can show a green/red globe on the client card and a "Website" tab.
           No Google Ads API, no LLM calls. Standard library only.
Setup    : none. Domains come from clients.json ("domain").
Usage    : python3 scripts/site_check.py <slug>      one client
           python3 scripts/site_check.py --all       every client with a domain (parallel)
Output   : clients/<slug>/data/site_checks.json (last 30 days)
Rules    : UP   = HTTP < 400, or 401/403/429 (the server is alive, it only blocks bots).
           DOWN = timeout, refused, DNS or TLS failure, or HTTP 404/5xx on the home page.
           A failed check is retried once so one network blip is not shown as an outage.
"""

import json
import os
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import importlib  # noqa: E402
# the same env overrides as build_dashboard.py
CLIENTS = importlib.import_module(os.environ.get("PPC_CLIENT_REGISTRY_MODULE", "client_registry")).CLIENTS

WORKSPACE = Path(__file__).resolve().parents[1]
CLIENTS_DIR = Path(os.environ.get("PPC_CLIENTS_DIR", WORKSPACE / "clients"))
TIMEOUT = 15          # seconds per request
MAX_HISTORY = 800     # hard cap on checks kept per client
KEEP_DAYS = 30        # checks older than this are dropped on every run (hourly runs = ~720 checks)
UA = "Mozilla/5.0 (compatible; SiteCheck/1.0)"
ALIVE_BLOCKED = {401, 403, 429}  # server answered, just refuses bots


def _fetch(url: str) -> dict:
    """One GET request. Returns {status, ms, error, final_url}; status is None on network failure."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=ssl.create_default_context()) as r:
            r.read(2048)  # touch the body so a hung server is caught
            return {"status": r.status, "ms": int((time.time() - t0) * 1000), "error": None, "final_url": r.geturl()}
    except urllib.error.HTTPError as e:  # the server answered with 4xx/5xx
        return {"status": e.code, "ms": int((time.time() - t0) * 1000), "error": None, "final_url": url}
    except urllib.error.URLError as e:
        reason = e.reason
        if isinstance(reason, (socket.timeout, TimeoutError)):
            err = "timeout"
        elif isinstance(reason, ssl.SSLError):
            err = f"TLS error: {reason}"
        else:
            err = f"{type(reason).__name__}: {reason}"
        return {"status": None, "ms": int((time.time() - t0) * 1000), "error": err, "final_url": url}
    except (socket.timeout, TimeoutError):
        return {"status": None, "ms": int((time.time() - t0) * 1000), "error": "timeout", "final_url": url}
    except Exception as e:  # noqa: BLE001 - any other transport error is an outage for our purposes
        return {"status": None, "ms": int((time.time() - t0) * 1000), "error": f"{type(e).__name__}: {e}", "final_url": url}


def _is_up(status) -> bool:
    return status is not None and (status < 400 or status in ALIVE_BLOCKED)


def check_domain(domain: str) -> dict:
    """Check https first, then http; retry the whole thing once if both fail."""
    res = None
    for attempt in range(2):
        for scheme in ("https", "http"):
            res = _fetch(f"{scheme}://{domain}/")
            if _is_up(res["status"]):
                note = "https failed, http works" if scheme == "http" else None
                return {"ok": True, "status": res["status"], "ms": res["ms"], "error": None, "note": note}
        if attempt == 0:
            time.sleep(3)
    err = res["error"] or f"HTTP {res['status']}"
    return {"ok": False, "status": res["status"], "ms": res["ms"], "error": err, "note": None}


def history_path(slug: str) -> Path:
    return CLIENTS_DIR / slug / "data" / "site_checks.json"


def load_history(slug: str) -> dict:
    p = history_path(slug)
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    return {"domain": None, "checks": []}


def run_check(slug: str):
    """Check one client's site, append to its history file, return the new check (None if no domain)."""
    meta = CLIENTS.get(slug) or {}
    domain = meta.get("domain")
    if not domain or meta.get("archived"):
        return None
    result = check_domain(domain)
    result["t"] = datetime.now().isoformat(timespec="seconds")
    hist = load_history(slug)
    hist["domain"] = domain
    cutoff = (datetime.now() - timedelta(days=KEEP_DAYS)).isoformat(timespec="seconds")
    kept = [x for x in (hist.get("checks") or []) if x.get("t", "") >= cutoff]
    hist["checks"] = kept[-(MAX_HISTORY - 1):] + [result]
    p = history_path(slug)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


def format_report_lines(slug: str, result: dict) -> list:
    """Text block appended to the daily-check log."""
    domain = CLIENTS[slug]["domain"]
    lines = ["\n## 7. WEBSITE"]
    if result["ok"]:
        extra = f" ({result['note']})" if result.get("note") else ""
        lines.append(f"  [OK]   {domain} answers: HTTP {result['status']} in {result['ms']} ms{extra}")
    else:
        lines.append(f"  [DOWN] {domain} is NOT reachable: {result['error']}")
        lines.append("         Ads are sending paid clicks to a dead page - contact the site's hosting.")
    return lines


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(2)
    slugs = ([s for s, m in CLIENTS.items() if m.get("domain") and not m.get("archived")]
             if args[0] == "--all" else [args[0]])
    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(run_check, slugs))
    down = 0
    for slug, r in zip(slugs, results):
        if r is None:
            print(f"{slug:16} no domain / archived - skipped")
            continue
        down += 0 if r["ok"] else 1
        print(f"{slug:16} {'UP  ' if r['ok'] else 'DOWN'} {CLIENTS[slug]['domain']:24} "
              f"{r['status'] or '-':>4} {r['ms']:>6} ms  {r['error'] or ''}")
    sys.exit(1 if down else 0)


if __name__ == "__main__":
    main()
