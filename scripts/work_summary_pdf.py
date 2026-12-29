#!/usr/bin/env python3
"""
work_summary_pdf.py - "what we did" client PDF (site, landing pages, SEO, ads, tracking changes).

Purpose
    Turns one JSON spec into dark glass A4 pages built from reusable blocks, with before/after
    screenshots in phone and desktop frames, icons, logos and charts, in the client's own brand.
    Block types: cards, compare, shots, brands, hub, checks, bars, metrics, photo, table, logos,
    path, vs (see the block() function below for each block's keys).

Setup
    .venv/bin/python with playwright, chromium, Pillow and numpy.
    QA page renders need macOS swift/PDFKit.

Usage
    .venv/bin/python scripts/work_summary_pdf.py <spec.json>
    Images and the logo are paths relative to the spec's folder. Take real screenshots; never
    mock them up. "autofit": 1.3 in the spec enlarges sparse pages.
"""
import re
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import feed_report_pdf as base_pdf                       # noqa: E402
from pdf_visuals import VISUAL_CSS, BRAND, icon, tile, logos, data_uri   # noqa: E402
from tracking_summary_pdf import EXTRA_CSS               # noqa: E402

WORK_CSS = """
.cvph{display:flex;align-items:center;justify-content:space-between;height:112mm;padding:14mm 16mm 0;box-sizing:border-box}.cvph .logo{height:34mm;width:auto}.cvph img.ph{height:98mm;width:auto;border-radius:5mm;border:1px solid rgba(255,255,255,.16);display:block}
/* before / after panels: small dot label + restrained coloured border */
.tag{align-self:flex-start;display:inline-flex;align-items:center;gap:2mm;padding:0;border:0;background:none;font:600 10pt/1.2 "Inter",sans-serif;letter-spacing:0;text-transform:none;width:fit-content}
.tag::before{content:"";width:2.4mm;height:2.4mm;border-radius:50%;background:currentColor;flex:none}
.tag.old{color:#ff9a9a}
.tag.new{color:#7ee2a0}
.glass:has(>.tag.old){border-color:rgba(255,130,130,.34)}
.glass:has(>.tag.new){border-color:rgba(126,226,160,.34)}

.tbl th.n,.tbl td.n{text-align:right;white-space:nowrap;width:1%;padding-left:4mm;font-variant-numeric:tabular-nums}
.tbl th small{display:block;margin-top:.6mm;font-size:8pt;font-weight:500;letter-spacing:0;text-transform:none;color:var(--muted)}
.tbl th{vertical-align:bottom}
.tbl th.hl,.tbl td.hl{background:rgba(255,211,0,.13);color:#fff;font-weight:700;white-space:nowrap;box-shadow:inset 1px 0 0 rgba(255,211,0,.55),inset -1px 0 0 rgba(255,211,0,.55)}
.tbl th.hl{color:__P__}

.phone{border-radius:6mm;border:1.6px solid rgba(255,255,255,.35);background:#000;overflow:hidden;position:relative;height:100mm}
.phone img{width:100%;display:block;object-fit:cover;object-position:top}
.phone.tall{height:112mm}
.desk{border-radius:3mm;border:1px solid var(--line);background:#0b0b0d;overflow:hidden}
.desk .bar{display:flex;align-items:center;gap:1.4mm;padding:1.8mm 3mm;background:rgba(255,255,255,.08);font-size:8.5pt;color:var(--muted)}
.desk .bar i{width:2mm;height:2mm;border-radius:50%;background:rgba(255,255,255,.28)}
.desk .bar span{margin-left:2mm}
.desk img{width:100%;display:block}
.fig{display:flex;flex-direction:column;gap:2mm;align-items:center;min-width:0}
.fig figcaption{font-size:8.8pt;line-height:1.35;color:var(--muted);text-align:center;padding:0 4mm;text-wrap:balance;overflow-wrap:normal;word-break:normal;hyphens:none}
.lab{display:inline-flex;align-items:center;gap:1.8mm;font:600 10pt "Inter",sans-serif;color:#e9ecf2}
.lab::before{content:"";width:2.2mm;height:2.2mm;border-radius:50%;flex:none}
.lab.old::before{background:#ff9a9a}.lab.new::before{background:#7ee2a0}
.cmp{display:grid;grid-template-columns:1fr 12mm 1fr;align-items:center;gap:2mm}
.cmp .mid{display:flex;justify-content:center;color:var(--p)}.cmp .mid .ic{width:9mm;height:9mm}
.shots{display:grid;gap:4mm;align-items:start}.shots .fig{margin:0 auto}
.facts{display:flex;flex-direction:column;gap:2.4mm;padding:4mm 5mm}
.fact{display:flex;gap:3mm;align-items:center;font-size:9.5pt;line-height:1.4}.fact .ic{color:var(--p);width:5.2mm;height:5.2mm}
.btile{display:flex;gap:3.5mm;align-items:center;padding:3.4mm 4mm}
.btile .tile{width:13mm;height:13mm;border-radius:3.5mm}.btile .tile .ic{width:8mm;height:8mm}
.btile h3{font-size:11pt}.btile p{font-size:9pt;line-height:1.4;color:#c9ccd5}
.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:3mm}
.metric{padding:4mm;text-align:center}.metric b{display:block;font:600 19pt "Oswald",sans-serif;font-variant-numeric:tabular-nums;color:var(--p)}
.metric span{font-size:8.8pt;line-height:1.35;color:#d6d8df}
.brow .tx{font-size:8.8pt;color:var(--muted)}
.brow b.v{width:auto;min-width:22mm;white-space:nowrap}
.serp{padding:3.6mm 5mm;display:flex;flex-direction:column;gap:1mm}
.su{display:flex;align-items:center;gap:2mm;font-size:8.8pt;color:#bdc1c6}
.sfav{width:5mm;height:5mm;border-radius:50%;background:#fff;color:#202124;display:inline-flex;align-items:center;justify-content:center}.sfav .ic{width:3.2mm;height:3.2mm}
.stag{font:600 8.5pt "Oswald",sans-serif;letter-spacing:.08em;text-transform:uppercase;color:var(--p);margin-top:1.2mm}
.st{font-size:12.5pt;color:#8ab4f8;line-height:1.3;font-weight:500}
.sd{font-size:9.2pt;color:#bdc1c6;line-height:1.45}
.sh{font:600 13pt "Oswald",sans-serif;line-height:1.25;color:#fff}
.codeb{padding:4mm 5mm;display:flex;flex-direction:column;gap:.6mm;background:rgba(0,0,0,.45)}
.cl{font:500 8.6pt/1.5 ui-monospace,Menlo,monospace;color:#cfe0ff;white-space:pre}
.path{padding:4.5mm 5mm;display:flex;flex-direction:column;gap:3mm}
.pchain{display:flex;align-items:stretch;gap:.8mm}
.pstep{flex:1;min-width:0;display:flex;flex-direction:column;align-items:center;gap:1.6mm;text-align:center;padding:3.2mm 2.6mm;border-radius:3mm;overflow-wrap:break-word;hyphens:none;border:1px solid var(--line);background:rgba(255,255,255,.05)}
.pstep h4{font-size:8.5pt;line-height:1.25;margin:0}.pstep p{font-size:8.5pt;line-height:1.35;color:#c9ccd5;margin:0}
.pstep .badge{width:9mm;height:9mm}.pstep .badge .ic{width:5mm;height:5mm}
.pstep.lost{border-color:rgba(255,130,130,.38)}.pstep.lost .badge{background:rgba(255,90,90,.18);border-color:rgba(255,120,120,.7);color:#ff9a9a}
.pstep.new{border-color:rgba(126,226,160,.38)}.pstep.new .badge{background:rgba(126,226,160,.16);border-color:rgba(126,226,160,.7);color:#7ee2a0}
.parr{flex:none;display:flex;align-items:center;color:var(--muted)}.parr .ic{width:4mm;height:4mm}
.vs{display:grid;grid-template-columns:1fr 1fr;gap:4mm}
.vs .glass{padding:4.5mm 5mm;display:flex;flex-direction:column;gap:2.6mm}
.vs h3{font-size:11.5pt;line-height:1.25}
.cover-tag{font-size:9pt;color:var(--muted);letter-spacing:.04em}
"""


