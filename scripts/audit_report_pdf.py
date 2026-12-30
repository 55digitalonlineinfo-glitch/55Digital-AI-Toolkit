#!/usr/bin/env python3
"""
audit_report_pdf.py - client PDF of a full Google Ads account audit (dark glass A4).

Purpose
    Renders one JSON spec, written after /55-google-ads-audit, in this order:
      1. cover: account score 1-100, short SWOT, headline numbers
      2. fix summary High -> Medium -> Low, then the executive summary
      3. findings table: Item | Status | Finding | Why fix it | If we do not fix it | How to fix it
      4. what works well, action checklist, manual verification, all failed items
    Every block is measured in headless Chromium and packed into fixed A4 pages; the table header
    repeats and a category heading is never left alone at the bottom of a page.

Setup
    .venv/bin/python with playwright + chromium. QA page renders need macOS swift/PDFKit.

Usage
    .venv/bin/python scripts/audit_report_pdf.py <spec.json> [--out <file.pdf>] [--no-qa]
    Spec keys: client, lang (en|pl|uk, default en), date_label,
    brand{primary,primary_light,bg,bg2,secondary,font,logo}, cover_image (optional), score (1-100),
    score_reason, kpis[{v,l}], swot{s,w,o,t: [text]}, fix{high,medium,low: [html]}, exec (html),
    rows[{cat,item,status,finding,why,ifnot,fix}], labels (optional: override any title or column
    head, so the same renderer serves other audit types), working[{icon,t,d}],
    checklist[{text,state: done|todo}], manual[text], failed (optional override).
    Status values: ok | fail | manual | na | fixed. Relative paths resolve against the spec folder.

Rules
    All numbers come from the audit itself, never retyped from memory. The build stops on an em
    dash and on row description gaps (scripts/audit_rows_check.py), and keeps every font at
    8.5pt or more.
"""
import argparse, html, json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import feed_report_pdf as base_pdf  # CSS, SWIFT_QA, hex_rgb, apply_guidelines
import pdf_visuals as pv            # icon(), VISUAL_CSS
from audit_rows_check import check as check_rows

