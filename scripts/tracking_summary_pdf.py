#!/usr/bin/env python3
"""
tracking_summary_pdf.py - client PDF that explains a server-side tracking setup in plain words.

Purpose
    10 to 13 dark A4 pages in the client's own colours and logo: what changed, why it matters,
    what Meta and Google Ads now receive, proof from a test order, match quality, next steps.
    All generic wording lives here. Every client fact (test order, match quality, open items)
    comes from the JSON spec, so nothing about any one shop is hardcoded.
    Page structure: .claude/commands/55-google-ads-server-side-tracking-audit.md, section 8.

Setup
    .venv/bin/python with playwright + chromium (`playwright install chromium`).
    QA page renders use macOS swift/PDFKit; on Windows/Linux the PDF still builds, QA is skipped.

Usage
    .venv/bin/python scripts/tracking_summary_pdf.py <spec.json>
    Start from scripts/assets/tracking_spec.example.json and replace EVERY value. Relative paths
    in the spec resolve against the spec's folder.
    Spec keys: shop, domain, server_domain, date, accent, glow2, bg, bg2, ink_dark, logo,
    cover_photo, out, done, meta_new, google_new, test, quality, medians, next_ours, next_yours,
    plan. Optional: test (omit when no test order was placed: the page is dropped), meta_note and
    google_note (footnote under "what ... receives"), quality.sub. Optional extra pages: sources {when, event, browser, server, image}, google_shot
    {image, value}, click_backup (true).
    Once a Custom Loader is live: custom_loader (true) turns page 3 into a step diagram, blockers_note
    replaces its footnote, blocker_table {sub, rows [[[logo, ...], name, without, with]], note} adds a
    page per blocker (cells may end with <span class="pill yes|part|no">...</span>), and powerups
    {sub, items [{icon, title, what, helps, example}], note} adds a page on the server extras.

Notes
    Report text is English. Never put a number in the spec that you did not read from the
    client's own accounts.
"""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import feed_report_pdf as base_pdf  # CSS, SWIFT_QA, hex_rgb: single source of the PDF-safe style
from pdf_visuals import VISUAL_CSS, bars, data_uri, gauge, icon, logos, num, tile  # noqa: E402