def background_uri(spec):
    """The glow background as ONE raster image (same layers as feed_report_pdf .page: 3 radial glows + 160deg linear).
    Chromium writes CSS radial gradients with alpha as soft masks and macOS Preview.app can drop them (flat black);
    a plain JPEG renders the same everywhere. Light noise hides banding."""
    import io, base64
    import numpy as np
    from PIL import Image
    W, H, k = 794, 1123, 2
    hexc = lambda h: np.array([int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)], float)
    bg, bg2, pc, sc = hexc(spec["bg"]), hexc(spec["bg2"]), hexc(spec["accent"]), hexc(spec["glow2"])
    mm = 96 / 25.4 * k
    y, x = np.mgrid[0:H * k, 0:W * k].astype(float)
    th = np.radians(160); dx, dy = np.sin(th), -np.cos(th)
    L = abs(W * k * dx) + abs(H * k * dy)
    t = np.clip(((x - W * k / 2) * dx + (y - H * k / 2) * dy) / L + 0.5, 0, 1)[..., None]
    img = np.where(t < 0.45, bg2 + (bg - bg2) * (t / 0.45), bg)
    for cx, cy, r, col, a in [(1, 0, 120, pc, .38), (0, 1, 110, sc, .35), (1, .7, 70, pc, .14)]:
        d = np.hypot(x - cx * W * k, y - cy * H * k) / (r * mm)
        al = (a * np.clip(1 - d / 0.7, 0, 1))[..., None]
        img = img * (1 - al) + col * al
    img += np.random.default_rng(1).normal(0, 1.2, img.shape)
    buf = io.BytesIO()
    Image.fromarray(np.clip(img, 0, 255).astype("uint8")).save(buf, "JPEG", quality=92)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def build(spec, base):
    rel = lambda p: p if os.path.isabs(p) else os.path.join(base, p)
    logo, photo = data_uri(rel(spec["logo"])), data_uri(rel(spec["cover_photo"]))
    cl, dom, a = spec["client"], spec["domain"], spec["accent"]
    head = f'<div class="head"><img class="logo" src="{logo}" alt="{cl}"><span>{spec["header_text"]}</span></div>'
    pages = []

    def page(body, cls=""):
        n = len(pages) + 1
        left = spec["date"] if cls else f'{dom} · {spec["date"]}'
        pages.append(f'<section class="page {cls}">{"" if cls else head}{body}<div class="foot"><span>{left}</span><span>{n}</span></div></section>')

    def fig(s):
        img = data_uri(rel(s["img"]))
        cap = f'<figcaption>{s["caption"]}</figcaption>' if s.get("caption") else ""
        if s.get("frame", "phone") == "desktop":
            clip = "max-height:%smm;overflow:hidden" % s["h"] if s.get("h") else ""
            return (f'<figure class="fig"><div class="desk" style="width:100%"><div class="bar"><i></i><i></i><i></i><span>{dom}</span></div>'
                    f'<div style="{clip}"><img src="{img}" alt=""></div></div>{cap}</figure>')
        h = f'height:{s["h"]}mm;' if s.get("h") else ""
        mw = f' style="max-width:{s["w"]}mm;width:100%"' if s.get("w") else ' style="width:100%"'
        return f'<figure class="fig"{mw}><div class="phone{" tall" if s.get("tall") else ""}"style="{h}width:100%"><img src="{img}" alt=""></div>{cap}</figure>'

    def block(b):
        t = b["type"]
        if t == "cards":
            return f'<div class="grid{b.get("cols", 2)}">' + "".join(
                f'<div class="glass card"><span class="badge">{icon(i["icon"])}</span><h3>{i["title"]}</h3><p>{i["text"]}</p></div>' for i in b["items"]) + "</div>"
        if t == "compare":
            bf, af = b["before"], b["after"]
            facts = ""
            if b.get("facts"):
                facts = '<div class="glass facts">' + "".join(f'<div class="fact">{icon(f["icon"])}<span>{f["text"]}</span></div>' for f in b["facts"]) + "</div>"
            return (f'<div class="cmp"><div class="fig"><span class="lab old">{bf["label"]}</span>{fig(bf)}</div>'
                    f'<div class="mid">{icon("arrow-right")}</div>'
                    f'<div class="fig"><span class="lab new">{af["label"]}</span>{fig(af)}</div></div>{facts}')
        if t == "shots":
            n = len(b["items"])
            return f'<div class="shots" style="grid-template-columns:repeat({n},1fr)">' + "".join(fig(s) for s in b["items"]) + "</div>"
        if t == "brands":
            return '<div class="grid2">' + "".join(
                f'<div class="glass btile">{tile(i["logo"])}<div><h3>{i["name"]}</h3><p>{i["text"]}</p></div></div>' for i in b["items"]) + "</div>"
        if t == "hub":
            c = b["center"]; n = len(b["items"])
            cols = "".join(f'<div class="glass col"><div class="item">{icon(i["icon"])}<span>{i["text"]}</span></div></div>' for i in b["items"])
            return (f'<div class="hub"><div class="hubtop">{icon(c["icon"])}{c["text"]}</div><div class="stem"></div>'
                    f'<div class="beam" style="width:{max(100 - 100 // n, 40)}%"></div>'
                    f'<div class="grid{min(n, 4)}" style="width:100%;display:grid;grid-template-columns:repeat({n},1fr);gap:3mm">{cols}</div></div>')
        if t == "checks":
            rows = "".join(f'<div class="ck">{icon("check")}<span>{x}</span></div>' for x in b["items"])
            rows += "".join(f'<div class="ck wait">{icon("clock")}<span>{x}</span></div>' for x in b.get("wait", []))
            ttl = f'<h3>{b["title"]}</h3>' if b.get("title") else ""
            return f'<div class="glass checks">{ttl}{rows}</div>'
        if t == "bars":
            rows = "".join(
                f'<div class="brow"><span class="nm">{icon(r["icon"])}{r["label"]}</span><span class="track"><i style="width:{max(r["pct"], 1.2):.1f}%"></i></span>'
                f'<b class="v">{r["value"]}</b></div>' for r in b["rows"])
            note = f'<p class="why">{b["note"]}</p>' if b.get("note") else ""
            return f'<div class="glass bars"><h3>{b["title"]}</h3>{rows}{note}</div>'
        if t == "path":
            chain = ""
            for n, st in enumerate(b["steps"]):
                if n: chain += f'<span class="parr">{icon("arrow-right")}</span>'
                chain += (f'<div class="pstep {st.get("state", "")}"><span class="badge">{icon(st["icon"])}</span>'
                          f'<h4>{st["title"]}</h4>' + (f'<p>{st["text"]}</p>' if st.get("text") else "") + '</div>')
            ttl = f'<h3>{b["title"]}</h3>' if b.get("title") else ""
            return f'<div class="glass path"><span class="tag {b.get("cls", "new")}">{b["tag"]}</span>{ttl}<div class="pchain">{chain}</div></div>'
        if t == "vs":
            def side(x):
                rows = "".join(f'<div class="fact">{icon(i["icon"])}<span>{i["text"]}</span></div>' for i in x["items"])
                return f'<div class="glass"><span class="tag {x.get("cls", "new")}">{x["tag"]}</span><h3>{x["title"]}</h3>{rows}</div>'
            return f'<div class="vs">{side(b["left"])}{side(b["right"])}</div>'
        if t == "serp":
            out = ""
            for i in b["items"]:
                out += (f'<div class="glass serp"><div class="su"><span class="sfav">{icon("globe")}</span>{i["url"]}</div>'
                        f'<div class="stag">Title</div><div class="st">{i["title"]}</div>'
                        f'<div class="stag">Description</div><div class="sd">{i["desc"]}</div>'
                        f'<div class="stag">H1</div><div class="sh">{i["h1"]}</div></div>')
            return out
        if t == "code":
            body = "".join(f'<div class="cl">{l}</div>' for l in b["lines"])
            return f'<div class="glass codeb"><div class="stag">{b["title"]}</div>{body}</div>'
        if t == "photo":
            cap = f'<figcaption>{b["caption"]}</figcaption>' if b.get("caption") else ""
            return (f'<figure class="fig"><div class="glass" style="width:100%;overflow:hidden;height:{b.get("h", 70)}mm"><img src="{data_uri(rel(b["img"]))}" alt="" '
                    f'style="width:100%;height:100%;object-fit:cover;object-position:50% 55%;display:block"></div>{cap}</figure>')
        if t == "metrics":
            return '<div class="metrics">' + "".join(f'<div class="glass metric"><b>{i["value"]}</b><span>{i["label"]}</span></div>' for i in b["items"]) + "</div>"
        if t == "callout":
            return f'<div class="callout">{icon(b["icon"])}<span>{b["text"]}</span></div>'
        if t == "logos":
            return logos(*b["names"])
        if t == "table":
            # Numeric columns (every body cell is a number) are right-aligned, nowrap, shrink-to-fit, so the text
            # column gets the width. A head entry "Name|unit" renders the unit on its own small line under the name
            # (no ugly mid-phrase wraps like "COST, / USD").
            strip = lambda c: re.sub(r"<[^>]+>", "", str(c)).replace("\xa0", " ").strip()
            hl = set(b.get("hl", []))
            num = [all(re.fullmatch(r"[+\-−]?[\d\s.,]+%?", strip(r[i])) for r in b["rows"] if strip(r[i])) for i in range(len(b["head"]))]
            def th_html(i, h):
                name, _, unit = h.partition("|")
                inner = name + (f"<small>{unit}</small>" if unit else "")
                c = ("n" if num[i] else "") + (" hl" if i in hl else "")
                return f'<th class="{c.strip()}">{inner}</th>' if c.strip() else f"<th>{inner}</th>"
            th = "".join(th_html(i, h) for i, h in enumerate(b["head"]))
            def td(i, c):
                k = ("n" if num[i] else "") + (" hl" if i in hl else "")
                return f'<td class="{k.strip()}">{c}</td>' if k.strip() else f"<td>{c}</td>"
            tr = "".join("<tr>" + "".join(td(i, c) for i, c in enumerate(r)) + "</tr>" for r in b["rows"])
            return f'<div class="glass tbl"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'
        sys.exit("unknown block type: " + t)

    # cover
    if not spec.get("no_cover"):
      phst = (' style="height:auto;max-width:%smm"' % spec["cover_photo_max_w"]) if spec.get("cover_photo_max_w") else ""
      page(f"""<div class="cvph"><img class="logo" src="{logo}" alt="{cl}"><img class="ph" src="{photo}" alt="{cl}"{phst}></div>
<div class="cv-in"><div class="bar-acc"></div>
<h1>{spec["title"]}</h1><p class="lead">{spec["lead"]}</p>
{logos(*spec["cover_logos"]) if spec.get("cover_logos") else ""}</div>""", "cover")

    for pg in spec["pages"]:
        sub = f'<p class="sub">{pg["sub"]}</p>' if pg.get("sub") else ""
        page(f'<h2>{pg["title"]}</h2>{sub}' + "".join(block(b) for b in pg["blocks"]))

    cz = spec.get("closing")
    if cz and not spec.get("no_closing"):
      page(f'<h2>{cz["title"]}</h2>' + block({"type": "cards", "cols": 2, "items": cz["items"]}) +
         (block(cz["callout"] | {"type": "callout"}) if cz.get("callout") else "") +
         (logos(*cz["logos"]) if cz.get("logos") else "") +
         (block(cz["photo"] | {"type": "photo"}) if cz.get("photo") else ""))

    css = base_pdf.CSS + VISUAL_CSS + EXTRA_CSS + WORK_CSS + f'.page{{background:url({background_uri(spec)}) center/100% 100% no-repeat !important}}'

    if spec.get("polish"):
        css = snap_css(css + POLISH_CSS)
    for k, v in {"__PRGB__": base_pdf.hex_rgb(a), "__SRGB__": base_pdf.hex_rgb(spec["glow2"]), "__P__": a, "__PL__": a,
                 "__BG2__": spec["bg2"], "__BG__": spec["bg"], "__FONT__": "Inter Tight", "__DARK__": spec["ink_dark"]}.items():
        css = css.replace(k, v)
    doc = (f'<!doctype html><html lang="{spec.get("lang", "en")}"><head><meta charset="utf-8"><title>{cl} - {spec["title"]}</title>'
           '<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;500;600;700&family=Oswald:wght@500;600;700&display=swap" rel="stylesheet">'
           f'<style>{css}</style></head><body>{"".join(pages)}</body></html>')
    if "—" in doc:
        sys.exit("ERROR: em dash in report text - use a hyphen (workspace rule)")
    return doc


