#!/usr/bin/env python3
"""
report_check.py - automated UI check of a monthly HTML report (Playwright, read-only).

Opens every section on a desktop and on a 375 px phone and fails on: script errors, a menu link that
does not open its section, horizontal scrolling, invisible content after the animation, broken images.

Usage    python3 scripts/report_check.py <report.html> [--shots folder]
Exit code 0 and "FAILS: 0" when everything works.
"""
import argparse
import os
import sys

from playwright.sync_api import sync_playwright


def main():
    ap = argparse.ArgumentParser(description="UI check of a monthly report")
    ap.add_argument("report")
    ap.add_argument("--shots", help="save a screenshot of every section here")
    a = ap.parse_args()
    fails = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for mode, size in (("desktop", (1280, 850)), ("phone", (375, 740))):
            ctx = browser.new_context(viewport={"width": size[0], "height": size[1]}, is_mobile=mode == "phone", has_touch=mode == "phone")
            pg = ctx.new_page()
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto("file://" + os.path.abspath(a.report))
            pg.wait_for_timeout(1500)
            views = pg.evaluate("[...document.querySelectorAll('.view')].map(v=>v.id)")
            for v in views:
                link = pg.locator(f".rl a[data-view={v}]")
                link.tap() if mode == "phone" else link.click()
                pg.wait_for_timeout(1800)
                shown = pg.evaluate("document.querySelector('.view:not([hidden])').id")
                if shown != v:
                    fails.append(f"{mode}: link {v} opens {shown}")
                over = pg.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                if over > 1:
                    fails.append(f"{mode}: {v} scrolls sideways by {over}px")
                hidden = pg.evaluate(f"[...document.querySelectorAll('#{v} .r')].filter(e=>getComputedStyle(e).opacity!=='1').length")
                if hidden:
                    fails.append(f"{mode}: {v} has {hidden} invisible block(s)")
                if a.shots:
                    os.makedirs(a.shots, exist_ok=True)
                    pg.screenshot(path=os.path.join(a.shots, f"{mode}_{v}.png"), full_page=True)
            broken = pg.evaluate("[...document.images].filter(i=>!i.naturalWidth).length")
            if broken:
                fails.append(f"{mode}: {broken} broken image(s)")
            fails += [f"{mode}: script error: {e}" for e in errors]
            ctx.close()
        browser.close()
    for f in fails:
        print("-", f)
    print("FAILS:", len(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