EXTRA_CSS = """
h1,h2,h3,.big{font-family:"Oswald",sans-serif;text-wrap:balance}
h1{font-size:32pt;line-height:1.18;letter-spacing:0;font-weight:600}
h2{font-size:21pt;line-height:1.22;letter-spacing:0;font-weight:600;margin-top:1mm}
h3{font-size:12pt;font-weight:600;line-height:1.3}
p{text-wrap:pretty}
.page{gap:4mm}
.head,.foot{font-size:8.5pt}
.logo{height:11mm}
.sub{font-size:10pt;margin-top:-1mm;max-width:165mm;line-height:1.5}
.cover{padding:0;gap:0}
.shot{height:95mm;width:100%;object-fit:cover;object-position:50% 35%;display:block}
.cv-in{padding:8mm 15mm 0;display:flex;flex-direction:column;gap:5mm}
.cv-in .logo{height:22mm;align-self:flex-start}
.cv-in .lead{font-size:12.5pt;max-width:165mm}
.bar-acc{width:28mm;height:2mm;border-radius:1mm;background:var(--p)}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:4mm}
.grid3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:3mm}
.card{padding:5mm;display:flex;flex-direction:column;gap:2.5mm}
.card p{font-size:9.5pt;line-height:1.45;color:#d6d8df}
.row{display:flex;gap:4mm;align-items:center}
.callout{padding:5mm 6mm;border:1px solid var(--p);border-radius:5mm;font-size:10.5pt;line-height:1.5;display:flex;gap:4mm;align-items:center;color:#fff}
.callout .ic{color:var(--p);width:7mm;height:7mm}
.flow{padding:4.5mm 5mm;display:flex;flex-direction:column;gap:3.5mm}
.tag{font:600 10pt "Oswald",sans-serif;letter-spacing:.06em;text-transform:uppercase}
.tag.old{color:#ff8d8d}.tag.new{color:#7ee2a0}
.lane{display:flex;align-items:center;gap:2.5mm}
.node{border:1px solid var(--line);background:rgba(255,255,255,.07);border-radius:3mm;padding:2.2mm 3mm;font-size:9pt;line-height:1.3;font-weight:600;display:flex;flex-direction:column;align-items:center;gap:1.2mm;min-width:24mm;text-align:center}
.node .ic{width:6mm;height:6mm}
.node .tiles{display:flex;gap:1.2mm}
.node .tiles .ic{width:4.4mm;height:4.4mm}
.node.own{background:var(--p);border-color:var(--p);color:__DARK__}
.ghost{visibility:hidden}
.link{flex:1;min-width:8mm;height:0;border-top:2px solid var(--muted);position:relative}
.link::after{content:"";position:absolute;right:-1px;top:-4.5px;border-left:7px solid var(--muted);border-top:3.5px solid transparent;border-bottom:3.5px solid transparent}
.link.cut{border-top:2px dashed #ff8d8d}.link.cut::after{display:none}
.link.ok{border-color:#7ee2a0}.link.ok::after{border-left-color:#7ee2a0}
.x{position:absolute;left:50%;top:-4mm;width:7mm;height:7mm;margin-left:-3.5mm;border-radius:50%;background:#c93c3c;color:#fff;display:flex;align-items:center;justify-content:center}
.x .ic{width:4.5mm;height:4.5mm}
.why{font-size:8.8pt;line-height:1.45;color:var(--muted)}
.tbl{padding:2mm 4mm}.tbl table{font-size:9pt}.tbl th{font-size:8.5pt}.tbl td{padding:2.2mm 1.5mm;line-height:1.4;vertical-align:middle}
.pill{display:inline-block;border-radius:99px;padding:.6mm 3mm;font-size:8.5pt;font-weight:700;white-space:nowrap;line-height:1.4}
.pill.part{background:rgba(255,176,32,.16);color:#ffc15a}.pill.no{background:rgba(255,99,99,.16);color:#ff9d9d}
.pill.yes{background:rgba(126,226,160,.16);color:#8feab0}
.did{display:flex;gap:4mm;padding:3.4mm 4mm;align-items:center}
.did .tx{flex:1}.did h3{font-size:11pt}.did p{font-size:9pt;line-height:1.4;color:#c9ccd5;margin-top:.5mm}
.hub{display:flex;flex-direction:column;align-items:center}
.hubtop{display:flex;align-items:center;gap:3mm;padding:2.5mm 6mm 2.5mm 3mm;border-radius:99px;background:var(--p);color:__DARK__;font:600 13pt "Oswald",sans-serif}
.stem{width:2px;height:4mm;background:var(--muted)}
.beam{width:66.6%;height:4mm;border:2px solid var(--muted);border-bottom:none;position:relative}
.beam::after{content:"";position:absolute;left:50%;top:0;width:2px;height:4mm;margin-left:-1px;background:var(--muted)}
.col{padding:4mm;display:flex;flex-direction:column;gap:2.4mm}
.col>.tag{color:var(--p);font-size:9.5pt}
.item{display:flex;align-items:center;gap:2.5mm;font-size:9pt;line-height:1.3}
.item>.ic{width:4.6mm;height:4.6mm;color:var(--p)}
.hash{font-size:8.5pt;color:var(--muted)}
.dot{display:inline-block;width:2mm;height:2mm;border-radius:50%;background:#7ab8ff;margin-left:1mm;vertical-align:middle}
.ic.lock{width:3.4mm;height:3.4mm;color:var(--muted);vertical-align:middle}
.reasons{display:flex;flex-direction:column;gap:2.2mm}
.reason{display:flex;gap:3.5mm;align-items:center;padding:2.4mm 4mm}
.reason .badge{width:8.5mm;height:8.5mm}
.reason b{display:block;font-size:9.5pt}.reason span.t{font-size:9pt;line-height:1.4;color:#c9ccd5}
.receipt{padding:5mm 6mm;display:flex;gap:5mm;align-items:center}
.receipt .kv{flex:1}.receipt .kv span{display:block;font-size:8.5pt;color:var(--muted)}.receipt .kv b{font:600 17pt "Oswald",sans-serif;font-variant-numeric:tabular-nums}
.checks{display:flex;flex-direction:column;gap:2.6mm;padding:4.5mm}
.ck{display:flex;gap:2.5mm;font-size:9pt;line-height:1.4;align-items:flex-start}
.ck .ic{width:4.6mm;height:4.6mm;color:#7ee2a0}.ck.wait .ic{color:#ffc15a}
.chain{display:flex;flex-direction:column}
.step2{display:flex;gap:4mm;align-items:center;padding:3.8mm 5mm}
.step2 p{font-size:9.5pt;line-height:1.45;color:#c9ccd5}
.down{width:2px;height:4mm;background:var(--p);margin-left:10mm}
.todo{display:flex;gap:3.5mm;align-items:center;padding:3mm 4mm;font-size:9.5pt;line-height:1.4}
.todo .badge{width:8.5mm;height:8.5mm}
.sec{display:flex;align-items:center;gap:3mm;margin-top:1mm}
"""