POLISH_CSS = """
/* spec "polish": consistency fixes */
h1,h2,h3{line-height:1.3}
p,.sub,.lead{max-width:150mm}
.page{font-variant-numeric:tabular-nums}
.page span,.page small{line-height:1.4}
.node{padding:2.8mm 3.6mm}
.pill{padding:1.2mm 3.2mm}
.chip{padding:2.8mm 4.5mm}
/* grids of identical cards become columns under a hairline, not boxes (audit point 27) */
.grid2>.glass.card,.grid3>.glass.card,.did.glass{background:none;border:0;border-top:1px solid var(--line);border-radius:0;box-shadow:none;padding:4mm 1mm 0}
"""


def snap_css(css):
    """Snap radii to a 3-step scale (3mm / 5mm / 7mm, pills stay) and font sizes to a 6-step pt scale."""
    def rad(m):
        v, u = float(m.group(1)), m.group(2)
        mm = v if u == "mm" else v * 25.4 / 96
        return "border-radius:" + ("3mm" if mm <= 3.6 else "5mm" if mm <= 5.6 else "7mm")
    css = re.sub(r"border-radius:([\d.]+)(mm|px)(?![\d.]*[ ,%])", rad, css)
    def fs(m):
        v = float(m.group(1))
        return "font-size:%spt" % next(x for x in (9, 10.5, 12.5, 15, 21, 32, 999) if v <= {9: 9.7, 10.5: 11.5, 12.5: 13.5, 15: 18, 21: 24, 32: 99, 999: 999}[x])
    return re.sub(r"font-size:([\d.]+)pt", fs, css)