LABELS = {
    "pl": dict(head="Audyt konta Google Ads", eyebrow="Audyt konta Google Ads", title_a="Audyt konta", title_b="Google Ads",
               score_of="z 100", swot="Analiza SWOT", s="Mocne strony", w="Słabe strony", o="Szanse", t="Zagrożenia",
               fix_h="Podsumowanie poprawek", fix_sub="Od najpilniejszych do najmniej pilnych.", high="Wysoki priorytet", medium="Średni priorytet", low="Niski priorytet",
               exec_h="Podsumowanie dla zarządu", table_h="Pełna tabela audytu", table_sub="Każdy sprawdzony punkt: wynik, dlaczego go poprawiać, co się stanie jeśli tego nie zrobimy i jak to naprawić.",
               c_item="Punkt", c_status="Status", c_find="Ustalenie", c_why="Dlaczego poprawić", c_if="Jeśli nie poprawimy", c_fix="Jak naprawić",
               st=dict(ok="OK", fail="Błąd", manual="Ręcznie", na="N/D", fixed="Zrobione"),
               work_h="Co działa dobrze", work_sub="Tego nie ruszamy, żeby przez przypadek nie popsuć wyników.",
               chk_h="Lista działań", chk_sub="Każdy błąd jako jedno konkretne działanie.", done="zrobione", todo="do zrobienia",
               man_h="Do ręcznej weryfikacji", man_sub="Tych punktów nie da się sprawdzić przez API Google Ads.",
               fail_h="Wszystkie błędy (pełna lista)", fail_sub="Lista kontrolna, nic nie pominięto.",
               n_fail="błędów", n_fixed="naprawionych po audycie", n_ok="w porządku", n_man="do sprawdzenia ręcznie"),
    "uk": dict(head="Аудит акаунту Google Ads", eyebrow="Аудит акаунту Google Ads", title_a="Аудит акаунту", title_b="Google Ads",
               score_of="зі 100", swot="SWOT-аналіз", s="Сильні сторони", w="Слабкі сторони", o="Можливості", t="Загрози",
               fix_h="Підсумок виправлень", fix_sub="Від найтермінових до найменш термінових.", high="Високий пріоритет", medium="Середній пріоритет", low="Низький пріоритет",
               exec_h="Підсумок для керівництва", table_h="Повна таблиця аудиту", table_sub="Кожен перевірений пункт: результат, чому виправляти, що буде, якщо не виправимо, і як виправити.",
               c_item="Пункт", c_status="Статус", c_find="Знахідка", c_why="Чому виправити", c_if="Якщо не виправимо", c_fix="Як виправити",
               st=dict(ok="OK", fail="Помилка", manual="Вручну", na="Н/Д", fixed="Зроблено"),
               work_h="Що працює добре", work_sub="Цього не чіпаємо, щоб випадково не зіпсувати результат.",
               chk_h="Список дій", chk_sub="Кожна помилка як одна конкретна дія.", done="зроблено", todo="треба зробити",
               man_h="Для ручної перевірки", man_sub="Ці пункти не можна перевірити через API Google Ads.",
               fail_h="Усі помилки (повний список)", fail_sub="Контрольний список, нічого не пропущено.",
               n_fail="помилок", n_fixed="виправлено після аудиту", n_ok="у порядку", n_man="для ручної перевірки"),
    "en": dict(head="Google Ads account audit", eyebrow="Google Ads account audit", title_a="Account audit", title_b="Google Ads",
               score_of="of 100", swot="SWOT analysis", s="Strengths", w="Weaknesses", o="Opportunities", t="Threats",
               fix_h="Fix summary", fix_sub="Most urgent first.", high="High priority", medium="Medium priority", low="Low priority",
               exec_h="Executive summary", table_h="Full audit table", table_sub="Every item checked: result, why fix it, what happens if we do not, and how to fix it.",
               c_item="Item", c_status="Status", c_find="Finding", c_why="Why fix it", c_if="If we do not fix it", c_fix="How to fix it",
               st=dict(ok="Pass", fail="Fail", manual="Manual", na="N/A", fixed="Fixed"),
               work_h="What is working well", work_sub="Do not touch these.",
               chk_h="Action checklist", chk_sub="Every fail as one concrete action.", done="done", todo="to do",
               man_h="Manual verification needed", man_sub="These points cannot be checked through the Google Ads API.",
               fail_h="All failed items (complete)", fail_sub="Completeness backstop, nothing trimmed.",
               n_fail="fails", n_fixed="fixed after the audit", n_ok="passed", n_man="manual checks"),
}
STATUS_COLOR = dict(ok="#4ade80", fail="#ff6b5e", manual="#ffb020", na="#8b90a0", fixed="#5ac8fa")

