"""
report_html.py - shared layer of the monthly HTML reports (used by report_ecomm.py and report_leadgen.py).

One self-contained HTML file per month with a section menu, month picker, KPI tiles, charts and tables.
The design (CSS and behaviour) lives in assets/monthly_report/.

Data    clients/<slug>/reports/report_data/report_data_YYYY-MM.json  (monthly_report_data.py)
        clients/<slug>/reports/report_data/notes_YYYY-MM.json        (optional, written by you)
Config  optional "report" object in clients.json:
        labels            path to a JSON {"English text": "translation"} for the client's language
        color             brand colour "#rrggbb" (recolours the whole report)
        logo              path to an image shown in the menu
        agency            your name in the footer
        count             lead gen: "primary" (default) or "all" conversions
        exclude_actions   conversion action names that are not leads (lead gen)
        purchase_actions  conversion action names counted as orders (ecommerce; default: primary
                          actions of category PURCHASE)
Notes file (every key optional)
        {"updated": "05.11.2026", "headline": "...", "conclusions": [{"t": "", "x": ""}],
         "next_steps": [{"t": "", "x": ""}],
         "auction": [{"domain": "You", "is": 61, "is_prev": 55, "top": 70}],
         "store": {"revenue": 0, "orders": 0, "revenue_prev": 0, "orders_prev": 0},        (ecommerce)
         "other_spend": [{"name": "Meta Ads", "spend": 0, "spend_prev": 0}],                (ecommerce)
         "margin": 40}                                                                     (ecommerce)
"""
import argparse
import base64
import colorsys
import html
import json
import mimetypes
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).resolve().parent / "assets" / "monthly_report"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
DAYS = ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"]

ICONS = {
    "grid": "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
    "click": "M9 9l11 4-5 2-2 5zM5 3v3M3 5h3M11 4L9.5 6M4 11l2-1.5",
    "chart": "M4 20V10M10 20V4M16 20v-7M22 20H2",
    "globe": "M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18",
    "target": "M12 3a9 9 0 100 18 9 9 0 000-18zM12 8a4 4 0 100 8 4 4 0 000-8z",
    "clock": "M12 3a9 9 0 100 18 9 9 0 000-18zM12 7v5l4 2",
    "phone": "M8 2h8a2 2 0 012 2v16a2 2 0 01-2 2H8a2 2 0 01-2-2V4a2 2 0 012-2zM11 18h2",
    "key": "M15 3a6 6 0 11-4 10L4 20v-4l3-3h4a6 6 0 014-10zM16 8h.01",
    "eye": "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 100 6 3 3 0 000-6z",
    "doc": "M6 2h9l5 5v15H6zM14 2v6h6M9 13h8M9 17h8",
    "cur": "M12 2v20M17 6H9.5a3.5 3.5 0 000 7h5a3.5 3.5 0 010 7H6",
    "box": "M3 7l9-4 9 4v10l-9 4-9-4zM3 7l9 4 9-4M12 11v10",
    "form": "M5 3h14v18H5zM9 8h6M9 12h6M9 16h3",
    "cal": "M4 5h16v16H4zM4 10h16M8 3v4M16 3v4",
    "info": "M12 3a9 9 0 100 18 9 9 0 000-18zM12 11v6M12 7h.01",
    "arrow": "M5 12h14M13 6l6 6-6 6",
    "cl": "M15 6l-6 6 6 6",
    "cr": "M9 6l6 6-6 6",
}


def ic(name, size=20, sw=1.7):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="{sw}" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{ICONS[name]}"/></svg>')


