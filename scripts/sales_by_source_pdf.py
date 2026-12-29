#!/usr/bin/env python3
"""
sales_by_source_pdf.py - client-facing PDF: store orders split by traffic source, with ad spend and ROAS.

What it does
    Reads one raw JSON (orders, order lines, ad spend) and computes every aggregate itself:
    orders and revenue per source, spend and ROAS for the paid sources, top 5 products per source.
    Numbers come from the store's order export (UTM source/medium), not from the ad platforms, so
    they can differ from what Google Ads or Meta report.

Usage
    .venv/bin/python scripts/sales_by_source_pdf.py scripts/assets/sales_by_source.example.json [--out file.pdf] [--no-qa]

Spec shape
    {client, lang, period_label, currency, brand{primary, primary_light, bg, bg2, secondary, font, logo},
     sources{key: label}, paid{key: spend in the same currency as the orders}, notes[text],
     orders[{source, total}], lines[{source, product, qty, total}], exclude_products[], images{product: file}}
    "source" is any key of "sources". Keys listed in "paid" get a ROAS row. Convert foreign-currency
    spend before putting it in the spec and say which rate you used in "notes".
"""
import argparse, json, os
from collections import defaultdict

from pdf_render import document, esc, img, render

EXTRA_CSS = """
.src{display:flex;flex-direction:column;gap:3mm}.src .tbl{padding:2mm 5mm}.src td{padding:.9mm 1.5mm}
.src h3{margin:1mm 0}
td.pn{display:flex;align-items:center;gap:3mm}.pi{width:8mm;height:8mm;object-fit:contain;border-radius:2mm;background:#fff}
tr.tot td{font-weight:700;border-top:1px solid rgba(255,255,255,.3)}
"""