EXTRA_CSS = '''
.logo.tilew{background:#fff;border-radius:2mm;padding:1mm 2.4mm}
.logo.big.tilew{height:13mm;padding:1.6mm 3.4mm;border-radius:3mm}
.page>*{flex-shrink:0}.page h2{margin-top:0;line-height:1.15}.page h2+.sub{margin-top:2.2mm}.page .head{margin-bottom:1mm}
.cover{gap:5mm}.cover .cover-in{margin-top:6mm;gap:5mm}
.cover h1{font-size:28pt}
.top2{display:grid;grid-template-columns:78mm 1fr;gap:4mm;align-items:stretch}
.scorebox{padding:5mm;display:flex;flex-direction:column;align-items:center;gap:2mm;text-align:center}
.scorebox svg{width:46mm;height:46mm}.scorebox p{font-size:9pt;line-height:1.4;color:#d0d3db}
.photo{padding:0;overflow:hidden;display:flex;align-items:center;justify-content:center;background:#fff}
.photo img{width:100%;height:auto;display:block}
.swot{display:grid;grid-template-columns:1fr 1fr;gap:4mm}
.sw{padding:4mm 4.5mm}.sw h3{display:flex;align-items:center;gap:2mm;font-size:11pt;margin-bottom:2mm}
.sw ul{list-style:none;display:flex;flex-direction:column;gap:1.3mm;font-size:8.8pt;line-height:1.35;color:#d6d8df}
.sw li{padding-left:3.4mm;position:relative}.sw li::before{content:"";position:absolute;left:0;top:1.9mm;width:1.4mm;height:1.4mm;border-radius:50%;background:var(--c)}
.sw .ic{width:4.6mm;height:4.6mm;color:var(--c)}
.kp2{display:grid;grid-template-columns:1fr 1fr;gap:3mm}.kp2 .kpi{padding:4mm;display:flex;flex-direction:column;justify-content:center}.kp2 .kpi b{font-size:17pt}.kp4{display:grid;grid-template-columns:repeat(4,1fr);gap:3mm}
.kp4 .kpi{padding:3.6mm 4mm}.kp4 .kpi b{font-size:15pt}
.cnts{display:grid;grid-template-columns:repeat(4,1fr);gap:3mm}
.cnt{padding:3.4mm 4mm}.cnt b{display:block;font-size:16pt}.cnt span{font-size:8.5pt;color:var(--muted)}
.lv{display:flex;align-items:center;gap:2.5mm;margin-top:1mm}.lv h3{font-size:12.5pt}
.dot{display:inline-block;width:2.6mm;height:2.6mm;border-radius:50%;flex:none}
.fx,.ck,.fl{border-radius:3mm}.fx{display:flex;gap:3mm;padding:3mm 4mm;font-size:9pt;line-height:1.42;color:#dfe1e7}
.fx i{flex:none;width:6.4mm;height:6.4mm;border-radius:50%;border:1px solid var(--c);color:var(--c);font-style:normal;font-weight:700;font-size:8.5pt;display:flex;align-items:center;justify-content:center}
.fx b{color:#fff}
.exec{padding:5mm;font-size:9.8pt;line-height:1.55;color:#e3e5ea}.exec b{color:#fff}
table.audit{table-layout:fixed;width:100%;border-collapse:collapse}
table.audit th{font-size:8.5pt;padding:2mm 1.6mm;vertical-align:bottom;letter-spacing:.03em}
table.audit td{font-size:8.5pt;line-height:1.42;padding:2.6mm 1.8mm;vertical-align:top;border-bottom:1px solid rgba(255,255,255,.08);color:#d6d8df;overflow-wrap:break-word;hyphens:manual}
table.audit td.it{color:#fff;font-weight:600;font-size:8.5pt;border-left:2px solid var(--sc);padding-left:3mm}
table.audit tr.s-ok td,table.audit tr.s-na td,table.audit tr.s-manual td{color:#9fa3b1}
table.audit tr.s-ok td.it,table.audit tr.s-na td.it,table.audit tr.s-manual td.it{color:#e6e8ee}
table.audit tr.s-ok td.it{border-left-color:rgba(74,222,128,.55)}
table.audit tr.s-fail td:nth-child(5){color:#ffd0cb}
table.audit tr.s-fail td:nth-child(6),table.audit tr.s-fixed td:nth-child(6){color:#eef0f4}
table.audit tbody tr:not(.cat):nth-child(even) td{background:rgba(255,255,255,.025)}
table.audit th{vertical-align:middle;padding-left:1.8mm}table.audit th:first-child{padding-left:3.4mm}
table.audit td.st{white-space:nowrap;padding-right:3mm}
table.audit code{font-family:inherit;color:#fff;font-weight:600}
table.audit tr.cat td{background:rgba(__PRGB__,.16);color:#fff;font-weight:700;font-size:9.5pt;padding:2mm 2.4mm;border-bottom:1px solid rgba(__PRGB__,.5)}
.sd{display:inline-flex;align-items:center;gap:1.4mm;font-weight:600;color:#fff}table.audit .sd{display:inline-flex}
.tblwrap{padding:0 2mm}.measure table.audit{width:176mm}
.cardsw{display:grid;grid-template-columns:1fr 1fr;gap:3.5mm}
.wk{padding:4mm;display:flex;gap:3mm;align-items:flex-start}
.wk b{display:block;font-size:10pt;margin-bottom:.8mm}.wk span{font-size:8.8pt;line-height:1.42;color:#d0d3db}
.ck{display:flex;gap:3mm;align-items:flex-start;padding:2.1mm 3.4mm;font-size:9pt;line-height:1.4;color:#dfe1e7}
.ck u{flex:none;text-decoration:none;font-size:8.5pt;font-weight:600;min-width:18mm;display:inline-flex;align-items:center;gap:1.4mm}
.ck.done{color:#a7abb8}
.fl{display:flex;gap:3mm;padding:1.6mm 3.4mm;font-size:8.8pt;line-height:1.38;color:#d6d8df}
.fl i{flex:none;min-width:6mm;font-style:normal;color:var(--muted);font-weight:600}
.mlist{padding:4mm 5mm;display:flex;flex-direction:column;gap:1.4mm;font-size:8.8pt;line-height:1.4;color:#d0d3db}
.measure{position:absolute;left:-400mm;top:0;width:180mm}
.gapcol{display:flex;flex-direction:column;gap:5mm}
.gapcol.tight{gap:2mm}
.sect{display:flex;flex-direction:column;gap:2mm}
'''


