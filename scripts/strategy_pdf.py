#!/usr/bin/env python3
"""
strategy_pdf.py - client-facing A4 PDF for a Google Ads strategy, performance review or budget plan.

What it does
    Renders a multi-page PDF from one JSON spec: a cover with KPIs, then pages built from generic
    blocks (text, bullets, table, bars, cards, steps, note, pair). Use it whenever a report does not
    fit one of the fixed-layout generators.

Usage
    .venv/bin/python scripts/strategy_pdf.py scripts/assets/strategy_spec.example.json [--out file.pdf] [--no-qa]

Spec shape
    {client, lang, date_label, head, brand{primary, primary_light, secondary, bg, bg2, font, logo},
     cover{eyebrow, title, accent, lead, kpis[[value, label]], note},
     pages[{title, sub, blocks[...]}]}
    Blocks: text{eyebrow,text} | bullets{eyebrow,items} | table{title,head,rows,foot,align,hl,dense} |
            bars{title,items[{label,value,text,cls}],height} | cards{cols,items[{h,big,text}]} |
            steps{items[{n,h,text}]} | note{text} | pair{blocks[...]} (two side by side)
    Every block is {"t": "<type>", ...}. Paths are relative to the spec's folder. Text is HTML-escaped;
    use **x** for bold. The script refuses to build if the text contains a long (em) dash.

Needs playwright + chromium. The page-by-page PNG check uses macOS swift (skipped elsewhere).
"""
import argparse, html, json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import feed_report_pdf as base_pdf  # CSS, SWIFT_QA, hex_rgb, apply_guidelines

EXTRA_CSS = '''
body{font-variant-numeric:tabular-nums;line-height:1.4}
h1,h2{text-wrap:balance}p,td,li,span{text-wrap:pretty}
.logo.tile{background:#fff;padding:1.6mm 3mm;border-radius:2.5mm;box-sizing:content-box}
.logo.big.tile{height:14mm;padding:2.5mm 4mm;border-radius:3.5mm}
.cover-in{margin-top:24mm}
.kpis4{display:grid;grid-template-columns:1fr 1fr;gap:4mm;margin-top:4mm}
.pb{display:flex;flex-direction:column;gap:4mm}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:4mm;align-items:start}
.glass.box p{line-height:1.5}.glass.box b{color:#fff}
.sub{max-width:150mm}
td.l,th.l{text-align:left}
tr.hl td{background:rgba(__PRGB__,.22);font-weight:700;color:#fff}
tfoot td,tr.ft td{font-weight:700;color:#fff;border-top:1px solid var(--line)}
.ttl{font-size:9pt;font-weight:600;color:#fff;margin:1mm 0 1.5mm}
.chart{display:flex;align-items:flex-end;gap:1.6mm;padding:0 1mm}
.col{display:flex;flex-direction:column;align-items:center;justify-content:flex-end;flex:1;height:100%;gap:.8mm}
.col em{font-style:normal;font-size:8.5pt;color:#d6d8df}.col u{display:block;width:100%;border-radius:1mm 1mm 0 0;text-decoration:none;background:var(--pl)}
.col.m u{background:#6b748b}.col.g u{background:#4ade80}.col s{font-size:8.5pt;color:var(--muted);text-decoration:none}
.cards2{display:grid;grid-template-columns:1fr 1fr;gap:4mm}.cards3{display:grid;grid-template-columns:repeat(3,1fr);gap:4mm}
.cardx{padding:5mm}.cardx h3{margin-bottom:1mm}.cardx b.big{display:block;font-size:20pt;font-weight:700;margin:1mm 0}.cardx p{font-size:9pt;line-height:1.5;color:#d0d3db}
.cardx.acc b.big{color:var(--pl)}
.stepl{display:flex;flex-direction:column;gap:2.5mm}
.stp{display:flex;gap:4mm;padding:3mm 5mm;align-items:flex-start}
.stp i{flex:none;display:inline-flex;width:8mm;height:8mm;border-radius:50%;background:var(--p);color:#fff;font-style:normal;font-weight:700;align-items:center;justify-content:center;font-size:10pt}
.stp b{display:block;font-size:10.5pt;margin-bottom:.8mm}.stp span{font-size:9pt;line-height:1.5;color:#d0d3db}
.pair>div{min-width:0}.pair .tbl{padding:3mm 3mm}.pair td,.pair th{padding-left:1mm;padding-right:1mm;letter-spacing:0}
.tbl.dense td{padding:1.3mm 1.5mm;font-size:8.5pt}.tbl.dense th{padding:1.5mm}
'''


