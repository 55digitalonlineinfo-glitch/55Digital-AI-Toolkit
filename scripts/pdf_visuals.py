#!/usr/bin/env python3
"""
pdf_visuals.py - shared visual blocks for client PDFs: inline icons, platform logo tiles, score
gauges and bar charts.

Purpose
    Used by tracking_summary_pdf.py, work_summary_pdf.py, audit_report_pdf.py and
    campaign_summary_pdf.py. SVGs live in scripts/assets/icons/ (Simple Icons, CC0; Lucide, ISC),
    "logo-<name>.svg" for brands. Add your own there; nothing is downloaded at build time.
    Brand logos are trademarks of their owners: use them to name a platform, not as endorsement.

Usage
    from pdf_visuals import VISUAL_CSS, icon, tile, logos, bars, gauge, data_uri, num
    icon("mail"), tile("meta"), logos("googleads", "meta"), bars([(icon, label, pct)], top=100),
    gauge(score_out_of_10, accent_hex, of="of 10").
"""
import base64, mimetypes, os, re

ICONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icons")

BRAND = {"googlechrome": ("#4285F4", "Chrome"), "googleads": ("#4285F4", "Google Ads"), "meta": ("#0866FF", "Meta"), "googleanalytics": ("#E37400", "Analytics"),
         "googletagmanager": ("#246FDB", "Tag Manager"), "google": ("#4285F4", "Google"), "brave": ("#FB542B", "Brave"),
         "safari": ("#006CFF", "Safari"), "torbrowser": ("#7D4698", "Tor"), "ublockorigin": ("#800000", "uBlock"),
         "adblock": ("#F40D12", "AdBlock"),

         "youtube": ("#FF0000", "YouTube"), "wordpress": ("#21759B", "WordPress"), "woocommerce": ("#96588A", "WooCommerce")}

VISUAL_CSS = """
.ic{width:5mm;height:5mm;flex:none}
.tile{flex:none;display:inline-flex;align-items:center;justify-content:center;width:10mm;height:10mm;border-radius:3mm;background:#fff;vertical-align:middle}
.tile .ic{width:6mm;height:6mm}
.tile.sm{width:7mm;height:7mm;border-radius:2mm}.tile.sm .ic{width:4.4mm;height:4.4mm}
.badge{flex:none;display:inline-flex;align-items:center;justify-content:center;width:10mm;height:10mm;border-radius:50%;background:rgba(__PRGB__,.18);border:1px solid rgba(__PRGB__,.55);color:var(--p)}
.badge.solid{background:var(--p);color:__DARK__}
.logos{display:flex;gap:3mm;flex-wrap:wrap}
.lchip{display:flex;align-items:center;gap:2.5mm;padding:2mm 4mm 2mm 2mm;border-radius:4mm;border:1px solid var(--line);background:rgba(255,255,255,.06);font-size:9pt;font-weight:600}
.bars{padding:5mm;display:flex;flex-direction:column;gap:2.8mm}
.brow{display:flex;align-items:center;gap:3mm;font-size:9pt}
.brow .nm{width:48mm;display:flex;align-items:center;gap:2mm}
.brow .nm .ic{color:var(--p)}
.track{flex:1;height:4.2mm;border-radius:2.1mm;background:rgba(255,255,255,.07);overflow:hidden}
.track i{display:block;height:100%;border-radius:2.1mm;background:var(--p)}
.brow b{width:15mm;text-align:right;font-variant-numeric:tabular-nums}
.gauge{padding:4mm;display:flex;flex-direction:column;align-items:center;gap:1.5mm;text-align:center}
.gauge svg{width:32mm;height:32mm}
.gauge b{font-size:9.5pt}.gauge span{font-size:8.5pt;color:var(--muted)}
"""


def data_uri(path):
    mime = mimetypes.guess_type(path)[0] or ("image/webp" if path.endswith(".webp") else "image/png")
    return f"data:{mime};base64," + base64.b64encode(open(path, "rb").read()).decode()


def icon(name, logo=False, cls=""):
    """Inline SVG, so icons take the brand colour and need no network."""
    s = open(os.path.join(ICONS, ("logo-" if logo else "") + name + ".svg"), encoding="utf-8").read()
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S).strip()
    head, rest = s.split(">", 1)
    head = re.sub(r'\s(width|height|class)="[^"]*"', "", head)
    attrs = f' class="ic {cls}"' + (' fill="currentColor"' if logo else "")
    return head.replace("<svg", "<svg" + attrs, 1) + ">" + rest


def tile(name, small=False):
    return f'<span class="tile{" sm" if small else ""}" style="color:{BRAND[name][0]}">{icon(name, logo=True)}</span>'


def logos(*names):
    return '<div class="logos">' + "".join(f'<span class="lchip">{tile(n, True)}{BRAND[n][1]}</span>' for n in names) + "</div>"


def num(v):
    """One decimal, English decimal point: 6.1"""
    return f"{v:.1f}"


def gauge(score, accent, of="of 10"):
    c = 2 * 3.14159 * 42
    return (f'<svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="42" fill="none" stroke="rgba(255,255,255,.09)" stroke-width="10"/>'
            f'<circle cx="50" cy="50" r="42" fill="none" stroke="{accent}" stroke-width="10" stroke-linecap="round" '
            f'stroke-dasharray="{c * score / 10:.1f} {c:.1f}" transform="rotate(-90 50 50)"/>'
            f'<text x="50" y="53" text-anchor="middle" fill="#fff" font-family="Oswald" font-size="28" font-weight="600">{num(score)}</text>'
            f'<text x="50" y="70" text-anchor="middle" fill="#a7abb8" font-family="Inter Tight" font-size="12.5">{of}</text></svg>')


def bars(rows, top=100):
    return "".join(f'<div class="brow"><span class="nm">{icon(i)}{n}</span><span class="track"><i style="width:{max(v / top * 100, 1.2):.1f}%"></i></span>'
                   f'<b>{num(v)}%</b></div>' for i, n, v in rows)