def esc(s):
    return html.escape(s)


def gauge100(score, accent, of):
    c = 2 * 3.14159 * 42
    return (f'<svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="42" fill="none" stroke="rgba(255,255,255,.09)" stroke-width="10"/>'
            f'<circle cx="50" cy="50" r="42" fill="none" stroke="{accent}" stroke-width="10" stroke-linecap="round" '
            f'stroke-dasharray="{c * score / 100:.1f} {c:.1f}" transform="rotate(-90 50 50)"/>'
            f'<text x="50" y="55" text-anchor="middle" fill="#fff" font-family="Inter Tight" font-size="30" font-weight="700">{score}</text>'
            f'<text x="50" y="70" text-anchor="middle" fill="#a7abb8" font-family="Inter Tight" font-size="11">{esc(of)}</text></svg>')


def build_blocks(spec, L, path):
    """Return list of blocks: ('html', str) | ('cat', tr) | ('row', tr) | ('break', '')."""
    B = []
    H = lambda s: B.append(("html", s))
    rows = spec["rows"]
    # --- fix summary
    cnt = {k: len(spec["fix"][k]) for k in ("high", "medium", "low")}
    lv_color = dict(high="#ff6b5e", medium="#ffb020", low="#8fd3ff")
    H(f'<div><h2>{L["fix_h"]}</h2><p class="sub">{L["fix_sub"]}</p></div>')
    tot = max(sum(cnt.values()), 1)
    H('<div class="glass bars" style="padding:5mm">' + "".join(
        f'<div class="brow"><span class="nm"><span class="dot" style="background:{lv_color[k]}"></span>{L[k]}</span>'
        f'<span class="track"><i style="width:{cnt[k] / tot * 100:.1f}%;background:{lv_color[k]}"></i></span><b>{cnt[k]}</b></div>' for k in ("high", "medium", "low")) + '</div>')
    n = 0
    for k in ("high", "medium", "low"):
        H(f'<div class="lv"><span class="dot" style="background:{lv_color[k]}"></span><h3>{L[k]}</h3></div>')
        for t in spec["fix"][k]:
            n += 1
            H(f'<div class="glass fx" style="--c:{lv_color[k]}"><i>{n}</i><div>{t}</div></div>')
    H(f'<div><h2>{L["exec_h"]}</h2></div>')
    H(f'<div class="glass exec">{spec["exec"]}</div>')
    B.append(("break", ""))
    # --- findings table
    H(f'<div><h2>{L["table_h"]}</h2><p class="sub">{L["table_sub"]}</p></div>')
    last = None
    for r in rows:
        if r["cat"] != last:
            B.append(("cat", f'<tr class="cat"><td colspan="6">{esc(r["cat"])}</td></tr>')); last = r["cat"]
        col = STATUS_COLOR[r["status"]]
        B.append(("row", f'<tr class="s-{r["status"]}" style="--sc:{col}"><td class="it">{r["item"].replace("/", "/&#8203;")}</td><td class="st"><span class="sd"><span class="dot" style="background:{col}"></span>{L["st"][r["status"]]}</span></td>'
                         f'<td>{r["finding"]}</td><td>{r["why"]}</td><td>{r["ifnot"]}</td><td>{r["fix"]}</td></tr>'))
    B.append(("break", ""))
    # --- working well
    H(f'<div><h2>{L["work_h"]}</h2><p class="sub">{L["work_sub"]}</p></div>')
    H('<div class="cardsw">' + "".join(
        f'<div class="glass wk"><span class="badge">{pv.icon(w["icon"])}</span><div><b>{esc(w["t"])}</b><span>{w["d"]}</span></div></div>' for w in spec["working"]) + '</div>')
    # --- checklist
    H(f'<div><h2>{L["chk_h"]}</h2><p class="sub">{L["chk_sub"]}</p></div>')
    for i, c in enumerate(spec["checklist"], 1):
        col = STATUS_COLOR["fixed"] if c["state"] == "done" else STATUS_COLOR["fail"]
        H(f'<div class="glass ck {c["state"]}"><u><span class="dot" style="background:{col}"></span>{L[c["state"] if c["state"] == "done" else "todo"]}</u><div>{i}. {c["text"]}</div></div>')
    H(f'<div><h2>{L["man_h"]}</h2><p class="sub">{L["man_sub"]}</p></div>')
    H('<div class="glass mlist">' + "".join(f'<div>{esc(m)}</div>' for m in spec["manual"]) + '</div>')
    # --- failed items
    H(f'<div><h2>{L["fail_h"]}</h2><p class="sub">{L["fail_sub"]}</p></div>')
    def first_sentence(t):
        # cut at a sentence end (period + capital letter), then drop tags so a cut never leaves an unclosed <b>
        t = re.split(r"(?<=[a-zżźćńółęąś0-9%\)])\. (?=[A-ZŻŹĆŃÓŁĘĄŚ])", t)[0]
        return re.sub(r"<[^>]+>", "", t)
    failed = spec.get("failed") or [f'[{esc(r["cat"])}] {re.sub("<[^>]+>", "", r["item"])}: {r["failshort"] if "failshort" in r else first_sentence(r["finding"])}' for r in rows if r["status"] == "fail"]
    for i, f in enumerate(failed, 1):
        H(f'<div class="glass fl"><i>{i}</i><div>{f}</div></div>')
    return B


