#!/usr/bin/env python3
"""
audit_rows_check.py - stops an audit PDF whose rows have obvious description gaps.

Purpose
    Catches what a machine can see of the "Row format" rules in /55-google-ads-audit. It cannot
    judge whether the reasoning is good.
      1. an empty Item, Finding, Why fix it, If we do not fix it or How to fix it
      2. filler such as "no risk" or "checked for completeness"
      3. a Finding (not N/A) with no fact in it: no number and no bold object
      4. a Fail whose "If we do not fix it" has no number
      5. the same Finding, Why or "If we do not fix it" text on two rows (N/A rows exempt)
    There is deliberately no minimum length.

Setup
    Standard library only.

Usage
    python3 scripts/audit_rows_check.py <spec.json>     exit 1 when problems are found
    scripts/audit_report_pdf.py runs the same check before building.

Changelog
    2026-12-30  first version.
"""
import json, re, sys

FILLER = ("no risk", "brak ryzyka", "немає ризику", "без ризику",
          "checked for completeness", "перевірено для повноти", "sprawdzone dla kompletności",
          "nothing is lost today because nothing", "зараз нічого не втрачається, бо нічого")
NAMES = dict(item="Item", finding="Finding", why="Why fix it", ifnot="If we do not fix it", fix="How to fix it")


def plain(text):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>|\*\*", "", text or "")).strip()


def check(rows):
    problems, seen = [], {}
    for n, row in enumerate(rows, 1):
        status = row.get("status", "")
        where = f"row {n} [{status}] {plain(row.get('item')) or '(no item)'}"
        for key, label in NAMES.items():
            text = plain(row.get(key))
            if not text:
                problems.append(f"{where}: {label} is empty")
                continue
            for phrase in FILLER:
                if phrase in text.lower():
                    problems.append(f"{where}: {label} has filler text '{phrase}'")
            if status != "na" and key in ("finding", "why", "ifnot"):
                first = seen.setdefault((key, text.lower()), n)
                if first != n:
                    problems.append(f"{where}: {label} repeats row {first} word for word")
        finding = row.get("finding") or ""
        if status != "na" and plain(finding) and not (re.search(r"\d", plain(finding)) or "<b>" in finding or "**" in finding):
            problems.append(f"{where}: Finding has no number and no named object in bold")
        if status == "fail" and plain(row.get("ifnot")) and not re.search(r"\d", plain(row.get("ifnot"))):
            problems.append(f"{where}: Fail without a number in 'If we do not fix it'")
    return problems


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as fh:
        found = check(json.load(fh).get("rows", []))
    print("\n".join(found) if found else "rows OK")
    sys.exit(1 if found else 0)