def main():
    spec_path = sys.argv[1]
    base = os.path.dirname(os.path.abspath(spec_path))
    spec = json.load(open(spec_path, encoding="utf-8"))
    out = os.path.join(base, spec["out"])
    html_path = os.path.splitext(out)[0] + ".html"
    open(html_path, "w", encoding="utf-8").write(build(spec, base))

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch(); pg = br.new_page(viewport={"width": 794, "height": 1123})
        pg.goto("file://" + os.path.abspath(html_path), wait_until="networkidle")
        pg.evaluate("document.fonts.ready")
        if spec.get("autofit"):
            # Optional (spec key "autofit": max zoom, e.g. 1.3): enlarge each content page's blocks (text, tables,
            # screenshots) as far as the page allows, so small type fills the empty space. Cover is skipped.
            pg.evaluate("""([mx,steps])=>{for(const p of document.querySelectorAll('.page:not(.cover)')){
              const kids=[...p.children].filter(c=>!c.classList.contains('foot')&&!c.classList.contains('head'));
              const limit=p.getBoundingClientRect().bottom-72;
              const fits=()=>Math.max(...kids.map(c=>c.getBoundingClientRect().bottom))<=limit&&
                kids.every(c=>c.scrollWidth<=c.clientWidth+1);
              let lo=1,hi=mx;
              for(let i=0;i<12;i++){const m=(lo+hi)/2;kids.forEach(c=>c.style.zoom=m);if(fits())lo=m;else hi=m}
              if(steps){lo=[...steps].filter(x=>x<=lo).pop()||1}
              kids.forEach(c=>c.style.zoom=lo);p.dataset.zoom=lo.toFixed(2)}}""", [spec["autofit"], spec.get("autofit_steps")])
            print("autofit zoom per page:", pg.evaluate("[...document.querySelectorAll('.page')].map(p=>p.dataset.zoom||'-').join(' ')"))
        over = pg.evaluate("""[...document.querySelectorAll('.page')].map((p,i)=>{const r=p.getBoundingClientRect();
          const m=Math.max(...[...p.children].filter(c=>!c.classList.contains('foot')).map(c=>c.getBoundingClientRect().bottom));
          return [i+1, Math.round(r.bottom-m)]}).filter(x=>x[1]<50)""")
        broken = pg.evaluate("[...document.images].filter(i=>!i.naturalWidth).length")
        pg.pdf(path=out, format="A4", print_background=True, prefer_css_page_size=True)
        br.close()
    if broken: print("WARNING broken images:", broken)
    if over: print("WARNING pages with content touching/over the footer (page, px left):", over)
    print("PDF:", out, f"({os.path.getsize(out)/1e6:.1f} MB)")

    qa = os.path.join(base, "qa"); os.makedirs(qa, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".swift", delete=False) as f:
        f.write(base_pdf.SWIFT_QA)
    r = subprocess.run(["swift", f.name, out, qa], capture_output=True, text=True)
    print(f"QA: {r.stdout.strip()} pages rendered to {qa}" if r.returncode == 0 else "QA failed: " + r.stderr[-300:])


if __name__ == "__main__":
    main()