def thead(L):
    return (f'<thead><tr><th>{L["c_item"]}</th><th>{L["c_status"]}</th><th>{L["c_find"]}</th><th>{L["c_why"]}</th><th>{L["c_if"]}</th><th>{L["c_fix"]}</th></tr></thead>')


COLG = '<colgroup><col style="width:27mm"><col style="width:19mm"><col style="width:41mm"><col style="width:24mm"><col style="width:28mm"><col style="width:37mm"></colgroup>'


def cover_html(spec, L, logo_img, path):
    s = spec["swot"]; sc = spec["score"]
    big_logo = logo_img.replace('class="logo"', 'class="logo big tilew"')
    accent = "#ff6b5e" if sc < 50 else "#ffb020" if sc < 75 else "#4ade80"
    sw = lambda key, icon, col: (f'<div class="glass sw" style="--c:{col}"><h3>{pv.icon(icon)}{L[key]}</h3><ul>' + "".join(f"<li>{t}</li>" for t in s[key[0] if key != "t" else "t"]) + '</ul></div>')
    photo = f'<div class="glass photo"><img src="{path(spec["cover_image"])}" alt=""></div>' if spec.get("cover_image") else ""
    kp = "".join(f'<div class="glass kpi"><b>{esc(k["v"])}</b><span>{esc(k["l"])}</span></div>' for k in spec["kpis"])
    right = photo or f'<div class="kp2">{kp}</div>'
    return (f'<section class="page cover"><div class="cover-in">{big_logo}'
            f'<div class="eyebrow">{L["eyebrow"]}</div><h1>{L["title_a"]}<br><span class="accent">{L["title_b"]}</span> · {esc(spec["client"])}</h1></div>'
            f'<div class="top2"><div class="glass scorebox">{gauge100(sc, accent, L["score_of"])}<p>{esc(spec["score_reason"])}</p></div>{right}</div>'
            f'<div><h3 style="margin-bottom:2.5mm">{L["swot"]}</h3><div class="swot">{sw("s", "trending-up", "#4ade80")}{sw("w", "x", "#ff6b5e")}{sw("o", "target", "#5ac8fa")}{sw("t", "shield-check", "#ffb020")}</div></div>'
            f'<div class="foot"><span>{esc(spec.get("date_label", ""))}</span><span>1</span></div></section>')


