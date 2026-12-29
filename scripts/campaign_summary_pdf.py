#!/usr/bin/env python3
"""
campaign_summary_pdf.py - client PDF summary of ONE Google Ads campaign, in the client's brand.

Purpose
    Turns one JSON spec into a dark glass A4 report: cover with headline numbers, campaign setup,
    conversions by action, daily dynamics, creatives and ad texts, and what worked. Works for any
    campaign type (Search, Performance Max, Demand Gen, Display, Video). A section is skipped when
    its key is missing from the spec.

Setup
    .venv/bin/python with playwright + chromium. QA page renders need macOS swift/PDFKit.

Usage
    .venv/bin/python scripts/campaign_summary_pdf.py <spec.json> [--out <file.pdf>] [--no-qa]
    Example spec: scripts/assets/campaign_summary_spec.example.json
    Image paths in the spec resolve against the spec's folder.

    Spec keys (only client and kpis are required):
      client, title, lead, period, currency ("USD"), lang ("en")
      brand {primary, bg, bg2, font, logo}      take these from the client's own website
      kpis [{v, l}]                             cover numbers, preformatted strings
      setup [[label, value]]                    campaign settings
      actions [[name, conversions]]             conversions by conversion action
      daily [[label, conversions]]              one bar per day, keep it to about 31
      creatives [{img, caption}]                real images from the account
      texts {headers: [...], rows: [[...]]}     ad text performance table
      wins [[number, sentence]]                 what worked

Rules
    Every number comes from the Google Ads API (read-only GAQL), never typed from memory.
    Client branding only. The build stops on an em dash.
"""
import argparse
import html
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feed_report_pdf as base_pdf  # noqa: E402  CSS, SWIFT_QA, hex_rgb, apply_guidelines

EXTRA_CSS = """
.cards2{display:grid;grid-template-columns:1fr 1fr;gap:4mm}
.card{padding:5mm}.card span{display:block;font-size:8.5pt;color:var(--muted);margin-bottom:1.5mm}.card b{font-size:13pt}
.chart{display:flex;align-items:flex-end;gap:1.4mm;height:60mm}
.col{display:flex;flex-direction:column;align-items:center;justify-content:flex-end;flex:1;height:100%;gap:1mm;min-width:0}
.col em,.col s{font-style:normal;text-decoration:none;font-size:8.5pt;color:var(--muted)}
.col u{display:block;width:100%;border-radius:1mm 1mm 0 0;background:var(--p)}
.imgs{display:grid;grid-template-columns:repeat(3,1fr);gap:4mm}
.cr{padding:3mm}.cr img{width:100%;aspect-ratio:1/1;object-fit:cover;border-radius:3mm}.cr span{display:block;margin-top:2mm;font-size:8.5pt;line-height:1.45}
.win{padding:4mm 5mm;display:grid;grid-template-columns:34mm 1fr;gap:4mm;align-items:baseline}.win b{font-size:15pt;color:var(--p)}
"""


