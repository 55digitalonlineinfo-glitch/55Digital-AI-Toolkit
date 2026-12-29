#!/usr/bin/env python3
"""
keyword_clusters_pdf.py - client-facing PDF of the keywords set up in an account, grouped by cluster.

What it does
    Cover with KPIs, an overview table of all clusters (share of keywords with real demand), the
    top phrases by monthly searches, then one page per cluster with its ad groups and examples.
    All numbers and texts come from the spec: pull the account keywords, check volumes with
    scripts/keyword_research.py, then fill the spec.

Usage
    .venv/bin/python scripts/keyword_clusters_pdf.py scripts/assets/keyword_clusters_spec.example.json [--out file.pdf] [--no-qa]

Spec shape
    {client, lang, title, date_label, lead, scope, brand{primary, primary_light, bg, bg2, secondary, font, logo},
     kpis[[value, label]], notes[{title, text}],
     clusters[{name, desc, phrases, with_demand, volume,
               groups[{name, count, volume, examples[[phrase, searches]]}]}],
     top_phrases[[phrase, cluster, searches]]}
    Up to 6 ad groups per cluster fit one page. Volume 0 prints as "<10".
"""
import argparse, json, os

from pdf_render import document, esc, img, render

EXTRA_CSS = """
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:3.5mm}
.grp{padding:3.6mm 4.2mm;display:flex;flex-direction:column;gap:1.8mm}
.grp h4{font-size:9.6pt;line-height:1.25}.grp .gm{font-size:8.5pt;color:var(--muted)}
.grp ul{list-style:none;display:flex;flex-direction:column;gap:.9mm}
.grp li{display:flex;justify-content:space-between;gap:3mm;font-size:8.5pt;line-height:1.3}
.grp li b{white-space:nowrap;color:var(--pl);font-weight:600}
"""
num = lambda v: f"{v:,}" if v else "&lt;10"


def build(spec, base):
    brand = spec.get("brand", {})
    logo = img(base, brand["logo"], "logo", spec["client"]) if brand.get("logo") else f'<b>{esc(spec["client"])}</b>'
    title = spec.get("title", "Keyword clusters")
    foot = esc(spec.get("date_label", ""))
    pages = []

    def page(body, cls=""):
        head = "" if cls else f'<div class="head">{logo}<span>{esc(title)}</span></div>'
        pages.append(f'<section class="page {cls}">{head}{body}<div class="foot"><span>{foot}</span><span>{len(pages) + 1}</span></div></section>')

    kpis = "".join(f'<div class="glass kpi"><b>{esc(v)}</b><span>{esc(l)}</span></div>' for v, l in spec["kpis"])
    page(f'<div class="cover-in">{logo}<h1>{esc(title)}<br><span class="accent">{esc(spec["client"])}</span></h1>'
         f'<p class="lead">{esc(spec.get("lead", ""))}</p><div class="kpis">{kpis}</div>'
         f'<p class="period">{esc(spec.get("scope", ""))}</p></div>', "cover")

    clusters = spec["clusters"]
    rows = "".join(
        f'<tr><td><b>{esc(c["name"])}</b></td><td class="n">{c["phrases"]}</td><td class="n">{len(c["groups"])}</td>'
        f'<td class="n">{c["with_demand"]}</td><td class="vbar"><div style="width:{c["with_demand"] / max(c["phrases"], 1) * 70:.0f}%"></div>'
        f'<em>{c["with_demand"] / max(c["phrases"], 1) * 100:.0f}%</em></td><td class="n">{num(c["volume"])}</td></tr>' for c in clusters)
    notes = "".join(f'<div class="glass box"><div class="eyebrow">{esc(n["title"])}</div><p>{esc(n["text"])}</p></div>' for n in spec.get("notes", []))
    page('<h2>Clusters at a glance</h2><p class="sub">The share with demand shows how much of a cluster is confirmed by real searches.</p>'
         '<div class="glass tbl"><table><tr><th>Cluster</th><th class="n">Keywords</th><th class="n">Groups</th><th class="n">With demand</th>'
         f'<th>Share</th><th class="n">Searches / mo</th></tr>{rows}</table></div>{notes}')

    top = spec.get("top_phrases", [])[:14]
    if top:
        mx = max(v for _, _, v in top) ** 0.5 or 1
        trs = "".join(f'<tr><td><b>{esc(p)}</b></td><td class="small">{esc(c)}</td><td class="vbar">'
                      f'<div style="width:{max(3, (v ** 0.5) / mx * 70):.0f}%"></div><em>{num(v)}</em></td></tr>' for p, c, v in top)
        page('<h2>Keywords with the most demand</h2><p class="sub">Monthly searches. Bar length uses the square root so small keywords stay visible.</p>'
             f'<div class="glass tbl"><table><tr><th>Keyword</th><th>Cluster</th><th>Searches / mo</th></tr>{trs}</table></div>')

    for i, c in enumerate(clusters, 1):
        cards = ""
        for g in c["groups"]:
            items = "".join(f'<li><span>{esc(p)}</span><b>{num(v)}</b></li>' for p, v in g["examples"])
            cards += (f'<div class="glass grp"><h4>{esc(g["name"])}</h4><div class="gm">{g["count"]} keywords · {num(g["volume"])} searches / mo</div>'
                      f'<ul>{items}</ul></div>')
        page(f'<div class="eyebrow">Cluster {i} of {len(clusters)}</div><h2>{esc(c["name"])}</h2><p class="sub">{esc(c.get("desc", ""))}</p>'
             f'<div class="grid2">{cards}</div>')

    return document(pages, brand, f'{spec["client"]} - {title}', spec.get("lang", "en"), EXTRA_CSS)


def main():
    ap = argparse.ArgumentParser(description="Client PDF: account keywords grouped by cluster")
    ap.add_argument("spec")
    ap.add_argument("--out")
    ap.add_argument("--no-qa", action="store_true", help="skip the macOS PNG renders of the finished PDF")
    args = ap.parse_args()
    base = os.path.dirname(os.path.abspath(args.spec))
    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    render(build(spec, base), args.out or os.path.join(base, "keyword_clusters.pdf"), not args.no_qa)


if __name__ == "__main__":
    main()