def make_css(spec):
    b = spec["brand"]
    css = base_pdf.CSS.replace("__P__", b["primary"]).replace("__PL__", b.get("primary_light", b["primary"])) \
        .replace("__BG__", b.get("bg", "#17171b")).replace("__BG2__", b.get("bg2", "#1d1e25")) \
        .replace("__S__", b.get("secondary", "#6b748b")).replace("__PRGB__", base_pdf.hex_rgb(b["primary"])) \
        .replace("__SRGB__", base_pdf.hex_rgb(b.get("secondary", "#6b748b"))).replace("__FONT__", b.get("font", "Inter Tight"))
    vis = pv.VISUAL_CSS.replace("__PRGB__", base_pdf.hex_rgb(b["primary"])).replace("__DARK__", b.get("bg", "#17171b"))
    extra = EXTRA_CSS.replace("__PRGB__", base_pdf.hex_rgb(b["primary"]))
    return base_pdf.apply_guidelines(css + vis + extra)


def wrap_doc(spec, css, body):
    font_q = spec["brand"].get("font", "Inter Tight").replace(" ", "+")
    return (f'<!doctype html><html lang="{spec.get("lang", "en")}"><head><meta charset="utf-8"><title>{esc(spec["client"])} - audit</title>'
            f'<link href="https://fonts.googleapis.com/css2?family={font_q}:wght@400;500;600;700&display=swap" rel="stylesheet">'
            f'<style>{css}</style></head><body>{body}</body></html>')


def measure(spec, css, L, blocks):
    """Measure every block in headless Chromium at the real content width; returns heights in px + thead height."""
    from playwright.sync_api import sync_playwright
    parts, ri = [], []
    for i, (k, h) in enumerate(blocks):
        if k == "html":
            parts.append(f'<div class="mb" data-i="{i}">{h}</div>')
        elif k in ("cat", "row"):
            ri.append(i)
    rows_html = "".join(re.sub(r"^<tr", f'<tr data-i="{i}"', blocks[i][1]) for i in ri)
    body = (f'<div class="measure"><div class="gapcol">{"".join(parts)}</div>'
            f'<table class="audit">{COLG}{thead(L)}<tbody>{rows_html}</tbody></table></div>')
    doc = wrap_doc(spec, css, body)
    tmp = tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, dir=spec["_base"]); tmp.write(doc); tmp.close()
    with sync_playwright() as p:
        br = p.chromium.launch(); pg = br.new_page()
        pg.goto("file://" + tmp.name, wait_until="networkidle"); pg.evaluate("document.fonts.ready")
        hs = pg.evaluate("""()=>{const o={};document.querySelectorAll('[data-i]').forEach(e=>{o[e.dataset.i]=e.getBoundingClientRect().height});
          o.thead=document.querySelector('table.audit thead').getBoundingClientRect().height;
          o.mm=document.querySelector('.measure').getBoundingClientRect().width/180;return o}""")
        br.close()
    os.unlink(tmp.name)
    return hs


def paginate(blocks, hs):
    mm = hs["mm"]; gap = 5 * mm
    avail = 241 * mm
    pages, cur, used, in_table = [], [], 0.0, False
    i = 0

    def flush():
        nonlocal cur, used, in_table
        if cur: pages.append(cur)
        cur, used, in_table = [], 0.0, False

    while i < len(blocks):
        k, h = blocks[i]
        if k == "break":
            flush(); i += 1; continue
        hh = hs[str(i)] if k != "break" else 0
        if k in ("cat", "row"):
            need = hh + (0 if in_table else hs["thead"] + (gap if cur else 0))
            if k == "cat" and i + 1 < len(blocks):
                need += hs[str(i + 1)]
            if used + need > avail:
                flush(); need = hh + hs["thead"] + (hs[str(i + 1)] if k == "cat" and i + 1 < len(blocks) else 0)
            if not in_table:
                used += hs["thead"] + (gap if cur else 0); in_table = True
            cur.append((k, h)); used += hh
        else:
            # keep a heading block with the block that follows it
            nxt = hs.get(str(i + 1), 0) if (i + 1 < len(blocks) and blocks[i + 1][0] != "break" and ("<h2>" in h or 'class="lv"' in h)) else 0
            need = hh + (gap if cur else 0) + nxt
            if used + need > avail and cur:
                flush(); need = hh + nxt
            cur.append((k, h)); used += hh + (gap if len(cur) > 1 else 0); in_table = False
        i += 1
    flush()
    return pages


