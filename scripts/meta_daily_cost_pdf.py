#!/usr/bin/env python3
"""
meta_daily_cost_pdf.py - client-facing PDF of Meta Ads daily spend for one month (or any date range).

What it does
    Cover with the period total and KPIs, a daily spend chart, then a day-by-day table.
    All totals are computed here from the raw rows.

Getting the data
    Meta Ads connector, ads_get_ad_entities, level ad_account, time_increment "1". Save one row per day.

Usage
    .venv/bin/python scripts/meta_daily_cost_pdf.py scripts/assets/meta_daily.example.json [--out file.pdf] [--no-qa]

Spec shape
    {client, lang, period_label, currency, brand{primary, primary_light, bg, bg2, font, logo}, note,
     rows[{date: "YYYY-MM-DD", spend, impr, clicks, link_clicks, purchases}]}
    A table page holds 31 rows; longer ranges continue on the next page.
"""
import argparse, json, os

from pdf_render import document, esc, img, render

EXTRA_CSS = """
.chart{display:flex;align-items:flex-end;gap:1mm;height:80mm;border-bottom:1px solid var(--line)}
.col{display:flex;flex-direction:column;align-items:center;justify-content:flex-end;flex:1;height:100%;gap:.8mm}
.col u{display:block;width:100%;border-radius:1mm 1mm 0 0;text-decoration:none;background:var(--p)}
.col s{font-size:8.5pt;color:var(--muted);text-decoration:none}
tr.tot td{font-weight:700;color:var(--pl);border-top:1px solid var(--p)}
table.d td,table.d th{padding:1.1mm 1.5mm}
"""
COLUMNS = [("spend", "Spend"), ("impr", "Impressions"), ("clicks", "Clicks"), ("link_clicks", "Link clicks"), ("purchases", "Purchases")]


def build(spec, base):
    brand = spec.get("brand", {})
    cur = spec.get("currency", "")
    rows = spec["rows"]
    active = [r for r in rows if r.get("spend", 0) > 0]
    total = {k: sum(r.get(k, 0) for r in rows) for k, _ in COLUMNS}
    money = lambda v: f"{v:,.2f} {cur}".strip()
    cell = lambda k, v: f"{v:,.2f}" if k == "spend" else f"{v:,.0f}"

    logo = img(base, brand["logo"], "logo", spec["client"]) if brand.get("logo") else f'<b>{esc(spec["client"])}</b>'
    period = esc(spec["period_label"])
    pages = []

    def page(body, cls=""):
        head = "" if cls else f'<div class="head">{logo}<span>Meta Ads, {period}</span></div>'
        pages.append(f'<section class="page {cls}">{head}{body}<div class="foot"><span>Meta Ads data: {period}</span><span>{len(pages) + 1}</span></div></section>')

    kpis = [(money(total["spend"]), "total spend"), (money(total["spend"] / len(active) if active else 0), f"average per day, {len(active)} days with delivery"),
            (f'{total["impr"]:,}', "impressions"), (f'{total["clicks"]:,}', "clicks")]
    cards = "".join(f'<div class="glass kpi"><b>{esc(v)}</b><span>{esc(l)}</span></div>' for v, l in kpis)
    page(f'<div class="cover-in">{logo}<h1>{esc(spec["client"])}:<br><span class="accent">ad spend day by day</span></h1>'
         f'<p class="lead">What Facebook and Instagram ads cost each day of the period, with impressions, clicks and purchases.</p>'
         f'<div class="kpis">{cards}</div></div>', "cover")

    top = max((r.get("spend", 0) for r in rows), default=0) or 1
    bars = "".join(f'<div class="col"><u style="height:{max(r.get("spend", 0) / top * 70, .4):.1f}mm"></u><s>{int(r["date"][-2:])}</s></div>' for r in rows)
    note = f'<p class="note">{esc(spec["note"])}</p>' if spec.get("note") else ""
    page(f'<h2>Spend by day</h2><p class="sub">Daily Meta Ads spend. The number under a bar is the day of the month.</p>'
         f'<div class="glass tbl"><div class="chart">{bars}</div></div>{note}')

    head = "".join(f'<th class="n">{label}</th>' for _, label in COLUMNS)
    for start in range(0, len(rows), 31):
        chunk = rows[start:start + 31]
        body = "".join(f'<tr><td>{esc(r["date"])}</td>' + "".join(f'<td class="n">{cell(k, r.get(k, 0))}</td>' for k, _ in COLUMNS) + "</tr>" for r in chunk)
        if start + 31 >= len(rows):
            body += '<tr class="tot"><td>Total</td>' + "".join(f'<td class="n">{cell(k, total[k])}</td>' for k, _ in COLUMNS) + "</tr>"
        page(f'<h2>Daily table</h2><div class="glass tbl"><table class="d"><thead><tr><th>Date</th>{head}</tr></thead><tbody>{body}</tbody></table></div>')

    return document(pages, brand, f'{spec["client"]} - Meta Ads {spec["period_label"]}', spec.get("lang", "en"), EXTRA_CSS)


def main():
    ap = argparse.ArgumentParser(description="Client PDF: Meta Ads spend day by day")
    ap.add_argument("spec")
    ap.add_argument("--out")
    ap.add_argument("--no-qa", action="store_true", help="skip the macOS PNG renders of the finished PDF")
    args = ap.parse_args()
    base = os.path.dirname(os.path.abspath(args.spec))
    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    render(build(spec, base), args.out or os.path.join(base, "meta_daily_cost.pdf"), not args.no_qa)


if __name__ == "__main__":
    main()
