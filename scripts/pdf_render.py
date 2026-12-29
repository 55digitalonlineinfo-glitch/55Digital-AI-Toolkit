"""
pdf_render.py - shared helpers for the small client PDF generators (theme, render, checks).

build a list of page bodies, then call document() and render(). The look (dark glass A4) and the
macOS page check come from feed_report_pdf.py, so every PDF of the toolkit looks the same.
"""
import html, os, subprocess, sys, tempfile

import feed_report_pdf as base_pdf

esc = lambda v: html.escape(str(v))


def img(base, rel, cls, alt=""):
    """<img> for a file given relative to the spec folder."""
    return f'<img class="{cls}" src="file://{os.path.abspath(os.path.join(base, rel))}" alt="{esc(alt)}">'


def document(pages, brand, title, lang="en", extra_css=""):
    primary = brand.get("primary", "#3E5CE7")
    second = brand.get("secondary", primary)
    font = brand.get("font", "Inter Tight")
    css = base_pdf.CSS
    for key, value in {"__PRGB__": base_pdf.hex_rgb(primary), "__SRGB__": base_pdf.hex_rgb(second), "__P__": primary,
                       "__PL__": brand.get("primary_light", primary), "__S__": second, "__BG2__": brand.get("bg2", "#1b1d27"),
                       "__BG__": brand.get("bg", "#111218"), "__FONT__": font, "__ONP__": brand.get("on_primary", "#fff")}.items():
        css = css.replace(key, value)
    css = base_pdf.apply_guidelines(css + extra_css)
    doc = (f'<!doctype html><html lang="{esc(lang)}"><head><meta charset="utf-8"><title>{esc(title)}</title>'
           f'<link href="https://fonts.googleapis.com/css2?family={font.replace(" ", "+")}:wght@400;500;600;700&display=swap" rel="stylesheet">'
           f'<style>{css}</style></head><body>{"".join(pages)}</body></html>')
    if "\u2014" in doc:
        sys.exit("ERROR: em dash in report text - use a hyphen")
    return doc


def render(doc, out, qa=True):
    """Write HTML next to the PDF, print it, warn about overflow and broken images."""
    out = os.path.abspath(out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    html_path = os.path.splitext(out)[0] + ".html"
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(doc)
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
    if not qa or sys.platform != "darwin":
        return
    qa_dir = os.path.join(os.path.dirname(out), "qa")
    os.makedirs(qa_dir, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".swift", delete=False) as f:
        f.write(base_pdf.SWIFT_QA)
    r = subprocess.run(["swift", f.name, out, qa_dir], capture_output=True, text=True)
    print(f"QA: {r.stdout.strip()} pages rendered to {qa_dir}" if r.returncode == 0 else "QA failed: " + r.stderr[-300:])
