#!/usr/bin/env python3
"""
cleanup_old_reports.py - delete old local reports, logs and audit output.

Scope    clients/<slug>/reports/, plus guidelines/ and seo-audits/ if you have them.

Rules    Never deleted: report_data/ and report_data_*.json, live monthly report pages
         (<slug>.html, <slug>-YYYY-MM.html) and, when hosting credentials are set, any local file
         that is also on the server in /reports/ (same name or same bytes).
         Deleted: everything else older than --days (default 30). Age is the YYYY-MM-DD in the name,
         else the newest modification time. Undated folders are aged item by item.
         Older report HTML is removed at once only when the client's live page is confirmed online.

Safety   Dry-run by default; nothing is removed without --confirm. If the server cannot be checked
         (or no scripts/.hostinger-credentials), report HTML is never touched.

Usage    python3 scripts/cleanup_old_reports.py [--days 30] [--confirm]
"""

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[1]
CREDS = WORKSPACE / "scripts" / ".hostinger-credentials"
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
MONTH_HTML_RE = r"^{slug}(-\d{{4}}-\d{{2}})?\.html$"   # live builder output names


# ---------- server side (read-only) ----------

def load_creds():
    creds = {}
    for line in CREDS.read_text().splitlines():
        m = re.match(r'\s*(?:export\s+)?(\w+)=["\']?([^"\']*)["\']?\s*$', line)
        if m:
            creds[m.group(1)] = m.group(2)
    return creds


def curl_ftp(creds, path, timeout=60):
    url = f"ftp://{creds['FTP_HOST']}:{creds.get('FTP_PORT', '21')}/{path}"
    r = subprocess.run(["curl", "-s", "--ftp-ssl", "-k", "--connect-timeout", "20", "--max-time", str(timeout),
                        "--user", f"{creds['FTP_USER']}:{creds['FTP_PASS']}", url], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"curl exit {r.returncode} for {path}")
    return r.stdout


def remote_reports(creds):
    """{filename: size} of everything in the server's reports/ folder."""
    out = {}
    for line in curl_ftp(creds, "reports/").decode("utf-8", "replace").splitlines():
        parts = line.split(None, 8)
        if len(parts) == 9 and not parts[0].startswith("d"):
            out[parts[8]] = int(parts[4])
    if not out:
        raise RuntimeError("empty listing")
    return out


# ---------- local side ----------

def age_date(p: Path):
    """Date from the name, else the newest mtime inside (folders) / of the file."""
    m = DATE_RE.search(p.name)
    if m:
        try:
            return date.fromisoformat(m.group(1))
        except ValueError:
            pass
    newest = p.stat().st_mtime
    if p.is_dir():
        for q in p.rglob("*"):
            try:
                newest = max(newest, q.stat().st_mtime)
            except OSError:
                pass
    return datetime.fromtimestamp(newest).date()


def size_of(p: Path):
    if p.is_file():
        return p.stat().st_size
    return sum(q.stat().st_size for q in p.rglob("*") if q.is_file())


def is_data(p: Path):
    return p.name == "report_data" or p.name.startswith("report_data_")


def age_items(container: Path, cutoff, plan, why):
    """Age every entry of `container`; dated or file entries as a whole, undated folders one level down."""
    for p in sorted(container.iterdir()):
        if is_data(p) or p.name.startswith("."):
            continue
        if p.is_dir() and not DATE_RE.search(p.name):
            age_items(p, cutoff, plan, why)     # undated container: look inside
            plan["empty_dirs"].append(p)
            continue
        if age_date(p) < cutoff:
            plan["delete"].append((p, why))


def build_plan(days):
    cutoff = date.today() - timedelta(days=days)
    plan = {"delete": [], "empty_dirs": [], "protected": [], "notes": []}

    remote = None
    try:
        creds = load_creds()
        remote = remote_reports(creds)
    except Exception as e:
        plan["notes"].append(f"Server listing failed ({e}) - report HTML is left alone this run.")
    remote_hash = {}

    def hosted_identical(f: Path):
        """True if the local file's bytes equal a server file of the same size."""
        if remote is None:
            return False
        size = f.stat().st_size
        local = hashlib.sha256(f.read_bytes()).hexdigest()
        for name, rsize in remote.items():
            if rsize != size:
                continue
            if name not in remote_hash:
                try:
                    remote_hash[name] = hashlib.sha256(curl_ftp(creds, f"reports/{name}")).hexdigest()
                except Exception:
                    remote_hash[name] = None
            if remote_hash[name] == local:
                return name
        return False

    for reports in sorted(WORKSPACE.glob("clients/*/reports")):
        slug = reports.parent.name
        live_online = remote is not None and f"{slug}.html" in remote
        for p in sorted(reports.iterdir()):
            if p.name.startswith(".") or is_data(p):
                continue
            is_report_html = p.is_file() and re.search(r"\.html(\.bak.*)?$", p.name)
            if is_report_html:
                if re.match(MONTH_HTML_RE.format(slug=re.escape(slug)), p.name) or (remote and p.name in remote):
                    plan["protected"].append((p, "live /reports file"))
                    continue
                if remote is None:
                    plan["protected"].append((p, "server not reachable"))
                    continue
                twin = hosted_identical(p)
                if twin:
                    plan["protected"].append((p, f"same bytes as live reports/{twin}"))
                    continue
                if live_online:
                    plan["delete"].append((p, f"old report, live one hosted at /reports/{slug}"))
                    continue
            if p.is_dir() and not DATE_RE.search(p.name):
                age_items(p, cutoff, plan, f"older than {days} days")
                plan["empty_dirs"].append(p)
            elif age_date(p) < cutoff:
                plan["delete"].append((p, f"older than {days} days"))

    for own in ("guidelines", "seo-audits"):
        d = WORKSPACE / own
        if d.is_dir():
            age_items(d, cutoff, plan, f"older than {days} days")
    return cutoff, plan


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=30, help="retention window in days (default 30)")
    ap.add_argument("--confirm", action="store_true", help="actually delete (default: dry-run)")
    args = ap.parse_args()

    cutoff, plan = build_plan(args.days)
    print(f"{datetime.now():%Y-%m-%d %H:%M}  cleanup, keep items dated on/after {cutoff}  "
          f"mode={'DELETE' if args.confirm else 'DRY-RUN'}")
    for n in plan["notes"]:
        print("NOTE:", n)

    total = 0
    for p, why in plan["delete"]:
        sz = size_of(p); total += sz
        print(f"  delete  {p.relative_to(WORKSPACE)}{'/' if p.is_dir() else ''}  ({sz/1024:.0f} KB, {why})")
    print(f"TOTAL: {len(plan['delete'])} item(s), {total/1024/1024:.1f} MB")
    for p, why in plan["protected"]:
        print(f"  keep    {p.relative_to(WORKSPACE)}  ({why})")

    if not args.confirm:
        print("Dry-run only - add --confirm to delete.")
        return
    for p, _ in plan["delete"]:
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()
    # remove containers left empty (deepest first); never the reports/ roots themselves
    for d in sorted(set(plan["empty_dirs"]), key=lambda x: len(x.parts), reverse=True):
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()
    print(f"Deleted {len(plan['delete'])} item(s). Rebuild the dashboard to pick up the smaller data set.")


if __name__ == "__main__":
    sys.exit(main())