def build(spec, base):
    brand = spec.get("brand", {})
    cur = spec.get("currency", "")
    names, paid = spec["sources"], spec.get("paid", {})
    orders = spec["orders"]
    count, revenue = defaultdict(int), defaultdict(float)
    for o in orders:
        count[o["source"]] += 1
        revenue[o["source"]] += o["total"]
    total_n = len(orders) or 1
    total_r = sum(revenue.values()) or 1
    paid_spend = sum(paid.values())
    paid_revenue = sum(revenue[k] for k in paid)
    money = lambda v: f"{v:,.0f} {cur}".strip()

    logo = img(base, brand["logo"], "logo", spec["client"]) if brand.get("logo") else f'<b>{esc(spec["client"])}</b>'
    foot = f'{esc(spec["client"])} · store orders, {esc(spec["period_label"])}'
    pages = []

    def page(body, cls=""):
        head = "" if cls else f'<div class="head">{logo}<span>Sales by source</span></div>'
        pages.append(f'<section class="page {cls}">{head}{body}<div class="foot"><span>{foot}</span><span>{len(pages) + 1}</span></div></section>')

    kpis = [(f"{len(orders):,}", "orders"), (money(total_r if orders else 0), "revenue")]
    if paid_spend:
        kpis += [(money(paid_spend), "paid ad spend"), (f"{paid_revenue / paid_spend:.2f}", "ROAS of paid sources")]
    cards = "".join(f'<div class="glass kpi"><b>{esc(v)}</b><span>{esc(l)}</span></div>' for v, l in kpis)
    page(f'<div class="cover-in">{logo}<h1>{esc(spec["client"])}:<br><span class="accent">sales by source</span></h1>'
         f'<p class="lead">Where orders came from, what was bought from each source and how the ads paid back. Period: {esc(spec["period_label"])}.</p>'
         f'<div class="kpis">{cards}</div></div>', "cover")

    top_rev = max([revenue[k] for k in names] + [1])
    rows = "".join(
        f'<tr><td>{esc(label)}</td><td class="n">{count[k]}</td><td class="n">{revenue[k]:,.0f}</td>'
        f'<td class="n">{revenue[k] / count[k] if count[k] else 0:,.0f}</td><td class="n">{revenue[k] / total_r * 100:.0f}%</td>'
        f'<td class="vbar"><div style="width:{revenue[k] / top_rev * 100:.0f}%"></div></td></tr>' for k, label in names.items())
    rows += (f'<tr class="tot"><td>Total</td><td class="n">{len(orders)}</td><td class="n">{sum(revenue.values()):,.0f}</td>'
             f'<td class="n">{sum(revenue.values()) / total_n:,.0f}</td><td class="n">100%</td><td></td></tr>')
    body = (f'<h2>Orders by source</h2><p class="sub">Source taken from the order\'s UTM tags.</p>'
            f'<div class="glass tbl"><table><tr><th>Source</th><th class="n">Orders</th><th class="n">Revenue, {esc(cur)}</th>'
            f'<th class="n">Average order</th><th class="n">Share</th><th></th></tr>{rows}</table></div>')
    if paid_spend:
        spend_rows = "".join(
            f'<tr><td>{esc(names.get(k, k))}</td><td class="n">{v:,.0f}</td><td class="n">{revenue[k]:,.0f}</td>'
            f'<td class="n">{count[k]}</td><td class="n">{revenue[k] / v if v else 0:.2f}</td></tr>' for k, v in paid.items())
        body += (f'<h2>Spend and return</h2><p class="sub">ROAS is revenue divided by ad spend. Product cost is not included.</p>'
                 f'<div class="glass tbl"><table><tr><th>Source</th><th class="n">Spend, {esc(cur)}</th><th class="n">Revenue, {esc(cur)}</th>'
                 f'<th class="n">Orders</th><th class="n">ROAS</th></tr>{spend_rows}</table></div>')
    body += "".join(f'<p class="note">{esc(n)}</p>' for n in spec.get("notes", []))
    page(body)

    skip = set(spec.get("exclude_products", []))
    images = spec.get("images", {})
    blocks = []
    for key, label in names.items():
        products = defaultdict(lambda: [0, 0.0])
        for line in spec["lines"]:
            if line["source"] == key and line["product"] not in skip:
                products[line["product"]][0] += line["qty"]
                products[line["product"]][1] += line["total"]
        best = sorted(products.items(), key=lambda x: -x[1][1])[:5]
        if not best:
            continue
        top = best[0][1][1] or 1
        trs = ""
        for i, (name, (qty, value)) in enumerate(best, 1):
            thumb = img(base, images[name], "pi", name) if name in images else ""
            trs += (f'<tr><td class="pn">{thumb}<span>{i}. {esc(name)}</span></td><td class="n">{qty}</td><td class="n">{value:,.0f}</td>'
                    f'<td class="vbar"><div style="width:{value / top * 100:.0f}%"></div></td></tr>')
        blocks.append(f'<div class="glass tbl"><h3>{esc(label)}: {count[key]} orders, {money(revenue[key])}</h3>'
                      f'<table><tr><th>Product</th><th class="n">Qty</th><th class="n">Revenue</th><th></th></tr>{trs}</table></div>')
    # three source blocks fit one page
    for i in range(0, len(blocks), 3):
        page(f'<h2>What each source buys</h2><p class="sub">Top 5 products by revenue.</p><div class="src">{"".join(blocks[i:i + 3])}</div>')

    return document(pages, brand, f'{spec["client"]} - sales by source', spec.get("lang", "en"), EXTRA_CSS)


def main():
    ap = argparse.ArgumentParser(description="Client PDF: orders and ROAS by traffic source")
    ap.add_argument("spec")
    ap.add_argument("--out")
    ap.add_argument("--no-qa", action="store_true", help="skip the macOS PNG renders of the finished PDF")
    args = ap.parse_args()
    base = os.path.dirname(os.path.abspath(args.spec))
    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    render(build(spec, base), args.out or os.path.join(base, "sales_by_source.pdf"), not args.no_qa)


if __name__ == "__main__":
    main()