class Report:
    """One month of one client: data, labels, formatting and HTML building blocks."""

    def __init__(self, client, month, months_available, data_dir, out_dir):
        self.client, self.month, self.available, self.out_dir = client, month, months_available, out_dir
        self.cfg = client.get("report") or {}
        self.used = set()
        self.data = json.loads((data_dir / f"report_data_{month}.json").read_text(encoding="utf-8"))
        notes = data_dir / f"notes_{month}.json"
        self.notes = json.loads(notes.read_text(encoding="utf-8")) if notes.exists() else {}
        labels = self.cfg.get("labels")
        self.labels = json.loads((ROOT / labels).read_text(encoding="utf-8")) if labels else {}
        self.currency = self.data.get("currency") or client.get("currency", "")
        keys = sorted(self.data["months"])
        self.history = keys
        self.cur = self.data["months"][month]
        self.prev_key = keys[-2] if len(keys) > 1 else month
        self.prev = self.data["months"][self.prev_key]
        self.period = self.data["periods"]["cur"]
        self.period_prev = self.data["periods"]["prev"]
        self.ga4 = self.data.get("ga4") or {}

    # ---- text and numbers ----
    def t(self, text, **kw):
        self.used.add(text)
        out = self.labels.get(text, text)
        return out.format(**kw) if kw else out

    def month_name(self, key, year=True):
        name = self.t(MONTHS[int(key[5:]) - 1])
        return f"{name} {key[:4]}" if year else name

    def n(self, v, dec=0):
        s = f"{v:,.{dec}f}"
        sep = self.labels.get("thousands_separator", ",")
        point = self.labels.get("decimal_point", ".")
        return s.replace(",", "\0").replace(".", point).replace("\0", sep)

    def num(self, v):
        """Counts: one decimal only when Google reports a fraction."""
        return self.n(v, 0 if abs(v - round(v)) < 0.05 else 1)

    def money(self, v, dec=0):
        return f"{self.n(v, dec)} {self.currency}".strip()

    def delta(self, cur, prev, inverse=False, neutral=False):
        if not prev:
            return ""
        p = (cur - prev) / prev * 100
        if abs(p) < 0.5:
            return f'<span class="dl eq">{self.t("no change")}</span>'
        cls = "eq" if neutral else ("up" if (p > 0) != inverse else "dn")
        size = ">999" if abs(p) > 999 else self.n(abs(p))
        return f'<span class="dl {cls}">{"+" if p > 0 else "-"}{size}%</span>'

    def vs(self, value, cur, prev, **kw):
        """'October: 1 234  +5%' line under a KPI."""
        return f'{self.month_name(self.prev_key, False)}: {value} {self.delta(cur, prev, **kw)}' if prev else ""

    # ---- blocks ----
    def desc(self, text):
        return f'<div class="desc r"><span class="desc-i">{ic("info", 18)}</span><p>{text}</p></div>'

    def banner(self, h1, p):
        return f'<div class="banner r"><div><h1>{h1}</h1><p>{p}</p></div></div>'

    def kpis(self, items):
        tones = ["l", "m", "k", "a"]
        return '<div class="hks r">' + "".join(
            f'<div class="hk {tones[i % 4]}"><span class="hk-i">{ic(icon, 18)}</span><div><small>{label}</small><b>{value}</b><em>{sub}</em></div></div>'
            for i, (icon, label, value, sub) in enumerate(items)) + "</div>"

    def card(self, title, body, sub="", right=""):
        s = f'<p class="cs">{sub}</p>' if sub else ""
        return f'<div class="card r"><div class="ch"><h3>{title}</h3><b>{right}</b></div>{s}{body}</div>'

    def bars(self, values, keys, fmt):
        mx = max(values) or 1
        cols = "".join(
            f'<div class="pl{" on" if i == len(values) - 1 else ""}"><b class="pv">{fmt(v)}</b>'
            f'<div class="pl-t"><i style="height:{max(v / mx * 100, 4):.0f}%"></i></div><span>{self.month_name(k, False)[:3]}</span></div>'
            for i, (v, k) in enumerate(zip(values, keys)))
        return f'<div class="pills">{cols}</div>'

    def toplist(self, rows):
        """rows: (name, number for the bar, value text, sub text)."""
        mx = max((r[1] for r in rows), default=0) or 1
        return '<div class="tl">' + "".join(
            f'<div class="tl-r" style="grid-template-columns:26px minmax(0,1fr) auto"><span class="tl-n">{i}</span><span class="tl-b"><b>{html.escape(str(name))}</b>'
            f'<span class="tl-t" style="display:block"><i style="width:{v / mx * 100:.0f}%"></i></span></span>'
            f'<span class="tl-v"><b>{text}</b><small>{sub}</small></span></div>'
            for i, (name, v, text, sub) in enumerate(rows, 1)) + "</div>"

    def table(self, head, rows, total=None):
        cols = f"grid-template-columns:minmax(0,2fr) repeat({len(head) - 1},minmax(0,1fr))"

        def line(cells, cls=""):
            # data-l carries the column name, shown next to each value on narrow screens
            tail = "".join(f'<span data-l="{html.escape(h)}"><span>{c}</span></span>' for h, c in zip(head[1:], cells[1:]))
            return f'<div class="rt-r {cls}" style="{cols}"><span>{cells[0]}</span>{tail}</div>'

        body = line(head, "rt-h") + "".join(line(r) for r in rows) + (line(total, "rt-t") if total else "")
        return f'<div class="rt">{body}</div>'

    def heatmap(self, grid):
        """grid[day][hour] = conversions."""
        mx = max((max(r) for r in grid), default=0) or 1
        cells = ['<span></span>'] + [f'<small style="text-align:center">{h if h % 3 == 0 else ""}</small>' for h in range(24)]
        for d, row in zip(DAYS, grid):
            cells.append(f'<small>{self.t(d.title())[:3]}</small>')
            cells += [f'<i title="{self.t(d.title())} {h:02d}:00 - {self.num(v)}" style="display:block;aspect-ratio:1;border-radius:4px;'
                      f'background:rgba(125,99,227,{0.08 + 0.92 * v / mx if v else 0.05:.2f})"></i>' for h, v in enumerate(row)]
        return ('<div style="display:grid;grid-template-columns:34px repeat(24,minmax(0,1fr));gap:2px;margin-top:12px;font-size:10px;'
                f'color:var(--mute);align-items:center">{"".join(cells)}</div>')

    def cards(self, items, icon="target"):
        return '<div class="ins">' + "".join(
            f'<div class="card r"><span class="in-i">{ic(icon, 18)}</span><div class="in"><h3>{html.escape(c["t"])}</h3><p>{html.escape(c["x"])}</p></div></div>'
            for c in items) + "</div>"

    # ---- views shared by both report types ----
    def hours_view(self, counts):
        grid = [[0.0] * 24 for _ in DAYS]
        for r in self.period["hours"]:
            if r["day"] in DAYS and counts(r):
                grid[DAYS.index(r["day"])][r["hour"]] += counts(r, value=True)
        total = sum(map(sum, grid))
        if total < 5:
            return None
        by_hour = [sum(row[h] for row in grid) for h in range(24)]
        start = max(range(24), key=lambda s: sum(by_hour[(s + i) % 24] for i in range(6)))
        share = sum(by_hour[(start + i) % 24] for i in range(6)) / total * 100
        best = DAYS[max(range(7), key=lambda i: sum(grid[i]))]
        return (self.banner(self.t("When people convert"), self.t("Day of week and hour of the conversions from ads."))
                + self.desc(self.t("The busiest 6 hours are {a}:00 to {b}:00, with {p}% of conversions. The strongest day is {d}.",
                                   a=f"{start:02d}", b=f"{(start + 6) % 24:02d}", p=self.n(share), d=self.t(best.title())))
                + self.card(self.t("Conversions by day and hour"), self.heatmap(grid), self.t("Darker means more conversions.")))

    def competition_view(self):
        rows = self.notes.get("auction")
        if not rows:
            return None
        items = [(r["domain"], r["is"], f'{self.n(r["is"])}%',
                  f'{self.month_name(self.prev_key, False)}: {self.n(r["is_prev"])}%' if r.get("is_prev") is not None else "")
                 for r in sorted(rows, key=lambda r: -r["is"])]
        return (self.banner(self.t("Competitors"), self.t("Who else appears in the same searches (Google Ads Auction Insights)."))
                + self.desc(self.t("Impression share: of all the searches where an ad could show, how often it did."))
                + self.card(self.t("Impression share"), self.toplist(items)))

    def next_view(self):
        steps = self.notes.get("next_steps")
        if not steps:
            return None
        return self.banner(self.t("What happens next"), self.t("The plan for the coming month.")) + self.cards(steps, "doc")

    # ---- page ----
    def filename(self, month):
        slug = self.client["slug"]
        return f"{slug}.html" if month == self.available[0] else f"{slug}-{month}.html"

    def logo(self):
        path = self.cfg.get("logo")
        if path and (ROOT / path).exists():
            mime = mimetypes.guess_type(path)[0] or "image/png"
            return f'<img src="data:{mime};base64,{base64.b64encode((ROOT / path).read_bytes()).decode()}" alt="" style="max-width:28px;max-height:28px">'
        return f'<b style="color:#121216">{html.escape(self.client["name"][:1])}</b>'

    def page(self, views):
        """views: list of (id, menu title, short title, icon, html or None). The first id must be 'overview'."""
        views = [v for v in views if v[4]]
        links = "".join(f'<a href="#{i}" data-view="{i}"><span class="ri">{ic(icon)}</span><span class="lb">{title}</span>'
                        f'<span class="lbs">{short}</span><span class="lbx">{short}</span><span class="lbz">{short}</span></a>'
                        for i, title, short, icon, _ in views)
        sections = ""
        for k, (vid, title, _, _, body) in enumerate(views):
            to, label = (views[0][0], self.t("Back to overview")) if k == len(views) - 1 else (views[k + 1][0], f'{self.t("Next")}: {views[k + 1][1]}')
            back = f'<button type="button" class="back" data-back>{ic("cl", 16, 2.2)} {self.t("Back")}</button>'
            nav = f'<div class="nx r">{back if k else ""}<a class="next" href="#{to}" data-go="{to}">{label} {ic("arrow", 16, 2)}</a></div>' if len(views) > 1 else ""
            sections += f'<section class="view" id="{vid}" aria-label="{title}"{"" if k == 0 else " hidden"}>{body}{nav}</section>'
        options = "".join(f'<option value="{self.filename(m)}"{" selected" if m == self.month else ""}>{self.month_name(m)}</option>' for m in self.available)
        picker = (f'<div class="mbar"><label class="mpick"><span class="mp-i">{ic("cal", 16)}</span><span class="mp-l">{self.t("Report month")}</span>'
                  f'<select id="mPick" aria-label="{self.t("Report month")}">{options}</select><span class="mp-c">{ic("cr", 14, 2.2)}</span></label></div>')
        foot = self.t("Data: Google Ads{ga}. {m}, compared with {p}.", ga=" and Google Analytics 4" if self.ga4 else "",
                      m=self.month_name(self.month), p=self.month_name(self.prev_key))
        if self.notes.get("updated"):
            foot += " " + self.t("Updated {d}.", d=self.notes["updated"])
        if self.cfg.get("agency"):
            foot += " " + html.escape(self.cfg["agency"])
        css = (ASSETS / "report.css").read_text(encoding="utf-8")
        js = (ASSETS / "report.js").read_text(encoding="utf-8")
        doc = (f'<!DOCTYPE html><html lang="{self.labels.get("lang", "en")}"><head><meta charset="UTF-8">'
               '<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex,nofollow">'
               f'<title>{html.escape(self.client["name"])} - {self.month_name(self.month)}</title>'
               '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">'
               f'<script>document.documentElement.className="js"</script><style>{css}</style></head><body><div class="app">'
               f'<nav class="rail" aria-label="{self.t("Report sections")}"><div class="logo">{self.logo()}</div><div class="rl">{links}</div></nav>'
               f'<main>{picker}{sections}<p class="foot">{foot}</p></main></div><script>{js}</script></body></html>')
        if self.cfg.get("color"):
            doc = recolor(doc, self.cfg["color"])
        if "\u2014" in doc:
            sys.exit("ERROR: long dash in report text - use a hyphen")
        out = self.out_dir / self.filename(self.month)
        out.write_text(doc, encoding="utf-8")
        print(f"saved {out} ({len(doc) // 1024} KB, {len(views)} sections)")


