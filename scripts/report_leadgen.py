#!/usr/bin/env python3
"""
report_leadgen.py - monthly HTML report for a lead generation client.

Sections (each appears only when the month has data for it): Overview, Leads by type, Campaigns,
Keywords, Hours, Devices, Traffic sources (GA4), Competitors, Next steps.

Counting (optional "report" keys in clients.json)
    count            "primary" (default): the conversions your account treats as primary, so the same
                     click recorded by both Google Ads and GA4 is normally counted once.
                     "all": every conversion action. Use it when the primary set changed during the
                     months you compare, and leave out page views and duplicates with exclude_actions.
    exclude_actions  action names that are not leads

Usage
    python3 scripts/monthly_report_data.py <slug> --month YYYY-MM
    python3 scripts/report_leadgen.py <slug> [YYYY-MM ...]
    python3 scripts/report_leadgen.py --example            (fictional data)
Output: clients/<slug>/reports/<slug>.html (latest month) and <slug>-YYYY-MM.html
"""
import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from report_html import run  # noqa: E402


def build(r):
    t = r.t
    excluded = set(r.cfg.get("exclude_actions") or [])
    field = "all" if r.cfg.get("count") == "all" else "conv"
    leads = lambda actions: sum(a[field] for a in actions if a["name"] not in excluded)
    cpl = lambda cost, n: cost / n if n else 0
    cur, prev = r.cur, r.prev
    n_cur, n_prev = leads(cur["actions"]), leads(prev["actions"])
    keys = r.history
    series = [leads(r.data["months"][k]["actions"]) for k in keys]
    camps = r.period["campaigns"]
    prev_camp = {c["name"]: c for c in r.period_prev["campaigns"]}

    # overview
    kpis = r.kpis([
        ("target", t("Leads"), r.num(n_cur), r.vs(r.num(n_prev), n_cur, n_prev)),
        ("cur", t("Cost per lead"), r.money(cpl(cur["cost"], n_cur), 2),
         r.vs(r.money(cpl(prev["cost"], n_prev), 2), cpl(cur["cost"], n_cur), cpl(prev["cost"], n_prev), inverse=True)),
        ("chart", t("Ad spend"), r.money(cur["cost"]), r.vs(r.money(prev["cost"]), cur["cost"], prev["cost"], neutral=True)),
        ("click", t("Clicks"), r.n(cur["clicks"]), r.vs(r.n(prev["clicks"]), cur["clicks"], prev["clicks"])),
    ])
    rate = cur["clicks"] and n_cur / cur["clicks"] * 100
    cost_series = [cpl(r.data["months"][k]["cost"], v) for k, v in zip(keys, series)]
    overview = (r.banner(r.notes.get("headline") or t("{m}: {n} leads", m=r.month_name(r.month), n=r.num(n_cur)),
                         html.escape(r.client["name"]))
                + r.desc(t("A lead is a call, form, message or other contact from an ad. {p}% of clicks ended in one.", p=r.n(rate, 1)))
                + kpis
                + '<div class="row2">' + r.card(t("Leads by month"), r.bars(series, keys, r.num))
                + r.card(t("Cost per lead by month"), r.bars(cost_series, keys, r.n), r.currency) + "</div>"
                + (f'<div class="ch sth2"><h2>{t("Main conclusions")}</h2></div>' + r.cards(r.notes["conclusions"]) if r.notes.get("conclusions") else ""))

    # leads by type
    def by_name(actions):
        out = {}
        for a in actions:
            if a["name"] not in excluded and a[field]:
                out[a["name"]] = out.get(a["name"], 0) + a[field]
        return out

    now, before = by_name(cur["actions"]), by_name(prev["actions"])
    types = None
    if now:
        items = [(t(name), v, r.num(v), f"{r.month_name(r.prev_key, False)}: {r.num(before.get(name, 0))}")
                 for name, v in sorted(now.items(), key=lambda x: -x[1])]
        types = (r.banner(t("How people got in touch"), t("Contact actions recorded from the ads."))
                 + r.card(t("Leads by type"), r.toplist(items), right=r.num(n_cur)))

    # campaigns
    rows = []
    for c in camps:
        n, p = leads(c["actions"]), prev_camp.get(c["name"])
        rows.append([html.escape(c["name"]), r.money(c["cost"]), r.n(c["clicks"]),
                     r.num(n) + (" " + r.delta(n, leads(p["actions"])) if p else ""), r.money(cpl(c["cost"], n), 2) if n else "-"])
    search = [c for c in camps if c["type"] == "SEARCH" and c.get("is")]
    shares = r.table([t("Search campaign"), t("Impression share"), t("Lost to budget"), t("Lost to rank")],
                     [[html.escape(c["name"]), f'{r.n(c["is"] * 100)}%', f'{r.n(c["lost_budget"] * 100)}%', f'{r.n(c["lost_rank"] * 100)}%'] for c in search])
    campaigns = None
    if rows:
        campaigns = (r.banner(t("Campaigns"), t("What each campaign cost and what it brought."))
                     + r.card(t("Results by campaign"), r.table([t("Campaign"), t("Spend"), t("Clicks"), t("Leads"), t("Cost per lead")], rows,
                                                               [t("Total"), r.money(cur["cost"]), r.n(cur["clicks"]), r.num(n_cur), r.money(cpl(cur["cost"], n_cur), 2)]))
                     + (r.card(t("Visibility in search"), shares, t("Share of possible searches where the ad showed.")) if search else ""))

    # keywords
    keywords = None
    if r.period["keywords"]:
        kw_field = "all_conv" if field == "all" else "conv"
        kw = sorted(r.period["keywords"], key=lambda k: (-k[kw_field], -k["clicks"]))[:20]
        keywords = (r.banner(t("Keywords"), t("The search words that brought people."))
                    + r.desc(t("Keyword conversions are counted per keyword by Google Ads and can differ from the lead totals."))
                    + r.card(t("Top keywords"), r.table([t("Keyword"), t("Clicks"), t("Conversions"), t("Spend")],
                                                        [[html.escape(k["kw"]), r.n(k["clicks"]), r.num(k[kw_field]), r.money(k["cost"])] for k in kw])))

    def counts(row, value=False):
        if row["name"] in excluded:
            return 0.0
        return row[field]

    # devices
    devices = None
    dev = r.period["devices"]
    if dev:
        names = {"MOBILE": t("Phone"), "DESKTOP": t("Computer"), "TABLET": t("Tablet"), "CONNECTED_TV": t("TV")}
        rows = []
        for key, d in sorted(dev.items(), key=lambda x: -x[1]["cost"]):
            n = leads(d["actions"])
            rows.append([names.get(key, key), r.money(d["cost"]), r.n(d["clicks"]), r.num(n), r.money(cpl(d["cost"], n), 2) if n else "-"])
        devices = (r.banner(t("Devices"), t("Where people saw the ads."))
                   + r.card(t("Results by device"), r.table([t("Device"), t("Spend"), t("Clicks"), t("Leads"), t("Cost per lead")], rows)))

    # GA4 traffic sources
    sources = None
    if r.ga4.get("cur", {}).get("channels"):
        before_ch = {c["channel"]: c for c in r.ga4.get("prev", {}).get("channels", [])}
        rows = [[t(c["channel"]), r.n(c["sessions"]) + " " + r.delta(c["sessions"], before_ch.get(c["channel"], {}).get("sessions", 0)),
                 r.num(c["key_events"])] for c in r.ga4["cur"]["channels"][:10]]
        sources = (r.banner(t("Traffic sources"), t("All website visitors, not only from ads (Google Analytics 4)."))
                   + r.desc(t("Google Analytics counts differently from Google Ads, so the two totals will not match."))
                   + r.card(t("Channels"), r.table([t("Channel"), t("Visits"), t("Key events")], rows)))

    return [("overview", t("Overview"), t("Overview"), "grid", overview),
            ("leads", t("Leads"), t("Leads"), "form", types),
            ("campaigns", t("Campaigns"), t("Ads"), "click", campaigns),
            ("keywords", t("Keywords"), t("Words"), "key", keywords),
            ("hours", t("Hours"), t("Hours"), "clock", r.hours_view(counts)),
            ("devices", t("Devices"), t("Devices"), "phone", devices),
            ("sources", t("Sources"), t("Sources"), "globe", sources),
            ("competitors", t("Competitors"), t("Rivals"), "eye", r.competition_view()),
            ("next", t("Next steps"), t("Next"), "doc", r.next_view())]


if __name__ == "__main__":
    run(build, "lead generation", "example_leadgen")
