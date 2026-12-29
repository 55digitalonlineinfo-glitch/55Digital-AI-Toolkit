#!/usr/bin/env python3
"""
keyword_research_pdf.py - client-facing PDF of a Keyword Planner research (search demand by cluster).

What it does
    Cover with totals, a launch-strategy page (one card per cluster), then one keyword table per
    cluster with monthly volume, competition, CPC range and a 12-month trend. Nothing is fetched:
    take the numbers from scripts/keyword_research.py and put them in the spec.

Usage
    .venv/bin/python scripts/keyword_research_pdf.py scripts/assets/keyword_research_spec.example.json [--out file.pdf] [--no-qa]

Spec shape
    {client, date, scope, currency, title_a, title_b, lead, strategy_intro,
     brand{primary, accent, bg, logo}, notes[{label, text}],
     sections[{title, desc, strategy_desc, notes[], keywords[{phrase, vol, comp: HIGH|MEDIUM|LOW,
               cpc_lo, cpc_hi, trend[12 numbers]}]}]}
    Three clusters fit the strategy page best. Keep a cluster to about 18 keywords (one page).

Needs playwright + chromium. The page-by-page PNG check uses macOS swift (skipped elsewhere).
"""
import argparse, json, os, subprocess, sys, tempfile

from feed_report_pdf import SWIFT_QA


def hex_to_rgb(h):
    h = h.lstrip('#')
    return ','.join(str(int(h[i:i+2], 16)) for i in (0, 2, 4))


def fmt_vol(v):
    if v == 0:
        return '-'
    return f'{v:,}'.replace(',', ' ')


def trend_bars(monthly):
    if not monthly:
        return ''
    mx = max(monthly) or 1
    bars = []
    for v in monthly:
        h = max(2, int(v / mx * 18))
        peak_cls = ' class="peak"' if v == mx else ''
        bars.append(f'<span{peak_cls} style="height:{h}px"></span>')
    return '<div class="trend-bar">' + ''.join(bars) + '</div>'


def vol_cell(vol):
    if vol == 0:
        return '<span class="kw-vol low">-</span>'
    return f'<span class="kw-vol">{fmt_vol(vol)}</span>'


def comp_pill(comp):
    if comp == 'HIGH':
        return '<span class="pill pill-high">High</span>'
    if comp == 'MEDIUM':
        return '<span class="pill pill-medium">Medium</span>'
    if comp == 'LOW':
        return '<span class="pill pill-low">Low</span>'
    return ''


def cpc_cell(lo, hi, currency):
    if lo is None:
        return '<span class="kw-cpc">-</span>'
    return f'<span class="kw-cpc">{lo}-{hi} {currency}</span>'


def kw_table(keywords, currency=''):
    rows = []
    for kw in keywords:
        row = (
            '<tr>'
            + '<td class="kw-phrase">' + kw['phrase'] + '</td>'
            + '<td>' + vol_cell(kw.get('vol', 0)) + '</td>'
            + '<td>' + comp_pill(kw.get('comp', '')) + '</td>'
            + '<td>' + cpc_cell(kw.get('cpc_lo'), kw.get('cpc_hi'), currency) + '</td>'
            + '<td>' + trend_bars(kw.get('trend', [])) + '</td>'
            + '</tr>'
        )
        rows.append(row)
    return (
        '<table class="kw-table">'
        '<thead><tr>'
        '<th>Keyword</th>'
        '<th>Searches / mo</th>'
        '<th>Competition</th>'
        '<th>CPC</th>'
        '<th>Trend (12 mo)</th>'
        '</tr></thead>'
        '<tbody>' + ''.join(rows) + '</tbody>'
        '</table>'
    )


def note_card(n):
    return (
        '<div class="note-card">'
        + '<div class="note-card-label">' + n['label'] + '</div>'
        + '<p>' + n['text'] + '</p>'
        + '</div>'
    )