def recolor(doc, brand):
    """Move every violet shade of the default design to the brand hue, keeping its lightness."""
    def hls(hex6):
        return colorsys.rgb_to_hls(*(int(hex6[i:i + 2], 16) / 255 for i in (0, 2, 4)))

    hue, _, sat = hls(brand.lstrip("#"))

    def swap(m):
        h, light, s = hls(m.group(1))
        if not (0.68 <= h <= 0.77 and s > 0.25):
            return m.group(0)
        return "#" + "".join(f"{round(c * 255):02x}" for c in colorsys.hls_to_rgb(hue, light, min(s, sat)))

    doc = re.sub(r"#([0-9a-fA-F]{6})\b", swap, doc)
    r, g, b = (int(brand.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    return doc.replace("rgba(125,99,227,", f"rgba({r},{g},{b},")


def run(build, business_type, example_dir):
    """Command line shared by both report builders: build(report) returns the list of views."""
    ap = argparse.ArgumentParser(description=f"Monthly HTML report ({business_type})")
    ap.add_argument("slug", nargs="?", help="client slug in clients.json")
    ap.add_argument("months", nargs="*", help="YYYY-MM (default: every month that has data)")
    ap.add_argument("--example", action="store_true", help="build the fictional example, no account needed")
    ap.add_argument("--out", help="output folder (default: clients/<slug>/reports)")
    ap.add_argument("--labels-template", metavar="FILE",
                    help="also write every text the report uses to FILE, ready to translate")
    a = ap.parse_args()
    used = set()
    if a.example:
        ex = ASSETS / example_dir
        client = json.loads((ex / "client.json").read_text(encoding="utf-8"))
        data_dir, out_dir = ex, Path(a.out or ROOT / "monthly-report-example" / example_dir)
    else:
        if not a.slug:
            ap.error("give a client slug or --example")
        from client_registry import resolve
        client = resolve(a.slug)
        out_dir = Path(a.out) if a.out else ROOT / "clients" / client["slug"] / "reports"
        data_dir = ROOT / "clients" / client["slug"] / "reports" / "report_data"
    available = sorted((p.stem[-7:] for p in data_dir.glob("report_data_????-??.json")), reverse=True)
    if not available:
        sys.exit(f"No data in {data_dir}. Run: python3 scripts/monthly_report_data.py {client['slug']}")
    out_dir.mkdir(parents=True, exist_ok=True)
    for month in (a.months or available):
        r = Report(client, month, available, data_dir, out_dir)
        r.page(build(r))
        used |= r.used
    if a.labels_template:
        template = {"lang": "en", "thousands_separator": ",", "decimal_point": "."}
        template.update({text: text for text in sorted(used)})
        Path(a.labels_template).write_text(json.dumps(template, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"labels template: {a.labels_template} ({len(used)} texts)")
