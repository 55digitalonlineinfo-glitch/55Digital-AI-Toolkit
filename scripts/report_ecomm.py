#!/usr/bin/env python3
"""
report_ecomm.py - monthly HTML report for an online shop.

Sections (each appears only when the month has data for it): Overview, Google Ads, Channels and MER,
Products (GA4), Funnel (GA4), Hours, Devices, Keywords, Competitors, Next steps, Profit calculator.

Counting: orders and revenue from ads are the primary conversions of category PURCHASE, so a
server-side or GA4 copy of the same purchase is not counted twice. To choose the actions yourself set
"report": {"purchase_actions": [...]} in clients.json. Shop totals (all sources) come from the
optional notes file; without it the report shows the advertising numbers only.

Usage
    python3 scripts/monthly_report_data.py <slug> --month YYYY-MM
    python3 scripts/report_ecomm.py <slug> [YYYY-MM ...]
    python3 scripts/report_ecomm.py --example              (fictional data)
Output: clients/<slug>/reports/<slug>.html (latest month) and <slug>-YYYY-MM.html
"""
import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from report_html import run  # noqa: E402

STEPS = {"session_start": "Visited the site", "view_item": "Viewed a product", "add_to_cart": "Added to cart",
         "begin_checkout": "Started checkout", "purchase": "Bought"}