def build(spec, base):
    esc = lambda v: html.escape(str(v))
    brand = spec.get("brand", {})
    primary = brand.get("primary", "#3E5CE7")
    font = brand.get("font", "Inter Tight")
    path = lambda p: "file://" + os.path.abspath(os.path.join(base, p))
    logo = f'<img class="logo" src="{path(brand["logo"])}" alt="{esc(spec["client"])}">' if brand.get("logo") else f'<b>{esc(spec["client"])}</b>'
    foot = esc(spec.get("period", ""))
    title = esc(spec.get("title", "Campaign summary"))
    pages = []

    def page(body, cls=""):
        head = "" if cls else f'<div class="head">{logo}<span>{title}</span></div>'
        pages.append(f'<section class="page {cls}">{head}{body}<div class="foot"><span>{foot}</span><span>{len(pages) + 1}</span></div></section>')

    kpis = "".join(f'<div class="glass kpi"><b>{esc(k["v"])}</b><span>{esc(k["l"])}</span></div>' for k in spec["kpis"])
    page(f'<div class="cover-in">{logo}<h1>{esc(spec["client"])}:<br><span class="accent">{title}</span></h1>'
         f'<p class="lead">{esc(spec.get("lead", ""))}</p><div class="kpis">{kpis}</div></div>', "cover")

    first = ""  # setup + actions share a page
    if spec.get("setup"):
        cards = "".join(f'<div class="glass card"><span>{esc(a)}</span><b>{esc(v)}</b></div>' for a, v in spec["setup"])
        first += f'<h2>How the campaign was set up</h2><div class="cards2">{cards}</div>'

    if spec.get("actions"):
        total = sum(v for _, v in spec["actions"]) or 1
        top = max(v for _, v in spec["actions"]) or 1
        rows = "".join(f'<tr><td>{esc(n)}</td><td class="bar"><div style="width:{max(v / top * 100, 1.5):.1f}%"></div></td>'
                       f'<td class="n">{v:g} ({v / total * 100:.1f}%)</td></tr>' for n, v in spec["actions"])
        first += ('<h2>What people did</h2><p class="sub">Conversions by action over the whole period.</p>'
             f'<div class="glass tbl"><table><thead><tr><th>Action</th><th></th><th class="n">Conversions</th></tr></thead><tbody>{rows}</tbody></table></div>')
    if first:
        page(first)

    second_page = ""  # daily chart + texts + what worked share a page
    if spec.get("daily"):
        top = max(v for _, v in spec["daily"]) or 1
        cols = "".join(f'<div class="col"><em>{v:g}</em><u style="height:{max(v / top * 48, .4):.1f}mm"></u><s>{esc(d)}</s></div>' for d, v in spec["daily"])
        second_page += (f'<h2>Day by day</h2><p class="sub">Conversions per day.</p><div class="glass tbl"><div class="chart">{cols}</div></div>')

    if spec.get("creatives"):
        items = "".join(f'<div class="glass cr"><img src="{path(c["img"])}" alt="{esc(c.get("caption", "Ad creative"))}">'
                        f'<span>{esc(c.get("caption", ""))}</span></div>' for c in spec["creatives"])
        page(f'<h2>Creatives</h2><div class="imgs">{items}</div>')

    if spec.get("texts") or spec.get("wins"):
        if spec.get("texts"):
            t = spec["texts"]
            th = "".join("<th>" + esc(h) + "</th>" for h in t["headers"])
            trs = "".join("<tr>" + "".join("<td>" + esc(c) + "</td>" for c in r) + "</tr>" for r in t["rows"])
            second_page += f'<h2>Ad texts</h2><div class="glass tbl"><table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>'
        if spec.get("wins"):
            second_page += "<h2>What worked</h2>" + "".join(f'<div class="glass win"><b>{esc(a)}</b><span>{esc(b)}</span></div>' for a, b in spec["wins"])
    if second_page:
        page(second_page)

    second = brand.get("secondary", primary)
    css = base_pdf.CSS
    for key, value in {"__PRGB__": base_pdf.hex_rgb(primary), "__SRGB__": base_pdf.hex_rgb(second), "__P__": primary,
                       "__PL__": brand.get("primary_light", primary), "__S__": second, "__BG2__": brand.get("bg2", "#1b1d27"),
                       "__BG__": brand.get("bg", "#111218"), "__FONT__": font}.items():
        css = css.replace(key, value)
    css = base_pdf.apply_guidelines(css + EXTRA_CSS)
    doc = (f'<!doctype html><html lang="{esc(spec.get("lang", "en"))}"><head><meta charset="utf-8"><title>{esc(spec["client"])} - {title}</title>'
           f'<link href="https://fonts.googleapis.com/css2?family={font.replace(" ", "+")}:wght@400;500;600;700&display=swap" rel="stylesheet">'
           f'<style>{css}</style></head><body>{"".join(pages)}</body></html>')
    if "\u2014" in doc:
        sys.exit("ERROR: em dash in report text - use a hyphen")
    return doc


def main():
    ap = argparse.ArgumentParser(description="Client PDF summary of one Google Ads campaign")
    ap.add_argument("spec")
    ap.add_argument("--out")
    ap.add_argument("--no-qa", action="store_true", help="skip the macOS PNG renders of the finished PDF")
    args = ap.parse_args()
    base = os.path.dirname(os.path.abspath(args.spec))
    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    out = os.path.abspath(args.out or os.path.join(base, "campaign_summary.pdf"))
    html_path = os.path.splitext(out)[0] + ".html"
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(build(spec, base))

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        pg = browser.new_page(viewport={"width": 794, "height": 1123})
        pg.goto("file://" + html_path, wait_until="networkidle")
        pg.evaluate("document.fonts.ready")
        over = pg.evaluate("[...document.querySelectorAll('.page')].map((p,i)=>p.scrollHeight>p.clientHeight+1?i+1:0).filter(Boolean)")
        broken = pg.evaluate("[...document.images].filter(i=>!i.naturalWidth).length")
        pg.pdf(path=out, format="A4", print_background=True, prefer_css_page_size=True)
        browser.close()
    if broken:
        print("WARNING broken images:", broken)
    if over:
        print("WARNING content overflows page(s):", over)
    print("PDF:", out)
    if args.no_qa or sys.platform != "darwin":
        return
    qa = os.path.join(os.path.dirname(out), "qa")
    os.makedirs(qa, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".swift", delete=False) as f:
        f.write(base_pdf.SWIFT_QA)
    r = subprocess.run(["swift", f.name, out, qa], capture_output=True, text=True)
    print(f"QA: {r.stdout.strip()} pages rendered to {qa}" if r.returncode == 0 else "QA failed: " + r.stderr[-300:])


if __name__ == "__main__":
    main()