def build(spec, base):
    rel = lambda p: p if os.path.isabs(p) else os.path.join(base, p)
    logo, photo = data_uri(rel(spec["logo"])), data_uri(rel(spec["cover_photo"]))
    shop, dom, srv, a = spec["shop"], spec["domain"], spec["server_domain"], spec["accent"]
    head = f'<div class="head"><img class="logo" src="{logo}" alt="{shop}"><span>Sales tracking on {dom}</span></div>'
    pages = []

    def page(body, cls=""):
        n = len(pages) + 1
        left = spec["date"] if cls else f'{dom} · {spec["date"]}'
        pages.append(f'<section class="page {cls}">{"" if cls else head}{body}<div class="foot"><span>{left}</span><span>{n}</span></div></section>')

    def card(ic, title, text):
        return f'<div class="glass card"><span class="badge">{icon(ic)}</span><h3>{title}</h3><p>{text}</p></div>'

    # diagram parts
    node = lambda body, c="": f'<span class="node {c}">{body}</span>'
    tiles = lambda *n: f'<span class="tiles">{"".join(tile(x, True) for x in n)}</span>'
    buyer, browser = node(icon("user") + "Buyer"), node(icon("monitor") + "Browser")
    ads = node(tiles("google", "meta") + "Google and Meta")
    all3 = node(tiles("googleads", "meta", "googleanalytics") + "Ads")
    own = node(icon("server") + srv, "own")
    ok = '<span class="link ok"></span>'
    second = f'<div class="lane">{node(icon("user") + "Buyer", "ghost")}<span class="link ghost"></span>{browser}{ok}{own}{ok}{all3}</div>'

    # 1 cover
    page(f"""<img class="shot" src="{photo}" alt="Product photo from {shop}">
<div class="cv-in"><img class="logo" src="{logo}" alt="{shop}"><div class="bar-acc"></div>
<h1>More accurate sales tracking on {dom}</h1>
<p class="lead">What we set up and what it does for your advertising</p>
{logos("googleads", "meta", "googleanalytics", "googletagmanager")}</div>""", "cover")

    # 2 in short
    page(f"""<h2>Your ads now receive data along two paths</h2>
<p class="sub">What changed for {shop}.</p>
<div class="glass flow"><span class="tag new">How it works now</span>
<div class="lane">{buyer}<span class="link"></span>{browser}<span class="link"></span>{ads}</div>{second}</div>
<div class="grid2">
{card("monitor", "Before there was one path", "Purchase data reached the ad platforms only from the buyer browser.")}
{card("server", "Now there are two paths", f"Data goes from the browser and through your own server <b>{srv}</b>.")}
{card("target", "More data to connect with ads", "Meta and Google receive more details to work out which ad brought the buyer.")}
{card("copy-check", "No double counting", "One purchase received along two paths should not be counted twice.")}
</div>
<div class="callout">{icon("shopping-cart")}<span>Nothing changed for the buyer: site, cart and checkout work the same way.</span></div>""")

    # 3 why it matters
    cut = f'<span class="link cut"><i class="x">{icon("x")}</i></span>'
    cl = spec.get("custom_loader")
    why_old = ("The blocker recognises a known address (googletagmanager.com, google-analytics.com) and stops the Tag Manager script or the request. You have the order, but the ad platform does not know about it." if cl
               else "The blocker recognises a known address and stops the request. You have the order, but the ad platform does not know about it.")
    why_new = (f"The Tag Manager script now loads from your domain {srv}, and the second path goes to the same domain: such requests are blocked less often. A blocker can still stop the browser hit to Google." if cl
               else "The second path goes to your own domain, and such requests are blocked less often.")
    note3 = spec.get("blockers_note") or ("We do not get past every block, we reduce losses: " +
             ("the Meta script still loads from Meta servers" if cl else "the GTM and Meta scripts still load from Google and Meta servers") +
             ", and a removed click ID cannot always be brought back.")
    # where the GTM script comes from (drawn only once a Custom Loader is live)
    gtm_browser = node(icon("monitor") + "Browser<br><small>gtm.js script</small>")
    gtm_google = node(tiles("googletagmanager") + "googletagmanager.com<br><small>Tag Manager script</small>")
    gtm_own = node(icon("server") + srv + "<br><small>Tag Manager script</small>", "own")
    ld_old = f'<div class="lane">{gtm_google}{cut}{gtm_browser}</div>' if cl else ""
    ld_new = f'<div class="lane">{gtm_own}{ok}{gtm_browser}</div>' if cl else ""
    rows = [(("adblock", "ublockorigin"), "Ad blockers", "Stop requests to known analytics and advertising addresses", "part", "Partly"),
            (("brave",), "Brave", "Blocks trackers and strips click IDs from links", "part", "Partly"),
            (("safari",), "Safari", "Shortens how long the browser remembers a visitor", "part", "Partly"),
            (("torbrowser",), "Tor", "Hides the person and blocks tracking", "no", "No")]
    trs = "".join(f'<tr><td style="white-space:nowrap">{" ".join(tile(x, True) for x in l)}</td><td><b>{n}</b></td><td>{t}</td>'
                  f'<td><span class="pill {c}">{v}</span></td></tr>' for l, n, t, c, v in rows)
    if cl and spec.get("blocker_table"):
        # step diagram; the per-blocker detail is on the next page, so the logo row and table are left out
        cap = lambda s: f'<p style="font:600 9.6pt Inter,sans-serif;color:#e9ecf2;margin:3mm 0 1.4mm">{s}</p>'
        pill = lambda c, s: f'<span class="pill {c}">{s}</span>'
        own_plain = node(icon("server") + srv, "own")
        gads = node(tiles("googleads") + "Google Ads")
        page(f"""<h2>Blockers hide some purchases from your ads</h2>
<p class="sub">The browser first loads the Tag Manager script, and only then can a purchase reach the ads. Everything depends on that first step.</p>
<div class="glass flow"><span class="tag old">Before: script from googletagmanager.com</span>
{cap("Step 1. The browser asks for the Tag Manager script")}
<div class="lane">{browser}{cut}{gtm_google}</div>
{cap("Step 2. The purchase")}
<p class="why">With a blocker that stops this address, the script never loads, so no tag runs: neither the browser purchase nor the server one. An ad blocker without a tracker list does not stop it.</p>
<p class="why">{pill("no", "The purchase does not reach the ads")}</p></div>
<div class="glass flow"><span class="tag new">After: script from {srv}</span>
{cap("Step 1. The browser asks for the Tag Manager script")}
<div class="lane">{browser}{ok}{gtm_own}</div>
{cap("Step 2a. Browser purchase, straight to Google: a blocker can still stop it")}
<div class="lane">{browser}{cut}{gads}</div>
{cap("Step 2b. Server purchase: the browser sends a hit to your domain, the server passes it on")}
<div class="lane">{browser}{ok}{own_plain}{ok}{all3}</div>
<p class="why">{pill("yes", "The purchase can still arrive through the server")}</p></div>
<p class="note">{note3}</p>""")
    else:
        # with a Custom Loader the two diagrams fill the page, so the generic blocker table is left out
        tbl = "" if cl else f'<div class="glass tbl"><table><thead><tr><th style="width:17%"></th><th style="width:25%">What gets in the way</th><th style="width:40%">What it does</th><th>Server helps</th></tr></thead><tbody>{trs}</tbody></table></div>'
        page(f"""<h2>Blockers hide some purchases from your ads</h2>
<p class="sub">Some browsers and extensions do not let requests reach Google and Meta, or remove the IDs that show which ad a person came from.</p>
{"" if cl else logos("adblock", "ublockorigin", "brave", "safari", "torbrowser")}
<div class="glass flow"><span class="tag old">Before</span>
{ld_old}<div class="lane">{buyer}<span class="link"></span>{browser}{cut}{ads}</div>
<p class="why">{why_old}</p></div>
<div class="glass flow"><span class="tag new">After</span>
{ld_new}<div class="lane">{buyer}<span class="link"></span>{browser}{cut}{ads}</div>{second}
<p class="why">{why_new}</p></div>
{tbl}
<p class="note">{note3}</p>""")

    if spec.get("blocker_table"):
        bt = spec["blocker_table"]
        brs = "".join(f'<tr><td style="white-space:nowrap">{" ".join(tile(x, True) for x in l)}</td><td><b>{n}</b></td><td>{w0}</td><td>{w1}</td></tr>'
                      for l, n, w0, w1 in bt["rows"])
        page(f"""<h2>What the Custom Loader changes for each blocker</h2>
<p class="sub">{bt["sub"]}</p>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:4mm">
<div class="glass flow" style="padding:3mm 4mm"><span class="tag old">Before</span><div class="lane" style="margin-top:2mm">{browser}{cut}{gtm_google}</div></div>
<div class="glass flow" style="padding:3mm 4mm"><span class="tag new">After</span><div class="lane" style="margin-top:2mm">{browser}{ok}{gtm_own}</div></div></div>
<div class="glass tbl"><table><thead><tr><th style="width:15%"></th><th style="width:17%">Blocker</th><th style="width:33%">Without Custom Loader</th><th>With Custom Loader</th></tr></thead><tbody>{brs}</tbody></table></div>
<p class="note">{bt["note"]}</p>""")

    # 4 what we did
    status = {"ok": '<span class="pill yes">Set up</span>', "wait": '<span class="pill part">Still checking</span>'}
    did = "".join(f'<div class="glass did"><span class="badge">{icon(i)}</span><div class="tx"><h3>{t}</h3><p>{x}</p></div>{status[s]}</div>'
                  for i, t, x, s in spec["done"])
    page(f"""<h2>What we did</h2><p class="sub">Each item: what was set up and why it is needed.</p>
{logos("googletagmanager", "googleanalytics", "googleads", "meta")}{did}""")

    if spec.get("powerups"):
        pu = spec["powerups"]
        pc = "".join('<div class="glass card" style="padding:4mm;gap:1.8mm"><div style="display:flex;align-items:center;gap:2.6mm">'
                     f'<span class="badge" style="width:8.5mm;height:8.5mm;flex:none">{icon(i["icon"])}</span><h3 style="margin:0;flex:1">{i["title"]}</h3>'
                     f'<span class="pill yes">Enabled</span></div><p>{i["what"]}</p><p><b>What it gives you:</b> {i["helps"]}</p>'
                     + (f'<p><b>Example:</b> {i["example"]}</p>' if i.get("example") else "") + '</div>' for i in pu["items"])
        page(f"""<h2>Extra server features</h2><p class="sub">{pu["sub"]}</p>
<div class="grid2">{pc}</div>
<p class="note">{pu["note"]}</p>""")

    # 5 and 6: what each platform receives
    def receives(title, sub, brand, hub, cols, reasons, new, foot_note):
        lock = icon("lock", cls="lock")
        dot = lambda k: '<i class="dot"></i>' if k in new else ""
        colhtml = "".join(
            f'<div class="glass col"><span class="tag">{name}</span>' + "".join(
                f'<div class="item">{icon(i)}<span>{t} {lock if h else ""}{dot(k)}</span></div>' for k, i, t, h in items) + "</div>"
            for name, items in cols)
        why = "".join(f'<div class="glass reason"><span class="badge">{icon(i)}</span><div><b>{t}</b><span class="t">{x}</span></div></div>'
                      for i, t, x in reasons)
        legend = f'<p class="hash">{lock} is sent encrypted (hashed)' + (
            ' &nbsp;·&nbsp; <i class="dot"></i> new, not yet checked with a test order' if new else "") + "</p>"
        page(f"""<h2>{title}</h2><p class="sub">{sub}</p>
<div class="hub"><span class="hubtop">{tile(brand)}{hub}</span><span class="stem"></span><span class="beam"></span></div>
<div class="grid3">{colhtml}</div>{legend}
<div class="sec"><h3>Why it matters</h3></div><div class="reasons">{why}</div>
<p class="note">{foot_note}</p>""")

    receives("What Meta receives about a purchase",
             "The more matches Meta finds, the more often it understands who bought among the people who saw the ad.",
             "meta", "One purchase → Meta",
             [("Who bought", [("email", "mail", "Email", 1), ("phone", "phone", "Phone", 1), ("name", "user", "First and last name", 1),
                             ("address", "map-pin", "City, postcode, country", 1), ("external_id", "fingerprint", "Visitor ID", 1)]),
              ("Device and ad", [("fbc", "mouse-pointer-click", "Ad click", 0), ("fbp", "cookie", "Browser ID", 0),
                                      ("ip", "globe", "IP-address", 0), ("ua", "smartphone", "Device and browser", 0)]),
              ("What was bought", [("value", "banknote", "Value and currency", 0), ("items", "package", "Products and quantity", 0),
                             ("order", "hash", "Order number", 0), ("event_id", "copy-check", "Event ID", 0)])],
             [("mail", "Email and phone", "Usually saved in the Facebook or Instagram account, so this is a strong link."),
              ("user", "Name and city", "Help recognise the person if the email is different."),
              ("mouse-pointer-click", "Ad click and browser ID", "Show which ad was clicked and whether it is the same browser."),
              ("package", "Value and products", "The algorithm sees which purchases are worth more."),
              ("copy-check", "Event ID and order number", "So that one purchase is not counted twice.")],
             spec.get("meta_new", []), spec.get("meta_note") or "Meta compares the hashed values with its own. Meta does not publish the weight of each parameter.")

    receives("What Google Ads receives about a purchase",
             "Google uses this data to connect a purchase with an ad click and to set bids better.",
             "googleads", "One purchase → Google Ads",
             [("Which ad", [("gclid", "mouse-pointer-click", "Click ID", 0), ("ua", "smartphone", "Device and browser", 0),
                                  ("ip", "globe", "IP-address", 0)]),
              ("Who bought", [("email", "mail", "Email", 1), ("phone", "phone", "Phone", 1), ("name", "user", "First and last name", 1),
                             ("address", "map-pin", "Address", 1)]),
              ("What was bought", [("value", "banknote", "Value and currency", 0), ("cart", "shopping-cart", "Products and prices", 0),
                             ("order", "hash", "Order number", 0), ("new_customer", "user-plus", "New customer or not", 0)])],
             [("mouse-pointer-click", "Click ID", "A direct link to the ad that was clicked."),
              ("mail", "Email, phone, name, address", "Help find the buyer in Google when the click ID is lost (enhanced conversions)."),
              ("banknote", "Value", "Bidding takes into account what a purchase is worth."),
              ("shopping-cart", "Products in the cart", "Shows sales of individual products."),
              ("user-plus", "New customer", "Shows how many new people the ads bring.")],
             spec.get("google_new", []), spec.get("google_note") or "Google uses the hashed contact data only to find a match with its own user.")

    # 7 test order (no test order in the spec = no page, the PDF never claims a test)
    if spec.get("test"):
        t = spec["test"]
        col = lambda brand, name, items: (f'<div class="glass checks"><div class="row">{tile(brand)}<h3>{name}</h3></div>' +
                                          "".join(f'<div class="ck">{icon("check")}<span>{x}</span></div>' for x in items) + "</div>")
        page(f"""<h2>Checked with a test order</h2>
    <p class="sub">We placed a real test order and followed what reached each system.</p>
    <div class="glass receipt"><span class="badge solid">{icon("receipt")}</span>
    <div class="kv"><span>Order</span><b>#{t["order"]}</b></div><div class="kv"><span>Value</span><b>{t["amount"]}</b></div>
    <div class="kv"><span>Product</span><b>{t["product"]}</b></div></div>
    <div class="glass flow"><span class="tag new">Path of the test order</span>
    <div class="lane">{node(icon("shopping-cart") + "Site")}{ok}{browser}{ok}{own}{ok}{all3}</div></div>
    <div class="grid2">{col("googleads", "Google Ads through the server", t["google"])}{col("meta", "Meta through the server", t["meta"])}</div>
    <p class="note">A test order is counted in reports like a normal purchase.</p>""")

    # 7b Meta receives events from both paths + 7c Google Ads (optional, real screenshots from the client's accounts)
    if spec.get("sources"):
        so = spec["sources"]
        kv = lambda ic, name, v: (f'<div class="glass receipt"><span class="badge solid">{icon(ic)}</span>'
                                  f'<div class="kv"><span>{name}</span><b>{v}</b></div></div>')
        shot = (f'<img src="{data_uri(rel(so["image"]))}" alt="Events Manager" style="width:104mm;border-radius:3mm;border:1px solid var(--line);display:block">'
                if so.get("image") else "")
        page(f"""<h2>Meta sees events from both paths</h2>
<p class="sub">This is how it looks in Meta Events Manager: events "{so["event"]}" over {so["when"]}.</p>
<div style="display:flex;gap:5mm;align-items:flex-start"><div>{shot}</div>
<div style="flex:1;display:flex;flex-direction:column;gap:3mm">
{kv("monitor", "From the browser (Pixel)", so["browser"])}{kv("server", "From the server (Conversions API through Google Tag Manager)", so["server"])}
{card("copy-check", "One purchase is not counted twice", "Both paths send the same event ID, and Meta merges them into one purchase.")}
{card("shield-check", "The server works", "Server events reach Meta separately from the browser, even if the browser did not let them through.")}
</div></div>
<div class="callout" style="margin-top:4mm">{icon("shield-check")}<span>Meta receives the purchase along two paths: from the browser and from your server.</span></div>
<p class="note">Screenshot from Meta for a one hour interval. Events in Events Manager are not tied to ads and can differ from conversions in ad reports.</p>""")
    if spec.get("google_shot"):
        g = spec["google_shot"]
        row = lambda ic, h, x: f'<div class="glass step2"><span class="badge">{icon(ic)}</span><div><h3>{h}</h3><p>{x}</p></div></div>'
        page(f"""<h2>Google Ads sees the purchase from both paths</h2>
<p class="sub">This is how it looks in Google Ads (Goals - Conversions): separate actions for browser and server.</p>
<div class="sec">{tile("googleads")}<h3>Conversion actions</h3></div>
<img src="{data_uri(rel(g["image"]))}" alt="Google Ads" style="width:100%;border-radius:3mm;border:1px solid var(--line);display:block">
<div style="display:flex;flex-direction:column;gap:3mm">
{row("server", "Server actions (ServerSide)", "A purchase sent through your server. Same value as in the browser action: " + g["value"] + ".")}
{row("monitor", "Browser actions", "A purchase sent from the browser. This is the one the ads are optimised for.")}
{row("copy-check", "No double counting", "Server actions are marked Secondary and are not part of the account goals, so a purchase counts once in optimisation.")}
{row("target", "Actions for different buyer types", "Separate actions for repeat buyers, first-click first purchase and first purchase by a returning visitor.")}
</div>
<p class="note">Screenshot from Google Ads, columns trimmed for readability. Awaiting conversions means there have been no purchases for this action yet.</p>""")

    # 7d Click ID backup (Click ID Restorer), optional: spec["click_backup"] = true
    if spec.get("click_backup"):
        code = lambda t: ('<span style="display:inline-block;margin:1.2mm 0 1mm;padding:1.2mm 2.4mm;border-radius:2mm;background:rgba(255,255,255,.09);'
                          f'border:1px solid var(--line);font-family:ui-monospace,Menlo,monospace;font-size:9pt;font-weight:600">{t}</span>')
        hl = lambda t: f'<span style="color:{a}">{t}</span>'
        cb = [("target", "1. A person clicks the ad", code(f"{dom}/?{hl('gclid=ABC123')}&{hl('cref=ABC123')}"),
               "Google adds two identical numbers: <b>gclid</b> - the main one, <b>cref</b> - its backup copy. ABC123 is an example click ID."),
              ("eye-off", "2. Safari private browsing removes the main one", code(f"{dom}/?{hl('cref=ABC123')}"),
               "The browser sees the name gclid, treats it as tracking and removes it. It does not know the name cref, so the backup stays."),
              ("shopping-cart", "3. The person buys and the event goes to the server", code(f"{srv}  ←  ?{hl('cref=ABC123')}"),
               "The purchase reaches your server with only the backup. Without the next step Google would not know this was an ad click."),
              ("server", "4. The server renames cref back to gclid", code(f"cref=ABC123  →  {hl('gclid=ABC123')}"),
               "The number is the same, only the name is standard again. Google recognises it and attaches the purchase to your ad.")]
        cbs = '<div class="down"></div>'.join(
            f'<div class="glass step2"><span class="badge">{icon(i)}</span><div><h3>{h}</h3><p>{c}</p><p>{x}</p></div></div>' for i, h, c, x in cb)
        page(f"""<h2>How it works in practice</h2>
<p class="sub">Example: a person with an iPhone opens the site in Safari private browsing after clicking an ad.</p>
<div class="chain">{cbs}</div>
<div class="grid2">
{card("x", "Without the backup ID", "The purchase would show up with an unknown source. The ads would get no signal that the ad worked.")}
{card("shield-check", "With the backup ID", "The purchase is attached to its ad, and the Google algorithm learns from fuller data.")}
</div>
<div class="callout">{icon("shield-check")}<span>Result: the purchase is not lost, it is attached to its ad. Nothing changes for the buyer.</span></div>""")

    # 8 better tracking and sales
    chain = [("eye-off", "Fewer lost purchases", "The second path delivers some of the events the browser did not let through."),
             ("target", "A better link with your ads", "More parameters mean a better chance of finding which buyers saw an ad."),
             ("brain", "The algorithm learns better", "Google and Meta look for people similar to those who actually buy."),
             ("trending-up", "Decisions on more accurate numbers", "It is easier to see which campaigns bring sales and where to put the budget.")]
    steps = '<div class="down"></div>'.join(
        f'<div class="glass step2"><span class="badge">{icon(i)}</span><div><h3>{h}</h3><p>{x}</p></div></div>' for i, h, x in chain)
    page(f"""<h2>How this helps advertising and sales</h2>
<p class="sub">The setup itself does not sell anything. It gives the ad platforms better data, and they use it to decide who sees your ads.</p>
<div class="chain">{steps}</div>
<div class="glass bars"><div class="row">{tile("meta")}<h3>Additional actions reported by similar advertisers</h3></div>
{bars(spec["medians"], 40)}
<p class="why">Median from Meta data for advertisers who added server events (Conversions API) to the Pixel. These are actions Meta saw in reports, not new sales and not a promise for {shop}.</p></div>""")

    # 9 what we measure
    q = spec["quality"]
    gauges = "".join(f'<div class="glass gauge">{gauge(s, a)}<b>{n}</b><span>{e}</span></div>' for n, e, s in q["events"])
    metrics = [("Match score in Meta", "How well Meta recognises people. We will compare against these numbers."),
               ("Purchases: server and browser", "How many purchases each path sees in Google Ads."),
               ("Cost per purchase", "How much ad spend goes into one order.")]
    trs = "".join(f"<tr><td><b>{x}</b></td><td>{y}</td></tr>" for x, y in metrics)
    page(f"""<h2>What we measure</h2><p class="sub">{q.get("sub") or "This is the starting point: Meta numbers on " + q["date"] + ", the day of setup."}</p>
<div class="sec">{tile("meta")}<h3>Event Match Quality</h3></div>
<div class="grid3">{gauges}</div>
<div class="glass bars"><h3>Which data reaches Meta: {q["coverage_event"]}</h3>{bars(q["coverage"])}
<p class="why">{q["coverage_note"]}</p></div>
<div class="glass tbl"><table><thead><tr><th style="width:36%">What we compare</th><th>What it means</th></tr></thead><tbody>{trs}</tbody></table></div>""")

    # 10 next steps
    todo = lambda items: "".join(f'<div class="glass todo"><span class="badge">{icon(i)}</span><span>{x}</span></div>' for i, x in items)
    thousands = lambda v: f"{v:,}"
    pl = spec["plan"]
    free, paid, price = thousands(pl["free"]), thousands(pl["paid"]), pl["price"]
    prow = lambda ic, name, v: (f'<div class="brow"><span class="nm">{icon(ic)}{name}</span><span class="track"><i style="width:{max(v / pl["paid"] * 100, 1.2):.1f}%"></i></span>'
                                f'<b style="width:19mm">{thousands(v)}</b></div>')
    plan = (f'<div class="sec"><span class="badge solid">{icon("server")}</span><h3>Server and billing (Stape)</h3></div>'
            f'<div class="grid2">{card("check", "Free", f"Up to {free} events (requests) per month.")}'
            f'{card("wallet", "Paid plan " + pl["paid_name"], f"Up to {paid} events per month, {price} per month.")}</div>'
            f'<div class="glass bars"><h3>Your volume and limits, events per month</h3>'
            f'{prow("check", "Free limit", pl["free"])}{prow("trending-up", "Your last 30 days", pl["events"])}{prow("wallet", "Limit " + pl["paid_name"], pl["paid"])}</div>'
            f'<div class="callout">{icon("wallet")}<span>{pl["card_note"]}</span></div>')
    yours = f'<div class="sec"><span class="badge solid">{icon("user")}</span><h3>Needed from you</h3></div>{todo(spec["next_yours"])}' if spec.get("next_yours") else ""
    page(f"""<h2>Next steps</h2><p class="sub">What we do next and how the server is billed.</p>
<div class="sec"><span class="badge solid">{icon("wrench")}</span><h3>On our side</h3></div>{todo(spec["next_ours"])}
{yours}{plan}
{logos("googleads", "meta", "googleanalytics", "googletagmanager")}""")

    css = base_pdf.CSS + VISUAL_CSS + EXTRA_CSS
    for k, v in {"__PRGB__": base_pdf.hex_rgb(a), "__SRGB__": base_pdf.hex_rgb(spec["glow2"]), "__P__": a, "__PL__": a,
                 "__BG2__": spec["bg2"], "__BG__": spec["bg"], "__FONT__": "Inter Tight", "__DARK__": spec["ink_dark"]}.items():
        css = css.replace(k, v)
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{shop} - sales tracking</title>'
           '<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;500;600;700&family=Oswald:wght@500;600;700&display=swap" rel="stylesheet">'
           f'<style>{css}</style></head><body>{"".join(pages)}</body></html>')
    if "\u2014" in doc:
        sys.exit("ERROR: em dash in report text - use a hyphen (workspace rule)")
    return doc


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