def build_html(spec, logo_abs_path):
    brand = spec['brand']
    primary = brand['primary']
    accent = brand.get('accent', '#00AAD2')
    bg = brand.get('bg', '#0D1B2A')
    primary_rgb = hex_to_rgb(primary)

    if logo_abs_path and os.path.exists(logo_abs_path):
        lhtml = '<img src="' + logo_abs_path + '" alt="' + spec['client'] + '" style="height:20px;">'
    else:
        lhtml = '<span class="logo-text">' + spec['client'] + '</span>'

    sections = spec['sections']
    total_vol_s1 = sum(k.get('vol', 0) for k in sections[0]['keywords'])
    kw_count = sum(len(s['keywords']) for s in sections)

    tiles_html = (
        '<div class="tiles">'
        + '<div class="tile"><div class="tile-val">' + str(kw_count) + '</div>'
        + '<div class="tile-label">keywords checked in<br>Keyword Planner</div></div>'
        + '<div class="tile"><div class="tile-val">' + fmt_vol(total_vol_s1) + '</div>'
        + '<div class="tile-label">searches / mo<br>top cluster</div></div>'
        + '<div class="tile"><div class="tile-val">' + str(len(sections)) + '</div>'
        + '<div class="tile-label">priority campaign<br>clusters</div></div>'
        + '</div>'
    )

    cover_notes = ''.join(note_card(n) for n in spec.get('notes', []))

    cover_page = (
        '<div class="page cover">'
        + '<div class="cover-logo">' + lhtml + '</div>'
        + '<div class="cover-eyebrow">Google Ads · Keyword Planner · Search demand</div>'
        + '<h1>' + spec['title_a'] + '<br><em>' + spec['title_b'] + '</em></h1>'
        + '<p class="cover-lead">' + spec['lead'] + '</p>'
        + tiles_html
        + cover_notes
        + '<div class="cover-footer">Checked ' + spec['date'] + ' · ' + spec['scope'] + '</div>'
        + '<div class="pnum">1</div>'
        + '</div>'
    )

    strategy_cards = []
    for i, s in enumerate(sections, 1):
        cls = 'strategy-card primary-card' if i == 1 else 'strategy-card'
        s_vol = sum(k.get('vol', 0) for k in s['keywords'])
        card = (
            '<div class="' + cls + '">'
            + '<div class="strategy-num">0' + str(i) + '</div>'
            + '<div class="strategy-title">' + s['title'] + '</div>'
            + '<div class="strategy-body">' + s['strategy_desc']
            + '<br><br><b>' + str(len(s['keywords'])) + ' keywords · ~' + fmt_vol(s_vol) + ' searches/mo</b>'
            + '</div>'
            + '</div>'
        )
        strategy_cards.append(card)

    strategy_page = (
        '<div class="page inner">'
        + '<div class="page-header">'
        + '<div class="page-header-left">' + lhtml + '</div>'
        + '<div class="page-header-right">Keyword research</div>'
        + '</div>'
        + '<div class="section-title">Launch strategy</div>'
        + '<div class="section-sub">' + spec.get('strategy_intro', '') + '</div>'
        + '<div class="strategy-grid">' + ''.join(strategy_cards) + '</div>'
        + '<div class="pnum">2</div>'
        + '</div>'
    )

    kw_pages = []
    for i, s in enumerate(sections, 1):
        section_notes = ''.join(note_card(n) for n in s.get('notes', []))
        page = (
            '<div class="page inner">'
            + '<div class="page-header">'
            + '<div class="page-header-left">' + lhtml + '</div>'
            + '<div class="page-header-right">Keyword research</div>'
            + '</div>'
            + '<div class="section-title">Cluster ' + str(i) + ': ' + s['title'] + '</div>'
            + '<div class="section-sub">' + s['desc'] + '</div>'
            + kw_table(s['keywords'], spec.get('currency', ''))
            + section_notes
            + '<div class="pnum">' + str(i + 2) + '</div>'
            + '</div>'
        )
        kw_pages.append(page)

    pages_html = cover_page + strategy_page + ''.join(kw_pages)

    css = (
        "*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }\n"
        "@page { size: 210mm 297mm; margin: 0; }\n"
        "body { font-family: 'Inter', sans-serif; background: " + bg + "; color: #e8edf2;"
        " -webkit-print-color-adjust: exact; print-color-adjust: exact; }\n"
        ".page { width: 210mm; min-height: 297mm; max-height: 297mm; overflow: hidden;"
        " position: relative; page-break-after: always; background: " + bg + "; display: flex; flex-direction: column; }\n"
        ".page::before { content: ''; position: absolute; inset: 0;"
        " background: radial-gradient(ellipse 60% 40% at 80% 10%, " + primary + "25 0%, transparent 70%),"
        " radial-gradient(ellipse 50% 30% at 10% 90%, " + accent + "18 0%, transparent 60%); pointer-events: none; }\n"
        ".cover { padding: 14mm 14mm 10mm; display: flex; flex-direction: column; }\n"
        ".cover-logo { margin-bottom: 11mm; }\n"
        ".logo-text { font-family: 'Oswald', sans-serif; font-size: 14px; font-weight: 600; letter-spacing: 0.04em; color: " + primary + "; }\n"
        ".cover-eyebrow { font-size: 8px; font-weight: 500; letter-spacing: 0.14em; text-transform: uppercase; color: " + primary + "; margin-bottom: 6mm; }\n"
        ".cover h1 { font-family: 'Oswald', sans-serif; font-size: 38px; font-weight: 700; line-height: 1.1; margin-bottom: 5mm; }\n"
        ".cover h1 em { color: " + primary + "; font-style: normal; }\n"
        ".cover-lead { font-size: 10.5px; line-height: 1.7; color: #8fa3b1; max-width: 148mm; margin-bottom: 7mm; }\n"
        ".tiles { display: flex; gap: 4mm; margin-bottom: 6mm; }\n"
        ".tile { background: rgba(255,255,255,0.05); box-shadow: inset 0 0 0 1px rgba(255,255,255,0.08);"
        " border-radius: 6px; padding: 4mm 5mm; flex: 1; }\n"
        ".tile-val { font-family: 'Oswald', sans-serif; font-size: 28px; font-weight: 700; color: " + primary + "; line-height: 1; margin-bottom: 1.5mm; }\n"
        ".tile-label { font-size: 8px; color: #8fa3b1; line-height: 1.45; }\n"
        ".cover-footer { margin-top: auto; font-size: 7.5px; color: #8fa3b1;"
        " padding-top: 4mm; border-top: 1px solid rgba(255,255,255,0.07); }\n"
        ".inner { padding: 10mm 14mm 8mm; display: flex; flex-direction: column; }\n"
        ".page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6mm; }\n"
        ".page-header-left img { height: 18px; }\n"
        ".page-header-right { font-size: 7.5px; color: #8fa3b1; letter-spacing: 0.08em; text-transform: uppercase; }\n"
        ".section-title { font-family: 'Oswald', sans-serif; font-size: 22px; font-weight: 600; margin-bottom: 2.5mm; }\n"
        ".section-sub { font-size: 9px; color: #8fa3b1; line-height: 1.65; margin-bottom: 5mm; max-width: 160mm; }\n"
        ".kw-table { width: 100%; border-collapse: collapse; margin-bottom: 4mm; }\n"
        ".kw-table thead tr { background: rgba(255,255,255,0.04); }\n"
        ".kw-table th { font-size: 7.5px; font-weight: 600; letter-spacing: 0.1em; text-transform: uppercase;"
        " color: #8fa3b1; padding: 2.5mm 3.5mm; text-align: left; border-bottom: 1px solid rgba(255,255,255,0.07); }\n"
        ".kw-table td { font-size: 9.5px; padding: 2.5mm 3.5mm; border-bottom: 1px solid rgba(255,255,255,0.05); vertical-align: middle; }\n"
        ".kw-table tr:last-child td { border-bottom: none; }\n"
        ".kw-phrase { font-weight: 500; }\n"
        ".kw-vol { font-family: 'Oswald', sans-serif; font-size: 14px; font-weight: 600; color: " + primary + "; }\n"
        ".kw-vol.low { color: #8fa3b1; font-size: 10px; font-family: 'Inter', sans-serif; }\n"
        ".kw-cpc { font-size: 9px; color: #8fa3b1; }\n"
        ".pill { display: inline-block; padding: 1.5px 5.5px; border-radius: 20px; font-size: 7.5px;"
        " font-weight: 600; letter-spacing: 0.03em; text-transform: uppercase; }\n"
        ".pill-high   { background: rgba(220,60,60,0.18); color: #f08080; box-shadow: inset 0 0 0 1px rgba(220,60,60,0.3); }\n"
        ".pill-medium { background: rgba(230,160,40,0.18); color: #f0c060; box-shadow: inset 0 0 0 1px rgba(230,160,40,0.3); }\n"
        ".pill-low    { background: rgba(60,180,90,0.18);  color: #70d090; box-shadow: inset 0 0 0 1px rgba(60,180,90,0.3); }\n"
        ".trend-bar { display: flex; align-items: flex-end; gap: 1.5px; height: 18px; }\n"
        ".trend-bar span { width: 4px; border-radius: 1px 1px 0 0; background: " + primary + "; opacity: 0.5; }\n"
        ".trend-bar span.peak { opacity: 1; }\n"
        ".note-card { background: rgba(255,255,255,0.04); box-shadow: inset 0 0 0 1px rgba(255,255,255,0.07);"
        " border-radius: 6px; padding: 4mm 5mm; margin-bottom: 4mm; }\n"
        ".note-card-label { font-size: 7px; font-weight: 600; letter-spacing: 0.12em; text-transform: uppercase;"
        " color: " + primary + "; margin-bottom: 1.5mm; }\n"
        ".note-card p { font-size: 9.5px; line-height: 1.65; color: #8fa3b1; }\n"
        ".note-card p b { color: #e8edf2; font-weight: 600; }\n"
        ".strategy-grid { display: flex; gap: 5mm; margin-bottom: 5mm; }\n"
        ".strategy-card { flex: 1; background: rgba(255,255,255,0.04);"
        " box-shadow: inset 0 0 0 1px rgba(255,255,255,0.08); border-radius: 6px; padding: 5mm 6mm; }\n"
        ".strategy-card.primary-card { background: rgba(" + primary_rgb + ",0.10);"
        " box-shadow: inset 0 0 0 1px rgba(" + primary_rgb + ",0.28); }\n"
        ".strategy-num { font-family: 'Oswald', sans-serif; font-size: 30px; font-weight: 700;"
        " color: " + primary + "; opacity: 0.45; line-height: 1; margin-bottom: 2mm; }\n"
        ".strategy-title { font-family: 'Oswald', sans-serif; font-size: 14px; font-weight: 600;"
        " margin-bottom: 2mm; line-height: 1.25; }\n"
        ".strategy-body { font-size: 8.5px; line-height: 1.65; color: #8fa3b1; }\n"
        ".strategy-body b { color: #e8edf2; }\n"
        ".pnum { position: absolute; bottom: 6mm; right: 14mm; font-size: 7px; color: #8fa3b1; }\n"
    )

    return (
        "<!doctype html>\n<html><head>\n"
        "<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
        "<link rel=\"preconnect\" href=\"https://fonts.googleapis.com\">\n"
        "<link href=\"https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Oswald:wght@500;600;700&display=swap\" rel=\"stylesheet\">\n"
        "<style>" + css + "</style>\n"
        "</head><body>\n"
        + pages_html +
        "\n</body></html>"
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('spec')
    ap.add_argument('--out')
    ap.add_argument('--no-qa', action='store_true')
    a = ap.parse_args()

    with open(a.spec, encoding='utf-8') as f:
        spec = json.load(f)

    base = os.path.dirname(os.path.abspath(a.spec))
    client_name = spec.get('client', 'client')
    out = a.out or os.path.join(base, client_name + ' - keyword research.pdf')

    logo_abs = None
    logo_rel = spec.get('brand', {}).get('logo')
    if logo_rel:
        candidate = os.path.join(base, logo_rel)
        if os.path.exists(candidate):
            logo_abs = candidate

    html = build_html(spec, logo_abs)

    with tempfile.NamedTemporaryFile('w', suffix='.html', delete=False, encoding='utf-8') as f:
        f.write(html)
        tmp_html = f.name

    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch()
            pg = br.new_page()
            pg.goto('file://' + tmp_html, wait_until='networkidle')
            pg.pdf(path=out, format='A4', print_background=True, prefer_css_page_size=True)
            br.close()
    except Exception as e:
        print('ERROR: ' + str(e))
        sys.exit(1)
    finally:
        os.unlink(tmp_html)

    size_mb = os.path.getsize(out) / 1024 / 1024
    print('PDF: ' + out + ' (' + f'{size_mb:.1f}' + ' MB)')

    if not a.no_qa and sys.platform == 'darwin':
        qa_dir = os.path.join(os.path.dirname(out), 'qa')
        os.makedirs(qa_dir, exist_ok=True)
        with tempfile.NamedTemporaryFile('w', suffix='.swift', delete=False) as f:
            f.write(SWIFT_QA)
            sf = f.name
        r = subprocess.run(['swift', sf, out, qa_dir], capture_output=True, text=True)
        os.unlink(sf)
        if r.returncode == 0:
            print('QA: ' + r.stdout.strip() + ' -> ' + qa_dir + '/')
        else:
            print('QA render failed: ' + r.stderr[-300:])


if __name__ == '__main__':
    main()