def render_pages(spec, L, logo_img, pages):
    out = []
    n = 1
    small_logo = logo_img.replace('class="logo"', 'class="logo tilew"')
    for pg in pages:
        n += 1
        inner, rows = "", ""
        for k, h in pg:
            if k in ("cat", "row"):
                rows += h
            else:
                if rows:
                    inner += f'<div class="glass tblwrap"><table class="audit">{COLG}{thead(L)}<tbody>{rows}</tbody></table></div>'; rows = ""
                inner += h
        if rows:
            inner += f'<div class="glass tblwrap"><table class="audit">{COLG}{thead(L)}<tbody>{rows}</tbody></table></div>'
        out.append(f'<section class="page"><div class="head">{small_logo}<span>{L["head"]}</span></div>{inner}'
                   f'<div class="foot"><span>{esc(spec.get("date_label", ""))}</span><span>{n}</span></div></section>')
    return "".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec"); ap.add_argument("--out"); ap.add_argument("--no-qa", action="store_true")
    ap.add_argument("--allow-thin", action="store_true", help="build despite row description gaps (only when the user says so)")
    a = ap.parse_args()
    base = os.path.dirname(os.path.abspath(a.spec))
    spec = json.load(open(a.spec, encoding="utf-8")); spec["_base"] = base
    gaps = check_rows(spec.get("rows", []))
    if gaps and not a.allow_thin:
        sys.exit("ERROR: audit rows have description gaps, fix them first (Row format in /55-google-ads-audit):\n" + "\n".join(gaps))
    L = dict(LABELS[spec.get("lang", "en")]); L.update(spec.get("labels") or {})  # spec "labels" re-titles the audit (e.g. server-side tracking)
    path = lambda p: "file://" + os.path.abspath(os.path.join(base, p))
    logo_img = f'<img class="logo" src="{path(spec["brand"]["logo"])}" alt="">'
    css = make_css(spec)
    blocks = build_blocks(spec, L, path)
    hs = measure(spec, css, L, blocks)
    pages = paginate(blocks, hs)
    body = cover_html(spec, L, logo_img, path) + render_pages(spec, L, logo_img, pages)
    doc = wrap_doc(spec, css, body)
    if "—" in doc:
        sys.exit("ERROR: em dash in report text - use a hyphen (workspace rule)")
    out = a.out or os.path.join(base, f'{spec.get("client", "client")} - audit.pdf')
    html_path = os.path.splitext(out)[0] + ".html"
    open(html_path, "w", encoding="utf-8").write(doc)

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch(); pg = br.new_page()
        pg.goto("file://" + os.path.abspath(html_path), wait_until="networkidle"); pg.evaluate("document.fonts.ready")
        over = pg.evaluate("""[...document.querySelectorAll('.page')].map((p,i)=>{const r=p.getBoundingClientRect();
          const m=Math.max(...[...p.children].filter(c=>!c.classList.contains('foot')).map(c=>c.getBoundingClientRect().bottom));
          return [i+1, Math.round(r.bottom-m)]}).filter(x=>x[1]<30)""")
        broken = pg.evaluate("[...document.images].filter(i=>!i.naturalWidth).map(i=>i.src)")
        pg.pdf(path=out, format="A4", print_background=True, prefer_css_page_size=True)
        br.close()
    if broken: print("WARNING broken images:", broken)
    if over: print("WARNING pages with content touching/over the footer (page, px left):", over)
    print("PDF:", out, f"({os.path.getsize(out) / 1e6:.1f} MB), {len(pages) + 1} pages")

    if not a.no_qa:
        qa = os.path.join(os.path.dirname(out), "qa"); os.makedirs(qa, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", suffix=".swift", delete=False) as f: f.write(base_pdf.SWIFT_QA)
        r = subprocess.run(["swift", f.name, out, qa], capture_output=True, text=True)
        print(f"QA: {r.stdout.strip()} pages rendered to {qa}/pageN.png" if r.returncode == 0 else "QA failed: " + r.stderr[-300:])


if __name__ == "__main__":
    main()