def build(r):
    t = r.t
    chosen = set(r.cfg.get("purchase_actions") or [])

    def bought(actions):
        """(orders, revenue) from a list of conversion actions."""
        if chosen:
            hit = [a for a in actions if a["name"] in chosen]
            return sum(a["all"] for a in hit), sum(a.get("all_value", 0) for a in hit)
        hit = [a for a in actions if a["category"] == "PURCHASE"]
        return sum(a["conv"] for a in hit), sum(a.get("value", 0) for a in hit)

    div = lambda a, b: a / b if b else 0
    pct = lambda v: f"{r.n(v * 100)}%"
    cur, prev = r.cur, r.prev
    orders, revenue = bought(cur["actions"])
    orders_p, revenue_p = bought(prev["actions"])
    keys = r.history
    history = [bought(r.data["months"][k]["actions"]) for k in keys]
    roas, roas_p = div(revenue, cur["cost"]), div(revenue_p, prev["cost"])
    store = r.notes.get("store") or {}
    other = r.notes.get("other_spend") or []
    spend = cur["cost"] + sum(o.get("spend", 0) for o in other)
    spend_p = prev["cost"] + sum(o.get("spend_prev", 0) for o in other)

    # overview
    if store:
        rev, rev_p = store["revenue"], store.get("revenue_prev", 0)
        cnt, cnt_p = store.get("orders", 0), store.get("orders_prev", 0)
        mer, mer_p = div(rev, spend), div(rev_p, spend_p)
        kpis = [("cur", t("Shop revenue"), r.money(rev), r.vs(r.money(rev_p), rev, rev_p)),
                ("chart", t("MER (shop revenue / all ad spend)"), pct(mer), r.vs(pct(mer_p), mer, mer_p)),
                ("target", t("All ad spend"), r.money(spend), r.vs(r.money(spend_p), spend, spend_p, neutral=True)),
                ("box", t("Shop orders"), r.num(cnt), r.vs(r.num(cnt_p), cnt, cnt_p))]
        headline = t("{m}: revenue {v}", m=r.month_name(r.month), v=r.money(rev))
        note = t("Shop revenue is every order from every source. Ad results below are only the orders Google Ads attributes to its ads.")
    else:
        kpis = [("cur", t("Revenue from Google Ads"), r.money(revenue), r.vs(r.money(revenue_p), revenue, revenue_p)),
                ("chart", t("ROAS (revenue / spend)"), pct(roas), r.vs(pct(roas_p), roas, roas_p)),
                ("target", t("Ad spend"), r.money(cur["cost"]), r.vs(r.money(prev["cost"]), cur["cost"], prev["cost"], neutral=True)),
                ("box", t("Orders from ads"), r.num(orders), r.vs(r.num(orders_p), orders, orders_p))]
        headline = t("{m}: {v} from Google Ads", m=r.month_name(r.month), v=r.money(revenue))
        note = t("These are the orders Google Ads attributes to its ads, not all shop sales.")
    overview = (r.banner(r.notes.get("headline") or headline, html.escape(r.client["name"]))
                + r.desc(note) + r.kpis(kpis)
                + '<div class="row2">' + r.card(t("Revenue from ads by month"), r.bars([h[1] / 1000 for h in history], keys, lambda v: r.n(v, 1)), t("thousands, {c}", c=r.currency))
                + r.card(t("ROAS by month"), r.bars([div(h[1], r.data["months"][k]["cost"]) * 100 for h, k in zip(history, keys)], keys, lambda v: f"{r.n(v)}%")) + "</div>"
                + (f'<div class="ch sth2"><h2>{t("Main conclusions")}</h2></div>' + r.cards(r.notes["conclusions"]) if r.notes.get("conclusions") else ""))

    # Google Ads campaigns
    camps = r.period["campaigns"]
    prev_camp = {c["name"]: c for c in r.period_prev["campaigns"]}
    ads = None
    if camps:
        rows = []
        for c in camps:
            o, v = bought(c["actions"])
            p = prev_camp.get(c["name"])
            rows.append([html.escape(c["name"]), r.money(c["cost"]), r.num(o),
                         r.money(v) + (" " + r.delta(v, bought(p["actions"])[1]) if p else ""), pct(div(v, c["cost"]))])
        aov, aov_p = div(revenue, orders), div(revenue_p, orders_p)
        search = [c for c in camps if c["type"] == "SEARCH" and c.get("is")]
        shares = r.table([t("Search campaign"), t("Impression share"), t("Lost to budget"), t("Lost to rank")],
                         [[html.escape(c["name"]), pct(c["is"]), pct(c["lost_budget"]), pct(c["lost_rank"])] for c in search])
        ads = (r.banner("Google Ads", t("What each campaign cost and what it sold."))
               + r.kpis([("cur", t("Average order"), r.money(aov), r.vs(r.money(aov_p), aov, aov_p)),
                         ("target", t("Cost per order"), r.money(div(cur["cost"], orders), 2),
                          r.vs(r.money(div(prev["cost"], orders_p), 2), div(cur["cost"], orders), div(prev["cost"], orders_p), inverse=True)),
                         ("click", t("Clicks"), r.n(cur["clicks"]), r.vs(r.n(prev["clicks"]), cur["clicks"], prev["clicks"])),
                         ("chart", t("Conversion rate"), f'{r.n(div(orders, cur["clicks"]) * 100, 2)}%', "")])
               + r.card(t("Results by campaign"), r.table([t("Campaign"), t("Spend"), t("Orders"), t("Revenue"), "ROAS"], rows,
                                                         [t("Total"), r.money(cur["cost"]), r.num(orders), r.money(revenue), pct(roas)]))
               + (r.card(t("Visibility in search"), shares, t("Share of possible searches where the ad showed.")) if search else ""))

    # channels and MER
    channels = None
    g = r.ga4.get("cur", {})
    if g.get("channels") or other:
        body = r.banner(t("Channels"), t("Where visitors and sales come from."))
        if g.get("channels"):
            before = {c["channel"]: c for c in r.ga4.get("prev", {}).get("channels", [])}
            total = sum(c["revenue"] for c in g["channels"]) or 1
            body += r.desc(t("From Google Analytics 4, which attributes sales differently from the ad platforms and usually sees less than the shop."))
            body += r.card(t("Channels"), r.table(
                [t("Channel"), t("Visits"), t("Orders"), t("Revenue"), t("Share")],
                [[t(c["channel"]), r.n(c["sessions"]), r.num(c["purchases"]),
                  r.money(c["revenue"]) + " " + r.delta(c["revenue"], before.get(c["channel"], {}).get("revenue", 0)),
                  pct(c["revenue"] / total)] for c in g["channels"][:10]]))
        if other:
            body += r.card(t("Ad spend by platform"), r.table(
                [t("Platform"), t("Spend"), t("Previous month")],
                [["Google Ads", r.money(cur["cost"]), r.money(prev["cost"])]]
                + [[html.escape(o["name"]), r.money(o.get("spend", 0)), r.money(o.get("spend_prev", 0))] for o in other],
                [t("Total"), r.money(spend), r.money(spend_p)]))
        channels = body

    # products
    products = None
    if g.get("products"):
        items = [(p["name"], p["revenue"], r.money(p["revenue"]), t("{n} sold", n=r.num(p["qty"]))) for p in g["products"][:10]]
        products = (r.banner(t("Best sellers"), t("The products that brought the most revenue (all traffic, Google Analytics 4)."))
                    + r.card(t("Top products"), r.toplist(items)))

    # funnel
    funnel = None
    steps = [s for s in g.get("funnel", []) if s["users"]]
    if len(steps) > 2:
        top = steps[0]["users"]
        rows = ""
        for i, s in enumerate(steps):
            nxt = t("{p} went on to the next step", p=f'{r.n(div(steps[i + 1]["users"], s["users"]) * 100, 1)}%') if i < len(steps) - 1 else t("final step")
            rows += (f'<div><div style="display:flex;align-items:center;gap:10px"><span class="tl-n">{i + 1}</span><b>{t(STEPS.get(s["step"], s["step"]))}</b>'
                     f'<span style="margin-left:auto;font-weight:700">{r.n(s["users"])}</span></div>'
                     f'<div style="height:14px;border-radius:99px;background:#f0f0f4;margin:7px 0 4px 36px;overflow:hidden">'
                     f'<i style="display:block;height:100%;border-radius:99px;background:#7d63e3;width:{max(s["users"] / top * 100, 2):.0f}%"></i></div>'
                     f'<small style="display:block;margin-left:36px;color:var(--mute)">{nxt}</small></div>')
        funnel = (r.banner(t("Purchase funnel"), t("How many people reached each step (Google Analytics 4)."))
                  + r.card(t("Steps to purchase"), f'<div style="display:grid;gap:12px;margin-top:14px">{rows}</div>'))

    def counts(row, value=False):
        if chosen:
            return row["all"] if row["name"] in chosen else 0.0
        return row["conv"] if row["category"] == "PURCHASE" else 0.0

    # devices
    devices = None
    if r.period["devices"]:
        names = {"MOBILE": t("Phone"), "DESKTOP": t("Computer"), "TABLET": t("Tablet"), "CONNECTED_TV": t("TV")}
        rows = []
        for key, d in sorted(r.period["devices"].items(), key=lambda x: -x[1]["cost"]):
            o = sum(counts(a) for a in d["actions"])
            rows.append([names.get(key, key), r.money(d["cost"]), r.n(d["clicks"]), r.num(o), r.money(div(d["cost"], o), 2) if o else "-"])
        devices = (r.banner(t("Devices"), t("Where people saw the ads."))
                   + r.card(t("Results by device"), r.table([t("Device"), t("Spend"), t("Clicks"), t("Orders"), t("Cost per order")], rows)))

    keywords = None
    if r.period["keywords"]:
        kw = sorted(r.period["keywords"], key=lambda k: (-k["value"], -k["clicks"]))[:20]
        keywords = (r.banner(t("Keywords"), t("The search words that brought people."))
                    + r.desc(t("Keyword value counts primary conversions; Shopping and Performance Max have no keywords and are not listed."))
                    + r.card(t("Top keywords"), r.table([t("Keyword"), t("Clicks"), t("Spend"), t("Value")],
                                                        [[html.escape(k["kw"]), r.n(k["clicks"]), r.money(k["cost"]), r.money(k["value"])] for k in kw])))

    # profit calculator (only with a margin in the notes file, so nothing is assumed)
    profit = None
    margin = r.notes.get("margin")
    if margin is not None:
        base = store.get("revenue", revenue)
        cost = spend if store else cur["cost"]
        gross = base * margin / 100
        profit = (r.banner(t("Profit after ads"), t("What is left after product cost and advertising."))
                  + r.card(t("Calculation"), r.table([t("Item"), t("Amount")],
                           [[t("Revenue"), r.money(base)], [t("Gross profit at {p}% margin", p=r.n(margin)), r.money(gross)],
                            [t("Ad spend"), r.money(-cost)]], [t("Left after advertising"), r.money(gross - cost)]),
                           t("Agency fees, delivery and payment fees are not included.")))

    return [("overview", t("Overview"), t("Overview"), "grid", overview),
            ("google", "Google Ads", "Google", "click", ads),
            ("channels", t("Channels"), t("Channels"), "globe", channels),
            ("products", t("Products"), t("Products"), "box", products),
            ("funnel", t("Funnel"), t("Funnel"), "target", funnel),
            ("hours", t("Hours"), t("Hours"), "clock", r.hours_view(counts)),
            ("devices", t("Devices"), t("Devices"), "phone", devices),
            ("keywords", t("Keywords"), t("Words"), "key", keywords),
            ("competitors", t("Competitors"), t("Rivals"), "eye", r.competition_view()),
            ("next", t("Next steps"), t("Next"), "doc", r.next_view()),
            ("profit", t("Profit"), t("Profit"), "cur", profit)]


if __name__ == "__main__":
    run(build, "ecommerce", "example_ecomm")