def md(s):
    """Escape text, then turn **bold** into <b>."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(str(s)))


def block(b):
    t = b["t"]
    if t == "text":
        ey = f'<div class="eyebrow">{md(b["eyebrow"])}</div>' if b.get("eyebrow") else ""
        return f'<div class="glass box">{ey}<p>{md(b["text"])}</p></div>'
    if t == "bullets":
        ey = f'<div class="eyebrow">{md(b["eyebrow"])}</div>' if b.get("eyebrow") else ""
        li = "".join(f'<li class="p">{md(x)}</li>' for x in b["items"])
        return f'<div class="glass box">{ey}<ul class="pm">{li}</ul></div>'
    if t == "note":
        return f'<p class="note">{md(b["text"])}</p>'
    if t == "table":
        al = b.get("align") or ["l"] + ["n"] * (len(b["head"]) - 1)
        cls = lambda i: "n" if al[i] == "n" else "l"
        head = "".join(f'<th class="{cls(i)}">{md(h)}</th>' for i, h in enumerate(b["head"]))
        hl = set(b.get("hl", []))
        rows = "".join(f'<tr class="{"hl" if ri in hl else ""}">' + "".join(f'<td class="{cls(i)}">{md(c)}</td>' for i, c in enumerate(r)) + "</tr>"
                       for ri, r in enumerate(b["rows"]))
        foot = "".join('<tr class="ft">' + "".join(f'<td class="{cls(i)}">{md(c)}</td>' for i, c in enumerate(r)) + "</tr>" for r in b.get("foot", []))
        ttl = f'<div class="ttl">{md(b["title"])}</div>' if b.get("title") else ""
        return f'{ttl}<div class="glass tbl {"dense" if b.get("dense") else ""}"><table><thead><tr>{head}</tr></thead><tbody>{rows}{foot}</tbody></table></div>'
    if t == "bars":
        mx = max(i["value"] for i in b["items"]); h = b.get("height", 44)
        cols = "".join(f'<div class="col {i.get("cls","")}"><em>{md(i.get("text", i["value"]))}</em><u style="height:{i["value"]/mx*(h-12):.1f}mm"></u><s>{md(i["label"])}</s></div>' for i in b["items"])
        ttl = f'<div class="eyebrow">{md(b["title"])}</div>' if b.get("title") else ""
        return f'<div class="glass box">{ttl}<div class="chart" style="height:{h}mm">{cols}</div></div>'
    if t == "cards":
        cs = "".join(f'<div class="glass cardx {c.get("cls","")}"><h3>{md(c["h"])}</h3>' + (f'<b class="big">{md(c["big"])}</b>' if c.get("big") else "") + f'<p>{md(c["text"])}</p></div>' for c in b["items"])
        return f'<div class="cards{b.get("cols",2)}">{cs}</div>'
    if t == "steps":
        return '<div class="stepl">' + "".join(f'<div class="glass stp"><i>{md(s["n"])}</i><div><b>{md(s["h"])}</b><span>{md(s["text"])}</span></div></div>' for s in b["items"]) + "</div>"
    if t == "pair":
        return '<div class="pair">' + "".join(f"<div>{block(x)}</div>" for x in b["blocks"]) + "</div>"
    raise SystemExit(f"unknown block type {t}")


def build(spec, base):
    b = spec["brand"]; esc = html.escape
    path = lambda p: "file://" + os.path.abspath(os.path.join(base, p))
    logo = f'<img class="logo tile" src="{path(b["logo"])}" alt="{esc(spec["client"])}">'
    foot = esc(spec.get("date_label", ""))
    head_txt = esc(spec.get("head", ""))
    pages = []
    c = spec["cover"]
    kp = "".join(f'<div class="glass kpi"><b>{md(v)}</b><span>{md(l)}</span></div>' for v, l in c["kpis"])
    pages.append(f'''<section class="page cover"><div class="cover-in">{logo.replace('class="logo tile"', 'class="logo big tile"')}
<div class="eyebrow">{md(c["eyebrow"])}</div>
<h1>{md(c["title"])}<br><span class="accent">{md(c["accent"])}</span></h1>
<p class="lead">{md(c["lead"])}</p><div class="kpis4">{kp}</div>
<p class="period">{md(c.get("note",""))}</p></div>
<div class="foot"><span>{foot}</span><span>1</span></div></section>''')
    for pg in spec["pages"]:
        sub = f'<p class="sub">{md(pg["sub"])}</p>' if pg.get("sub") else ""
        pages.append(f'<section class="page"><div class="head">{logo}<span>{head_txt}</span></div><h2>{md(pg["title"])}</h2>{sub}'
                     f'{"".join(block(x) for x in pg["blocks"])}<div class="foot"><span>{foot}</span><span>{len(pages)+1}</span></div></section>')
    css = base_pdf.CSS.replace("__P__", b["primary"]).replace("__PL__", b.get("primary_light", b["primary"])) \
        .replace("__BG__", b.get("bg", "#0d1226")).replace("__BG2__", b.get("bg2", "#1a2858")) \
        .replace("__S__", b.get("secondary", "#223a79")).replace("__PRGB__", base_pdf.hex_rgb(b["primary"])) \
        .replace("__SRGB__", base_pdf.hex_rgb(b.get("secondary", "#223a79"))).replace("__FONT__", b.get("font", "Inter Tight")) \
        + EXTRA_CSS.replace("__PRGB__", base_pdf.hex_rgb(b["primary"]))
    css = base_pdf.apply_guidelines(css)
    font_q = b.get("font", "Inter Tight").replace(" ", "+")
    doc = (f'<!doctype html><html lang="{spec.get("lang", "en")}"><head><meta charset="utf-8"><title>{esc(spec["client"])} - Google Ads strategy</title>'
           f'<link href="https://fonts.googleapis.com/css2?family={font_q}:wght@400;500;600;700&display=swap" rel="stylesheet">'
           f'<style>{css}</style></head><body>{"".join(pages)}</body></html>')
    if "\u2014" in doc:
        sys.exit("ERROR: em dash in report text - use a hyphen")
    return doc


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec"); ap.add_argument("--out"); ap.add_argument("--no-qa", action="store_true")
    a = ap.parse_args()
    base = os.path.dirname(os.path.abspath(a.spec))
    spec = json.load(open(a.spec, encoding="utf-8"))
    out = a.out or os.path.join(base, f'{spec["client"]} - Google Ads strategy.pdf')
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    html_path = os.path.splitext(out)[0] + ".html"
    open(html_path, "w", encoding="utf-8").write(build(spec, base))
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch(); pg = br.new_page()
        pg.goto("file://" + os.path.abspath(html_path), wait_until="networkidle")
        pg.evaluate("document.fonts.ready")
        over = pg.evaluate("""[...document.querySelectorAll('.page')].map((p,i)=>{const r=p.getBoundingClientRect();
          const m=Math.max(...[...p.children].filter(c=>!c.classList.contains('foot')).map(c=>c.getBoundingClientRect().bottom));
          return [i+1, Math.round(r.bottom-m)]}).filter(x=>x[1]<30)""")
        spill = pg.evaluate("""[...document.querySelectorAll('.page')].flatMap((p,i)=>{const r=p.getBoundingClientRect();
          return [...p.querySelectorAll('table,.glass,.chart,.col,th,td')].filter(e=>{const b=e.getBoundingClientRect();return b.right>r.right-20||b.left<r.left+20}).map(e=>[i+1,e.tagName,Math.round(e.getBoundingClientRect().right-r.right)])}).slice(0,10)""")
        broken = pg.evaluate("[...document.images].filter(i=>!i.naturalWidth).map(i=>i.src)")
        pg.pdf(path=out, format="A4", print_background=True, prefer_css_page_size=True)
        br.close()
    if spill: print("WARNING elements outside the page margins (page, tag, px past the edge):", spill)
    if broken: print("WARNING broken images:", broken)
    if over: print("WARNING pages with content touching/over the footer (page, px left):", over)
    print("PDF:", out, f"({os.path.getsize(out)/1e6:.1f} MB)")
    if not a.no_qa and sys.platform == "darwin":
        qa = os.path.join(os.path.dirname(out), "qa"); os.makedirs(qa, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", suffix=".swift", delete=False) as f: f.write(base_pdf.SWIFT_QA)
        r = subprocess.run(["swift", f.name, out, qa], capture_output=True, text=True)
        print(f"QA: {r.stdout.strip()} pages rendered to {qa}/pageN.png" if r.returncode == 0 else "QA failed: " + r.stderr[-300:])


if __name__ == "__main__":
    main()
