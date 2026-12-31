#!/usr/bin/env python3
"""
55Digital AI Toolkit - Lead Drop Diagnosis
=============================================================
Purpose  : "Leads dropped - why?" Read-only funnel diagnosis for one client. Compares a CURRENT
           period with a BASELINE period and walks the funnel in a fixed order, always down to
           campaign / ad group / keyword level (an account total can hide one campaign that got
           better while the lead-driving one got worse):

             0  Delivery      campaign paused / budget capped / ads disapproved / keywords not serving / site down
             1  Definition    primary conversion actions unchanged between the two periods (a secondary action
                              demoted or removed makes "conversions" drop with no real change in leads)
             2  Decomposition leads = impressions x CTR x CVR  -> which factor moved
             3  Reach         impression share, abs. top IS, lost IS (budget / rank), bid strategy + change history
             4  CTR           vs own baseline, vs own 8-week history, vs the other lead-gen accounts of the workspace
             5  CPC / bids    CPC vs baseline, which CPC level produced the most leads (daily table)
             6  Own negatives converting search terms of the baseline that a CURRENT negative now blocks
                              (listed for a human decision - never "restore because it converted")
             7  Landing       final-URL changes, device split (CR per device), landing-page CR
             8  Weekday / YoY same weekday vs the typical weekday, same period last year, small-number noise

           Output = summary table first (Stage | Status | Fact | Reference | Verdict), then per-stage detail
           with the real campaigns, ad groups, keywords and dates. The conversion tracking itself is NOT
           questioned (you own the setup); only changes in WHICH actions are primary are reported.

           Read-only. Makes zero changes to the account.

Setup    : google-ads.yaml (repo root), clients.json (read through scripts/client_registry.py) (customer_id, campaign_ids,
           business_type, country, domain). Python: .venv/bin/python3.

Usage    : .venv/bin/python3 scripts/lead_drop_diagnosis.py <slug>
               [--days 7]                       current = last N complete days (ends yesterday), baseline = N days before
               [--from YYYY-MM-DD --to YYYY-MM-DD]            custom current period
               [--base-from YYYY-MM-DD --base-to YYYY-MM-DD]  custom baseline period
               [--no-peers]                     skip the cross-account CTR/CPC/CVR benchmark
               [--lead-def registry|primary]    what counts as a lead (default registry, see below)

Notes    : - LEAD DEFINITION : leads = all_conversions of the client's clients.json
             "conversion_actions" (calls + forms, same as the dashboard "Counted conversions"), because the
             Google Ads Conversions column also counts address / directions clicks, which are usually not
             real leads (shown as "extra signals"). Clients without "conversion_actions" fall back to
             metrics.conversions (primary). --lead-def primary forces the fallback.
           - The Google Ads primary figure and all_conversions stay in the funnel table for reference.
           - change_event only keeps the last 30 days (Google limit); older changes cannot be listed.
           - Search IS metrics are not summable, so campaign / ad group IS come from period-level queries.

Optional clients.json keys
           "conversion_actions": ["Call from ads", "Form submit"]   what counts as a lead
           "extra_conversion_actions": ["Directions"]                shown, not counted
           "campaign_ids": {"<customer_id>": [123]}                  limit to these campaigns
           "credentials_file": "google-ads.yaml"                     another credentials file
"""

import argparse
import re
import sys
import warnings
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from client_registry import CLIENTS, resolve  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
API_TIMEOUT_S = 90
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

# Thresholds (all relative to the baseline period)
DROP_PCT = 20.0          # a metric is "down" / "up" when it moves more than this
CTR_BELOW_PEER_PCT = 25.0  # own CTR this far under the peer median -> flagged
CPC_UP_PCT = 20.0
IS_DROP_PP = 8.0         # impression share points
LOST_RANK_FLAG_PCT = 20.0  # lost IS (rank or budget) on a campaign with leads at or above this is flagged
MIN_LEADS_FOR_SIGNIFICANCE = 12  # below this many baseline leads a +-30% swing is within normal noise
MIN_CLICKS_ROW = 5       # ignore rows with fewer clicks when ranking movers

OK, WARN, BAD, NA = "OK", "WATCH", "PROBLEM", "NO DATA"


# ------------------------------------------------------------------ helpers
def micros(v):
    return v / 1_000_000


def pct(new, old):
    return None if not old else (new - old) / old * 100


def fmt_pct(v, plus=True):
    return "n/a" if v is None else (f"{v:+.0f}%" if plus else f"{v:.0f}%")


def safe_div(a, b):
    return a / b if b else 0.0


def norm(t):
    return " ".join((t or "").casefold().split())


def table(rows, header):
    """Plain-text aligned table."""
    allr = [header] + [[str(c) for c in r] for r in rows]
    w = [max(len(r[i]) for r in allr) for i in range(len(header))]
    out = ["  " + "  ".join(c.ljust(w[i]) for i, c in enumerate(allr[0])), "  " + "  ".join("-" * x for x in w)]
    out += ["  " + "  ".join(c.ljust(w[i]) for i, c in enumerate(r)) for r in allr[1:]]
    return "\n".join(out)


class Agg:
    """Additive metrics for one period."""
    __slots__ = ("imps", "clicks", "cost", "conv", "allconv", "prim")

    def __init__(self):
        self.imps = self.clicks = self.cost = self.conv = self.allconv = self.prim = 0.0

    def add(self, m):
        self.imps += m.impressions
        self.clicks += m.clicks
        self.cost += micros(m.cost_micros)
        self.conv += m.conversions      # replaced by the lead definition (calls + forms) by apply_leads() when the registry lists it
        self.prim += m.conversions      # Google Ads "Conversions" column (primary actions), kept for reference
        self.allconv += m.all_conversions
        return self

    @property
    def ctr(self):
        return safe_div(self.clicks, self.imps) * 100

    @property
    def cpc(self):
        return safe_div(self.cost, self.clicks)

    @property
    def cvr(self):
        return safe_div(self.conv, self.clicks) * 100

    @property
    def cpl(self):
        return safe_div(self.cost, self.conv)


class Ctx:
    def __init__(self, slug, args):
        self.slug = slug
        self.meta = resolve(slug)
        self.cur_cur = self.meta.get("currency", "")
        try:  # clients.json may hold a non-IANA value such as "warsaw"; only "yesterday" depends on it
            tz = ZoneInfo(self.meta.get("timezone", "UTC"))
        except (KeyError, ValueError):
            print(f"WARNING: unknown timezone {self.meta.get('timezone')!r} in clients.json, using UTC (use e.g. Europe/Warsaw)")
            tz = ZoneInfo("UTC")
        yesterday = datetime.now(tz).date() - timedelta(days=1)
        if args.date_from and args.date_to:
            self.c_from, self.c_to = date.fromisoformat(args.date_from), date.fromisoformat(args.date_to)
        else:
            self.c_to = yesterday
            self.c_from = yesterday - timedelta(days=args.days - 1)
        n = (self.c_to - self.c_from).days + 1
        if args.base_from and args.base_to:
            self.b_from, self.b_to = date.fromisoformat(args.base_from), date.fromisoformat(args.base_to)
        else:
            self.b_to = self.c_from - timedelta(days=1)
            self.b_from = self.b_to - timedelta(days=n - 1)
        self.n_days = n
        self.lt_to = self.b_from - timedelta(days=1)          # long-term history = 8 weeks before the baseline
        self.lt_from = self.lt_to - timedelta(days=55)
        self.ga = None
        self.client = None
        self.today = datetime.now(tz).date()
        self.accounts = self._accounts()
        # Lead definition: the clients.json "conversion_actions" (calls + forms) when listed, else Google Ads primary conversions.
        self.lead_names = list(self.meta.get("conversion_actions", [])) if not args.lead_def == "primary" else []
        self.extra_names = list(self.meta.get("extra_conversion_actions", []))
        self.names = {}                                        # campaign id -> name
        self.out = []

    def _accounts(self):
        ids = self.meta.get("campaign_ids")
        if not ids:
            return [(self.meta["customer_id"], "")]
        return [(cid, f" AND campaign.id IN ({','.join(map(str, v))})") for cid, v in ids.items()]

    def connect(self):
        from google.ads.googleads.client import GoogleAdsClient
        self.client = GoogleAdsClient.load_from_storage(str(REPO / self.meta.get("credentials_file", "google-ads.yaml")))
        self.ga = self.client.get_service("GoogleAdsService")

    def q(self, gaql_template):
        """Run a GAQL template over every account. {F} = extra campaign filter (starts with ' AND ')."""
        for cid, only in self.accounts:
            qq = gaql_template.replace("{F}", only)
            sel = qq.split("FROM", 1)[0]
            if only and "campaign.id" not in sel:      # the API requires a filtered field to be selected (rows stay additive)
                qq = qq.replace("SELECT", "SELECT campaign.id,", 1)
            for r in self.ga.search(customer_id=cid, query=qq, timeout=API_TIMEOUT_S):
                yield r

    def lead_sum(self, select, frm, a, b, keyfn, extra="", names=None):
        """key -> all_conversions of the lead actions (names) for one period, one query. Replaces
        metrics.conversions because segments.conversion_action_name cannot be combined with clicks."""
        names = self.lead_names if names is None else names
        out = defaultdict(float)
        if not names:
            return out
        lst = ",".join("'" + n.replace("'", "\\'") + "'" for n in names)
        for r in self.q(f"""SELECT {select}, segments.conversion_action_name, metrics.all_conversions FROM {frm}
                           WHERE {between(a, b)} AND segments.conversion_action_name IN ({lst}){extra}{{F}}"""):
            out[keyfn(r)] += r.metrics.all_conversions
        return out

    def p(self, *lines):
        for ln in lines:
            self.out.append(ln)


def between(a, b):
    return f"segments.date BETWEEN '{a}' AND '{b}'"


# ------------------------------------------------------------------ data pulls
def pull_campaigns(ctx, a, b):
    """campaign id -> dict(agg, IS metrics) for one period, Search+others, ENABLED or with traffic."""
    rows = {}
    for r in ctx.q(f"""
        SELECT campaign.id, campaign.name, campaign.status, campaign.advertising_channel_type,
               campaign.bidding_strategy_type,
               metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions, metrics.all_conversions,
               metrics.search_impression_share, metrics.search_top_impression_share,
               metrics.search_absolute_top_impression_share,
               metrics.search_budget_lost_impression_share, metrics.search_rank_lost_impression_share
        FROM campaign WHERE {between(a, b)}{{F}}"""):
        c = r.campaign
        ctx.names[c.id] = c.name
        m = r.metrics
        d = rows.setdefault(c.id, {"name": c.name, "status": c.status.name, "type": c.advertising_channel_type.name,
                                   "bid": c.bidding_strategy_type.name, "agg": Agg()})
        d["agg"].add(m)
        d["is"] = m.search_impression_share
        d["top"] = m.search_top_impression_share
        d["abs"] = m.search_absolute_top_impression_share
        d["lost_b"] = m.search_budget_lost_impression_share
        d["lost_r"] = m.search_rank_lost_impression_share
    if ctx.lead_names:
        lead = ctx.lead_sum("campaign.id", "campaign", a, b, lambda r: r.campaign.id)
        for i, d in rows.items():
            d["agg"].conv = lead.get(i, 0.0)
    return rows


def pull_daily(ctx, a, b):
    """date -> dict(agg, weighted IS sums) at account (filtered) level, plus per-campaign daily conv."""
    days = defaultdict(lambda: {"agg": Agg(), "w": 0.0, "is": 0.0, "abs": 0.0, "lostb": 0.0, "lostr": 0.0})
    camp_day = defaultdict(lambda: defaultdict(float))
    for r in ctx.q(f"""
        SELECT segments.date, campaign.id, campaign.advertising_channel_type,
               metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions, metrics.all_conversions,
               metrics.search_impression_share, metrics.search_absolute_top_impression_share,
               metrics.search_budget_lost_impression_share, metrics.search_rank_lost_impression_share
        FROM campaign WHERE {between(a, b)}{{F}}"""):
        m = r.metrics
        d = days[r.segments.date]
        d["agg"].add(m)
        camp_day[r.segments.date][r.campaign.id] += m.conversions
        if r.campaign.advertising_channel_type.name == "SEARCH" and m.search_impression_share > 0:
            w = m.impressions / m.search_impression_share          # eligible impressions: weight for share averages
            d["w"] += w
            d["is"] += m.search_impression_share * w
            d["abs"] += m.search_absolute_top_impression_share * w
            d["lostb"] += m.search_budget_lost_impression_share * w
            d["lostr"] += m.search_rank_lost_impression_share * w
    if ctx.lead_names:
        for x in days.values():
            x["agg"].conv = 0.0
        camp_day.clear()
        for (day, cid), v in ctx.lead_sum("segments.date, campaign.id", "campaign", a, b, lambda r: (r.segments.date, r.campaign.id)).items():
            days[day]["agg"].conv += v
            camp_day[day][cid] += v
    return days, camp_day


def pull_adgroups(ctx, a, b):
    rows = {}
    for r in ctx.q(f"""
        SELECT campaign.id, campaign.name, ad_group.id, ad_group.name, ad_group.status,
               metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions, metrics.all_conversions,
               metrics.search_impression_share, metrics.search_absolute_top_impression_share
        FROM ad_group WHERE {between(a, b)}{{F}}"""):
        k = (r.campaign.id, r.ad_group.id)
        d = rows.setdefault(k, {"camp": r.campaign.name, "name": r.ad_group.name, "status": r.ad_group.status.name, "agg": Agg()})
        d["agg"].add(r.metrics)
        d["is"] = r.metrics.search_impression_share
        d["abs"] = r.metrics.search_absolute_top_impression_share
    if ctx.lead_names:
        lead = ctx.lead_sum("campaign.id, ad_group.id", "ad_group", a, b, lambda r: (r.campaign.id, r.ad_group.id))
        for k, d in rows.items():
            d["agg"].conv = lead.get(k, 0.0)
    return rows


def pull_keywords(ctx, a, b):
    rows = {}
    for r in ctx.q(f"""
        SELECT campaign.id, campaign.name, ad_group.id, ad_group.name,
               ad_group_criterion.keyword.text, ad_group_criterion.keyword.match_type,
               metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions, metrics.all_conversions,
               metrics.search_impression_share, metrics.search_absolute_top_impression_share,
               metrics.search_rank_lost_impression_share
        FROM keyword_view WHERE {between(a, b)} AND ad_group_criterion.negative = FALSE{{F}}"""):
        k = (r.campaign.id, r.ad_group.id, r.ad_group_criterion.keyword.text, r.ad_group_criterion.keyword.match_type.name)
        d = rows.setdefault(k, {"camp": r.campaign.name, "ag": r.ad_group.name, "kw": r.ad_group_criterion.keyword.text,
                                "mt": r.ad_group_criterion.keyword.match_type.name, "agg": Agg()})
        d["agg"].add(r.metrics)
        d["is"] = r.metrics.search_impression_share
        d["abs"] = r.metrics.search_absolute_top_impression_share
        d["lr"] = r.metrics.search_rank_lost_impression_share
    if ctx.lead_names:
        lead = ctx.lead_sum("campaign.id, ad_group.id, ad_group_criterion.keyword.text, ad_group_criterion.keyword.match_type", "keyword_view", a, b,
                            lambda r: (r.campaign.id, r.ad_group.id, r.ad_group_criterion.keyword.text, r.ad_group_criterion.keyword.match_type.name),
                            extra=" AND ad_group_criterion.negative = FALSE")
        for k, d in rows.items():
            d["agg"].conv = lead.get(k, 0.0)
    return rows


def pull_by_action(ctx, a, b):
    """conversion action name -> [conversions (primary), all_conversions]."""
    out = defaultdict(lambda: [0.0, 0.0])
    for r in ctx.q(f"""
        SELECT segments.conversion_action_name, metrics.conversions, metrics.all_conversions
        FROM campaign WHERE {between(a, b)}{{F}} AND metrics.all_conversions > 0"""):
        n = r.segments.conversion_action_name
        out[n][0] += r.metrics.conversions
        out[n][1] += r.metrics.all_conversions
    return out


def pull_action_settings(ctx):
    """name -> dict(status, primary_for_goal, include_in_conversions_metric, category) - account level, dedup by name."""
    out = {}
    for cid in sorted({c for c, _ in ctx.accounts}):
        for r in ctx.ga.search(customer_id=cid, timeout=API_TIMEOUT_S, query="""
                SELECT conversion_action.name, conversion_action.status, conversion_action.primary_for_goal,
                       conversion_action.include_in_conversions_metric, conversion_action.category
                FROM conversion_action"""):
            ca = r.conversion_action
            out[ca.name] = {"status": ca.status.name, "primary": ca.primary_for_goal,
                            "included": ca.include_in_conversions_metric, "cat": ca.category.name}
    return out


def pull_devices(ctx, a, b):
    out = defaultdict(Agg)
    for r in ctx.q(f"""
        SELECT segments.device, metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions, metrics.all_conversions
        FROM campaign WHERE {between(a, b)}{{F}}"""):
        out[r.segments.device.name].add(r.metrics)
    if ctx.lead_names:
        lead = ctx.lead_sum("segments.device", "campaign", a, b, lambda r: r.segments.device.name)
        for k, v in out.items():
            v.conv = lead.get(k, 0.0)
    return out


def pull_device_campaign(ctx, a, b):
    out = defaultdict(Agg)
    for r in ctx.q(f"""
        SELECT campaign.name, segments.device, metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions, metrics.all_conversions
        FROM campaign WHERE {between(a, b)}{{F}}"""):
        out[(r.campaign.name, r.segments.device.name)].add(r.metrics)
    if ctx.lead_names:
        lead = ctx.lead_sum("campaign.name, segments.device", "campaign", a, b, lambda r: (r.campaign.name, r.segments.device.name))
        for k, v in out.items():
            v.conv = lead.get(k, 0.0)
    return out


def pull_landing(ctx, a, b):
    out = defaultdict(Agg)
    for r in ctx.q(f"""
        SELECT landing_page_view.unexpanded_final_url, metrics.impressions, metrics.clicks, metrics.cost_micros,
               metrics.conversions, metrics.all_conversions
        FROM landing_page_view WHERE {between(a, b)}{{F}}"""):
        out[r.landing_page_view.unexpanded_final_url].add(r.metrics)
    if ctx.lead_names:
        lead = ctx.lead_sum("landing_page_view.unexpanded_final_url", "landing_page_view", a, b, lambda r: r.landing_page_view.unexpanded_final_url)
        for k, v in out.items():
            v.conv = lead.get(k, 0.0)
    return out


def pull_search_terms(ctx, a, b, only_converting=False):
    out = {}
    cond = " AND metrics.all_conversions > 0" if only_converting else ""
    for r in ctx.q(f"""
        SELECT campaign.id, campaign.name, search_term_view.search_term,
               metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions, metrics.all_conversions
        FROM search_term_view WHERE {between(a, b)}{cond}{{F}}"""):
        k = (r.campaign.id, norm(r.search_term_view.search_term))
        out.setdefault(k, {"camp": r.campaign.name, "term": norm(r.search_term_view.search_term), "agg": Agg()})["agg"].add(r.metrics)
    if ctx.lead_names:
        lead = ctx.lead_sum("campaign.id, search_term_view.search_term", "search_term_view", a, b, lambda r: (r.campaign.id, norm(r.search_term_view.search_term)))
        for k, v in out.items():
            v["agg"].conv = lead.get(k, 0.0)
    return out


# ------------------------------------------------------------------ Stage 0: delivery
def stage0_delivery(ctx):
    """Returns (status, fact, verdict, detail lines)."""
    d, issues, soft = [], [], []
    camps = {}
    for r in ctx.q("""
        SELECT campaign.id, campaign.name, campaign.status, campaign.primary_status, campaign.primary_status_reasons,
               campaign.advertising_channel_type, campaign_budget.amount_micros, campaign_budget.has_recommended_budget
        FROM campaign WHERE campaign.status != 'REMOVED'{F}"""):
        c = r.campaign
        camps[c.id] = c
        reasons = ",".join(x.name for x in c.primary_status_reasons)
        d.append(f"  {c.name}: status {c.status.name}, primary status {c.primary_status.name}"
                 + (f" ({reasons})" if reasons else "") + f", daily budget {micros(r.campaign_budget.amount_micros):.0f} {ctx.cur_cur}")
        if c.status.name == "PAUSED":
            issues.append(f"{c.name}: PAUSED")
        elif c.primary_status.name in ("NOT_ELIGIBLE", "ENDED", "PENDING"):
            issues.append(f"{c.name}: {c.primary_status.name} {reasons}")
        elif c.primary_status.name == "LIMITED":
            soft.append(f"{c.name}: LIMITED {reasons}")
    # disapproved / limited ads
    dis = []
    for r in ctx.q("""
        SELECT campaign.name, ad_group.name, ad_group_ad.status, ad_group_ad.policy_summary.approval_status
        FROM ad_group_ad WHERE ad_group_ad.status = 'ENABLED' AND campaign.status = 'ENABLED' AND ad_group.status = 'ENABLED'{F}"""):
        st = r.ad_group_ad.policy_summary.approval_status.name
        if st in ("DISAPPROVED", "AREA_OF_INTEREST_ONLY"):
            dis.append(f"{r.campaign.name} / {r.ad_group.name}: ad {st}")
    if dis:
        issues += dis
        d += ["  Ads with a policy problem:"] + [f"    {x}" for x in dis]
    # keywords that cannot serve
    kw_bad = defaultdict(list)
    for r in ctx.q("""
        SELECT campaign.name, ad_group.name, ad_group_criterion.keyword.text, ad_group_criterion.system_serving_status,
               ad_group_criterion.approval_status
        FROM ad_group_criterion
        WHERE ad_group_criterion.type = 'KEYWORD' AND ad_group_criterion.negative = FALSE AND ad_group_criterion.status = 'ENABLED'
          AND campaign.status = 'ENABLED' AND ad_group.status = 'ENABLED'{F}"""):
        s = r.ad_group_criterion.system_serving_status.name
        ap = r.ad_group_criterion.approval_status.name
        if s == "RARELY_SERVED" or ap == "DISAPPROVED":
            kw_bad[(r.campaign.name, r.ad_group.name)].append(f"{r.ad_group_criterion.keyword.text} [{'disapproved' if ap == 'DISAPPROVED' else 'rarely served'}]")
    if kw_bad:
        d.append("  Keywords not serving (RARELY_SERVED / disapproved):")
        for (c, ag), v in kw_bad.items():
            d.append(f"    {c} / {ag}: {len(v)} keyword(s), e.g. {', '.join(v[:4])}")
        n_dis = sum(1 for v in kw_bad.values() for x in v if "disapproved" in x)
        if n_dis:
            issues.append(f"{n_dis} keyword(s) disapproved")
        d.append("  (RARELY_SERVED = low search volume, normal for long-tail keywords; only disapprovals count as a delivery problem)")
    # website uptime history (site_check, hourly via the dashboard build)
    site = REPO / "clients" / ctx.slug / "data" / "site_checks.json"
    if site.exists():
        import json
        checks = json.load(open(site)).get("checks", [])
        win = [c for c in checks if str(ctx.c_from) <= c["t"][:10] <= str(ctx.c_to)]
        bad = [c for c in win if not c["ok"]]
        d.append(f"  Website checks in current period: {len(win)} run, {len(bad)} failed" + (" (no history yet for this period)" if not win else "")
                 + (f" (first failure {bad[0]['t']}, {bad[0].get('error') or bad[0].get('status')})" if bad else "")
                 + (" - history only covers the days since the check was added" if win and len(checks) < 50 else ""))
        if bad:
            issues.append(f"website failed {len(bad)} of {len(win)} checks")
    else:
        d.append("  Website checks: no history file")
    status = BAD if issues else (WARN if soft else OK)
    fact = "; ".join((issues + soft)[:3]) if (issues or soft) else "all campaigns delivering, no disapprovals, site up"
    return status, fact, ("Fix delivery first, it explains the drop on its own" if issues else ("Limited by policy/status, check whether it hits lead keywords" if soft else "Delivery is not the cause")), d


# ------------------------------------------------------------------ Stage 1: primary conversion set
def stage1_definition(ctx, cur_act, base_act, settings):
    d, issues = [], []
    names = sorted(set(cur_act) | set(base_act))
    rows = []
    for n in names:
        s = settings.get(n)
        flag = ""
        c_prim, b_prim = cur_act.get(n, [0, 0])[0], base_act.get(n, [0, 0])[0]
        c_all, b_all = cur_act.get(n, [0, 0])[1], base_act.get(n, [0, 0])[1]
        if b_prim > 0 and c_prim == 0 and c_all > 0:
            flag = "DEMOTED to secondary (still in All conv.)"
        elif b_prim > 0 and c_prim == 0 and c_all == 0:
            flag = "stopped recording"
        elif b_prim == 0 and b_all > 0 and c_prim > 0:
            flag = "PROMOTED to primary"
        elif b_prim == 0 and c_prim > 0:
            flag = "new primary"
        role = "LEAD" if n in ctx.lead_names else ("extra" if n in ctx.extra_names else "other")
        if ctx.lead_names and role == "LEAD" and b_all > 0 and c_all == 0:
            flag = "lead action recorded nothing in the current period"
        if flag and (not ctx.lead_names or role == "LEAD"):
            issues.append(f"{n}: {flag}")
        elif flag:
            flag += " (not a lead action, no effect on leads)"
        state = "n/a" if not s else (("primary" if s["primary"] and s["included"] else "secondary") + f"/{s['status'].lower()}")
        rows.append([n[:58], role, f"{b_prim:.1f}", f"{b_all:.1f}", f"{c_prim:.1f}", f"{c_all:.1f}", state, flag])
    d.append(table(rows, ["Conversion action", "Role", "Base conv", "Base all", "Cur conv", "Cur all", "Now", "Change"]))
    if ctx.lead_names:
        d.append("  Role LEAD = counted as a lead (calls + forms, registry); extra = address / directions signals; Conv = Google Ads primary column.")
    # actions currently secondary that were counted before are caught above; also warn on unexpected total gap
    return (BAD if issues else OK), ("; ".join(issues[:2]) if issues else ("lead actions unchanged in both periods" if ctx.lead_names else "same primary actions in both periods")), \
        ("The drop is partly a counting change, not a real drop" if issues else ("Lead actions unchanged" if ctx.lead_names else "Primary set unchanged")), d


# ------------------------------------------------------------------ Stage 2: decomposition
def stage2_decomp(ctx, cur, base, daily, extra=(0.0, 0.0)):
    d = []
    rows = []
    for lab, a, b, fmt in [("Impressions", cur.imps, base.imps, "{:.0f}"), ("CTR %", cur.ctr, base.ctr, "{:.2f}"),
                           ("Clicks", cur.clicks, base.clicks, "{:.0f}"), ("CVR % (leads/clicks)", cur.cvr, base.cvr, "{:.2f}"),
                           (("Leads (calls + forms)" if ctx.lead_names else "Leads (primary)"), cur.conv, base.conv, "{:.1f}"),
                           ("Google Ads Conversions column (ref.)", cur.prim, base.prim, "{:.1f}"),
                           ("All conversions incl. secondary", cur.allconv, base.allconv, "{:.1f}"),
                           ("Extra signals: address + directions", extra[1], extra[0], "{:.1f}"),
                           (f"Cost {ctx.cur_cur}", cur.cost, base.cost, "{:.0f}"), ("Avg CPC", cur.cpc, base.cpc, "{:.2f}"),
                           ("Cost per lead", cur.cpl, base.cpl, "{:.1f}")]:
        rows.append([lab, fmt.format(b), fmt.format(a), fmt_pct(pct(a, b))])
    d.append(table(rows, ["Metric", "Baseline", "Current", "Change"]))
    lead_chg = pct(cur.conv, base.conv)
    first = min((day for day, x in daily.items() if x["agg"].imps > 0), default=None) if daily else None
    if first and first > str(ctx.lt_from) and str(ctx.b_from) <= first <= str(ctx.b_to):
        d.append(f"  NOTE: first impressions in this account/filter were on {first}, inside the baseline - the baseline is a ramp-up week, not a stable reference.")
    small = base.conv < MIN_LEADS_FOR_SIGNIFICANCE
    factors = {"impressions": pct(cur.imps, base.imps), "CTR": pct(cur.ctr, base.ctr), "CVR": pct(cur.cvr, base.cvr)}
    worst = min(((k, v) for k, v in factors.items() if v is not None), key=lambda x: x[1], default=None)
    d.append("")
    d.append("  leads = impressions x CTR x CVR   ->   " + "  x  ".join(f"{k} {fmt_pct(v)}" for k, v in factors.items()) + f"   =   leads {fmt_pct(lead_chg)}")
    if small:
        d.append(f"  Small numbers: only {base.conv:.0f} baseline leads, a swing of a few leads is inside normal noise.")
    if lead_chg is None:
        return NA, "no baseline leads", "", d
    if lead_chg > -DROP_PCT:
        return OK, f"leads {fmt_pct(lead_chg)} ({base.conv:.0f} -> {cur.conv:.0f})", "No real drop at account level - check campaign level below", d
    return BAD, f"leads {fmt_pct(lead_chg)} ({base.conv:.0f} -> {cur.conv:.0f}); weakest factor: {worst[0]} {fmt_pct(worst[1])}", \
        f"Primary driver: {worst[0]}", d


def split_by_campaign(ctx, cur_c, base_c):
    """Campaign level table. Returns detail lines + dict of campaign deltas."""
    rows, deltas = [], {}
    ids = sorted(set(cur_c) | set(base_c), key=lambda i: -(base_c.get(i, {"agg": Agg()})["agg"].conv))
    for i in ids:
        c, b = cur_c.get(i), base_c.get(i)
        ca, ba = (c["agg"] if c else Agg()), (b["agg"] if b else Agg())
        name = (c or b)["name"]
        deltas[i] = ca.conv - ba.conv
        rows.append([name[:34], f"{ba.conv:.1f}", f"{ca.conv:.1f}", f"{ca.conv - ba.conv:+.1f}", f"{ba.imps:.0f}>{ca.imps:.0f}",
                     f"{ba.ctr:.1f}>{ca.ctr:.1f}", f"{ba.cpc:.2f}>{ca.cpc:.2f}", f"{ba.cvr:.1f}>{ca.cvr:.1f}", f"{ba.cost:.0f}>{ca.cost:.0f}"])
    return ["  By campaign (base > current):", table(rows, ["Campaign", "Leads b", "Leads c", "Delta", "Impr", "CTR %", "CPC", "CVR %", "Cost"])], deltas


# ------------------------------------------------------------------ Stage 3: reach (impression share + changes)
def stage3_reach(ctx, cur_c, base_c, daily):
    d, issues, rank_issues, budget_issues = [], [], [], []
    rows = []
    for i, c in cur_c.items():
        if c["type"] != "SEARCH":
            continue
        b = base_c.get(i)
        if not b:
            continue
        di = (c["is"] - b["is"]) * 100
        da = (c["abs"] - b["abs"]) * 100
        rows.append([c["name"][:34], c["bid"][:16], f"{b['is']*100:.0f}>{c['is']*100:.0f}", f"{b['abs']*100:.0f}>{c['abs']*100:.0f}",
                     f"{b['lost_b']*100:.0f}>{c['lost_b']*100:.0f}", f"{b['lost_r']*100:.0f}>{c['lost_r']*100:.0f}"])
        if di < -IS_DROP_PP and c["agg"].imps and b["agg"].conv > 0:
            cause = "budget" if c["lost_b"] - b["lost_b"] > c["lost_r"] - b["lost_r"] else "rank (bid/quality)"
            issues.append(f"{c['name']}: IS {b['is']*100:.0f}% -> {c['is']*100:.0f}% (lost to {cause})")
        elif da < -IS_DROP_PP and b["agg"].conv > 0:
            issues.append(f"{c['name']}: abs top IS {b['abs']*100:.0f}% -> {c['abs']*100:.0f}%")
        # lost IS (rank) = auction lost on bid x quality; with manual CPC the lever is a higher max CPC
        if c["lost_r"] * 100 >= LOST_RANK_FLAG_PCT and (c["agg"].conv > 0 or b["agg"].conv > 0) and c["agg"].imps >= 100:
            rank_issues.append(f"{c['name']}: lost IS (rank) {c['lost_r']*100:.0f}%, avg CPC {c['agg'].cpc:.2f}, {c['bid']}")
        if c["lost_b"] * 100 >= LOST_RANK_FLAG_PCT and (c["agg"].conv > 0 or b["agg"].conv > 0) and c["agg"].imps >= 100:
            budget_issues.append(f"{c['name']}: lost IS (budget) {c['lost_b']*100:.0f}%")
    d.append("  Search campaigns (base > current, %):")
    d.append(table(rows, ["Campaign", "Bid strategy", "Search IS", "Abs top IS", "Lost IS budget", "Lost IS rank"]))
    d.append("  Lost IS (budget) = raise the daily budget. Lost IS (rank) = the auction was lost on bid x quality: the lever is a higher max CPC (manual CPC) or a higher target (smart bidding).")
    for x in budget_issues:
        d.append(f"  BUDGET-limited: {x} -> raise the daily budget")
    for x in rank_issues:
        d.append(f"  RANK-limited: {x} -> raise max CPC / bids on the converting keywords")
    status = WARN if (issues or rank_issues or budget_issues) else OK
    facts = issues + [f"{x.split(':')[0]}: lost to rank, needs a higher CPC" for x in rank_issues] + [f"{x.split(':')[0]}: lost to budget" for x in budget_issues]
    return status, ("; ".join(facts[:3]) if facts else "impression share stable, little lost to budget or rank"), \
        ("Visibility is being lost: budget-limited needs budget, rank-limited needs a higher CPC" if facts else "Reach not the cause"), d


def pull_changes(ctx):
    """change_event, last 30 days. Returns list of dicts (time, user, resource type, op, entity, changes)."""
    out, err = [], None
    start = max(ctx.b_from, ctx.today - timedelta(days=29)) - timedelta(days=0)
    start_s = f"{start} 00:00:00"
    end_s = f"{ctx.today + timedelta(days=1)} 00:00:00"
    for cid, only in ctx.accounts:
        try:
            for r in ctx.ga.search(customer_id=cid, timeout=API_TIMEOUT_S, query=f"""
                    SELECT change_event.change_date_time, change_event.user_email, change_event.change_resource_type,
                           change_event.resource_change_operation, change_event.changed_fields,
                           change_event.old_resource, change_event.new_resource, change_event.campaign,
                           change_event.ad_group, change_event.client_type
                    FROM change_event WHERE change_event.change_date_time >= '{start_s}' AND change_event.change_date_time <= '{end_s}'
                    ORDER BY change_event.change_date_time DESC LIMIT 2000"""):
                e = r.change_event
                camp_res = e.campaign
                cm = re.search(r"campaigns/(\d+)", camp_res or "")
                if "campaign_ids" in ctx.meta and cm and int(cm.group(1)) not in ctx.meta["campaign_ids"].get(cid, []):
                    continue
                if "campaign_ids" in ctx.meta and not cm and e.change_resource_type.name not in ("CAMPAIGN_BUDGET",):
                    continue
                paths = list(e.changed_fields.paths)
                out.append({"t": e.change_date_time, "user": e.user_email, "type": e.change_resource_type.name,
                            "op": e.resource_change_operation.name, "camp": camp_res, "ag": e.ad_group,
                            "paths": paths, "old": e.old_resource._pb, "new": e.new_resource._pb, "client": e.client_type.name})
        except Exception as ex:  # noqa: BLE001
            err = str(ex)[:200]
    return out, err


KEY_FIELDS = ("status", "manual_cpc", "maximize_conversions", "maximize_conversion_value", "target_cpa", "target_roas", "target_spend",
              "bidding_strategy", "campaign_bidding_strategy", "amount_micros", "cpc_bid_micros", "final_urls", "geo_target_type_setting",
              "network_settings", "bid_modifier", "targeting_setting")
RES_FIELD = {"CAMPAIGN": "campaign", "AD_GROUP": "ad_group", "AD_GROUP_AD": "ad_group_ad", "AD_GROUP_CRITERION": "ad_group_criterion",
             "CAMPAIGN_CRITERION": "campaign_criterion", "CAMPAIGN_BUDGET": "campaign_budget", "AD_GROUP_BID_MODIFIER": "ad_group_bid_modifier",
             "AD": "ad", "ASSET": "asset", "CAMPAIGN_ASSET": "campaign_asset", "AD_GROUP_ASSET": "ad_group_asset"}


def _walk(pb, path):
    cur = pb
    for p in path.split("."):
        if cur is None or not hasattr(cur, p):
            return None
        cur = getattr(cur, p)
    return cur


def _val(v):
    if v is None:
        return "-"
    if hasattr(v, "__len__") and not isinstance(v, str):
        return "[" + ", ".join(str(x) for x in list(v)[:3]) + "]" if len(v) else "[]"
    s = str(v).replace("\n", " ")
    return s if len(s) < 70 else s[:67] + "..."


def describe_change(ch):
    field = RES_FIELD.get(ch["type"])
    if not field:
        return f"{ch['type']} {ch['op']}"
    bits = []
    if ch["op"] in ("CREATE", "REMOVE"):
        res = _walk(ch["new" if ch["op"] == "CREATE" else "old"], field)
        extra = ""
        kw = _walk(res, "keyword.text") if res is not None else None
        if kw:
            extra = f" '{kw}' (negative={_walk(res, 'negative')})"
        return f"{ch['type']} {ch['op']}{extra}"
    for p in ch["paths"][:5]:
        o, n = _walk(_walk(ch["old"], field), p), _walk(_walk(ch["new"], field), p)
        if p.endswith("_micros") or "micros" in p:
            o, n = (micros(o) if isinstance(o, (int, float)) else o), (micros(n) if isinstance(n, (int, float)) else n)
        bits.append(f"{p}: {_val(o)} -> {_val(n)}")
    return f"{ch['type']} UPDATE  " + "; ".join(bits)


def stage3b_changes(ctx, changes, err):
    d = []
    if err:
        d.append(f"  change_event unavailable: {err}")
        return NA, "change history not readable", "", d
    ignore_fields = {"campaign.last_modified"}
    rel = [c for c in changes if c["op"] != "UPDATE" or any(p for p in c["paths"])]
    # group per day
    by_day = defaultdict(list)
    for c in rel:
        by_day[c["t"][:10]].append(c)
    cutoff_note = f"  (change_event keeps 30 days; window checked: from {max(ctx.b_from, ctx.today - timedelta(days=29))})"
    key = []
    for day in sorted(by_day, reverse=True):
        items = by_day[day]
        agg = defaultdict(int)
        for c in items:
            agg[c["type"] + " " + c["op"]] += 1
        d.append(f"  {day} ({WEEKDAYS[date.fromisoformat(day).weekday()]}): " + ", ".join(f"{v}x {k}" for k, v in sorted(agg.items())))
        lines = defaultdict(int)
        for c in items:
            low_value = c["type"] in ("AD_GROUP_CRITERION", "CAMPAIGN_CRITERION") and c["op"] == "CREATE"
            if low_value:
                continue
            txt = describe_change(c).replace("_micros", "")
            camp = ctx.names.get(int(re.search(r"(\d+)$", c["camp"]).group(1)), "") if c["camp"] and re.search(r"(\d+)$", c["camp"]) else ""
            lines[(c["t"][11:16], c["user"] or c["client"], camp[:30], txt)] += 1
            if any(p == k or p.startswith(k + ".") for p in c["paths"] for k in KEY_FIELDS):
                key.append((day, camp, txt))
        for (hhmm, who, camp, txt), n in list(lines.items())[:10]:
            d.append(f"      {hhmm} {who} | {camp} | {txt}" + (f"  (x{n})" if n > 1 else ""))
        if len(lines) > 10:
            d.append(f"      ... {len(lines) - 10} more distinct change(s)")
    if not rel:
        d.append("  No changes recorded in the window.")
    d.append(cutoff_note)
    status = WARN if key else OK
    uniq = len({(k[1], k[2]) for k in key})
    fact = f"{uniq} distinct bid/budget/URL/status change type(s), latest {key[0][0]}" if key else "no bid, budget, URL or status changes recorded"
    return status, fact, ("Compare the change dates with the daily table below" if key else "Nothing we changed explains it"), d, key


# ------------------------------------------------------------------ Stage 4: CTR
def peer_benchmark(ctx):
    """CTR / CPC / CVR of Search campaigns of the other lead-gen clients of the same country (last 90 days)."""
    a, b = ctx.today - timedelta(days=90), ctx.today - timedelta(days=1)
    rows = []
    for slug, m in CLIENTS.items():
        if m.get("archived") or m["customer_id"] == ctx.meta["customer_id"] or m.get("business_type") != "lead_gen" or m.get("credentials_file"):
            continue
        if m.get("country") != ctx.meta.get("country"):
            continue
        ag = Agg()
        try:
            filt = ""
            if m.get("campaign_ids"):
                ids = m["campaign_ids"].get(m["customer_id"], [])
                filt = f" AND campaign.id IN ({','.join(map(str, ids))})" if ids else ""
            for r in ctx.ga.search(customer_id=m["customer_id"], timeout=API_TIMEOUT_S, query=f"""
                    SELECT metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions, metrics.all_conversions
                    FROM campaign WHERE {between(a, b)} AND campaign.advertising_channel_type = 'SEARCH'{filt}"""):
                ag.add(r.metrics)
        except Exception:  # noqa: BLE001
            continue
        if ag.clicks >= 100:
            rows.append((slug, ag))
    return rows


def stage4_ctr(ctx, cur, base, cur_c, base_c, lt_c, peers):
    d = []
    rows = []
    bad = []
    for i, c in cur_c.items():
        if c["type"] != "SEARCH":
            continue
        b, lt = base_c.get(i), lt_c.get(i)
        ba = b["agg"] if b else Agg()
        la = lt["agg"] if lt else Agg()
        ca = c["agg"]
        rows.append([c["name"][:34], f"{la.ctr:.1f}" if lt and la.imps else "n/a", f"{ba.ctr:.1f}", f"{ca.ctr:.1f}", fmt_pct(pct(ca.ctr, ba.ctr)), f"{ca.imps:.0f}"])
        if ba.ctr and pct(ca.ctr, ba.ctr) < -DROP_PCT and ca.imps >= 200 and base_c[i]["agg"].conv > 0:
            bad.append(f"{c['name']}: CTR {ba.ctr:.1f}% -> {ca.ctr:.1f}%")
    d.append("  CTR by Search campaign (%):")
    d.append(table(rows, ["Campaign", "8-wk history", "Baseline", "Current", "Change", "Cur impr"]))
    # peers
    med = None
    if peers:
        vals = sorted(p[1].ctr for p in peers)
        med = vals[len(vals) // 2]
        d.append("")
        d.append(f"  Same-country lead-gen accounts, Search only, last 90 days (own account: CTR {cur.ctr:.1f}% now):")
        d.append(table([[s, f"{a.ctr:.1f}", f"{a.cpc:.2f}", f"{a.cvr:.1f}", f"{a.cpl:.0f}"] for s, a in sorted(peers, key=lambda x: -x[1].ctr)],
                       ["Account", "CTR %", "CPC", "CVR %", "Cost/lead"]))
        d.append(f"  Peer median CTR {med:.1f}%. Peers differ by industry and brand share, read as a rough guide only.")
    else:
        d.append("  Peer benchmark skipped or no comparable accounts.")
    status, fact, verdict = OK, f"CTR {base.ctr:.1f}% -> {cur.ctr:.1f}%", "CTR healthy vs own history"
    if bad:
        status, fact, verdict = BAD, "; ".join(bad[:2]), "Ads/position less attractive on a lead campaign - see ad group and keyword detail"
    elif med and cur.ctr < med * (1 - CTR_BELOW_PEER_PCT / 100):
        status, fact, verdict = WARN, f"CTR {cur.ctr:.1f}% vs peer median {med:.1f}%", "Stable but low vs other accounts - room to lift"
    return status, fact, verdict, d


# ------------------------------------------------------------------ Stage 5: CPC and bids
def stage5_cpc(ctx, cur, base, daily):
    d = []
    # daily table with weekday and CPC
    rows = []
    for day in sorted(daily):
        if day < str(ctx.b_from):
            continue
        x = daily[day]
        a = x["agg"]
        w = x["w"]
        rows.append([day, WEEKDAYS[date.fromisoformat(day).weekday()], "base" if day <= str(ctx.b_to) else "CUR",
                     f"{a.imps:.0f}", f"{a.clicks:.0f}", f"{a.cpc:.2f}", f"{a.conv:.1f}",
                     f"{x['is']/w*100:.0f}" if w else "-", f"{x['abs']/w*100:.0f}" if w else "-",
                     f"{x['lostb']/w*100:.0f}" if w else "-", f"{x['lostr']/w*100:.0f}" if w else "-", f"{a.cost:.0f}"])
    d.append("  Day by day (IS columns = Search campaigns, weighted by eligible impressions, %):")
    d.append(table(rows, ["Date", "Day", "Period", "Impr", "Clicks", "CPC", "Leads", "IS", "AbsTop", "LostBud", "LostRank", "Cost"]))
    # CPC level with most leads: bucket days into 3 groups by CPC
    ds = [(day, daily[day]["agg"]) for day in daily if daily[day]["agg"].clicks >= 5]
    best = ""
    if len(ds) >= 9:
        ds.sort(key=lambda x: x[1].cpc)
        third = len(ds) // 3
        groups = [("lowest-CPC days", ds[:third]), ("middle", ds[third:2 * third]), ("highest-CPC days", ds[2 * third:])]
        d.append("")
        d.append("  Which CPC level produced the most leads (all days in the 8-week + 2 period window, grouped by daily CPC):")
        grows = []
        for lab, g in groups:
            clicks = sum(x[1].clicks for x in g)
            conv = sum(x[1].conv for x in g)
            grows.append([lab, f"{min(x[1].cpc for x in g):.2f}-{max(x[1].cpc for x in g):.2f}", len(g), f"{conv/len(g):.2f}", f"{safe_div(conv, clicks)*100:.1f}", f"{sum(x[1].cost for x in g)/len(g):.0f}"])
        d.append(table(grows, ["Group", "CPC range", "Days", "Leads/day", "CVR %", "Cost/day"]))
        best = max(grows, key=lambda r: float(r[3]))[0]
        d.append(f"  Most leads per day on: {best}.")
    cpc_chg = pct(cur.cpc, base.cpc)
    status, verdict = OK, "CPC not the cause"
    if cpc_chg is not None and cpc_chg > CPC_UP_PCT:
        status, verdict = WARN, "Clicks got more expensive: bids, competition or lost position"
    elif cpc_chg is not None and cpc_chg < -CPC_UP_PCT and cur.clicks < base.clicks:
        status, verdict = WARN, "CPC fell and clicks fell with it: the lower bid/target probably cut volume"
    return status, f"CPC {base.cpc:.2f} -> {cur.cpc:.2f} ({fmt_pct(cpc_chg)}), cost/lead {base.cpl:.1f} -> {cur.cpl:.1f}", verdict, d, best


# ------------------------------------------------------------------ Stage 6: own negatives vs converting terms
def pull_negatives(ctx):
    """Current negatives: campaign-level + ad-group-level + shared lists attached to the campaigns."""
    neg = []  # (text, match_type, scope)
    for r in ctx.q("""SELECT campaign.id, campaign.name, campaign_criterion.keyword.text, campaign_criterion.keyword.match_type
                      FROM campaign_criterion WHERE campaign_criterion.negative = TRUE AND campaign_criterion.type = 'KEYWORD'
                        AND campaign.status != 'REMOVED'{F}"""):
        neg.append((r.campaign_criterion.keyword.text, r.campaign_criterion.keyword.match_type.name, f"campaign {r.campaign.name}", r.campaign.id))
    for r in ctx.q("""SELECT campaign.id, campaign.name, ad_group.name, ad_group_criterion.keyword.text, ad_group_criterion.keyword.match_type
                      FROM ad_group_criterion WHERE ad_group_criterion.negative = TRUE AND ad_group_criterion.type = 'KEYWORD'
                        AND campaign.status != 'REMOVED' AND ad_group.status != 'REMOVED'{F}"""):
        neg.append((r.ad_group_criterion.keyword.text, r.ad_group_criterion.keyword.match_type.name, f"ad group {r.ad_group.name}", r.campaign.id))
    sets = defaultdict(list)  # shared set resource -> campaign ids
    for r in ctx.q("""SELECT campaign.id, campaign_shared_set.shared_set, shared_set.name FROM campaign_shared_set
                      WHERE shared_set.type = 'NEGATIVE_KEYWORDS' AND campaign.status != 'REMOVED'{F}"""):
        sets[r.campaign_shared_set.shared_set].append((r.campaign.id, r.shared_set.name))
    for cid in sorted({c for c, _ in ctx.accounts}):
        for r in ctx.ga.search(customer_id=cid, timeout=API_TIMEOUT_S, query="""
                SELECT shared_criterion.keyword.text, shared_criterion.keyword.match_type, shared_set.resource_name, shared_set.name
                FROM shared_criterion WHERE shared_set.type = 'NEGATIVE_KEYWORDS' AND shared_criterion.type = 'KEYWORD'"""):
            for camp_id, nm in sets.get(r.shared_set.resource_name, []):
                neg.append((r.shared_criterion.keyword.text, r.shared_criterion.keyword.match_type.name, f"list '{r.shared_set.name}'", camp_id))
    return neg


def blocked_by(term, text, mt):
    t, n = norm(term), norm(text)
    tt, nt = t.split(), n.split()
    if mt == "EXACT":
        return t == n
    if mt == "PHRASE":
        return any(tt[i:i + len(nt)] == nt for i in range(len(tt) - len(nt) + 1))
    return all(w in tt for w in nt)  # BROAD: every word present (close variants ignored)


def stage6_negatives(ctx, base_terms, cur_terms, changes):
    d = []
    neg = pull_negatives(ctx)
    created = {}
    for c in changes:
        if c["type"] in ("CAMPAIGN_CRITERION", "AD_GROUP_CRITERION") and c["op"] == "CREATE":
            res = _walk(c["new"], RES_FIELD[c["type"]])
            kw = _walk(res, "keyword.text") if res is not None else None
            if kw:
                created[norm(kw)] = c["t"][:10]
    hits = []
    for (cid, term), v in base_terms.items():
        if v["agg"].conv <= 0:
            continue
        for text, mt, scope, ncid in neg:
            if ncid == cid and blocked_by(term, text, mt):
                cur_v = cur_terms.get((cid, term))
                hits.append((v, text, mt, scope, created.get(norm(text)), cur_v["agg"].conv if cur_v else 0))
                break
    d.append(f"  Negatives in force on these campaigns: {len(neg)}. Converting search terms of the baseline period: "
             f"{sum(1 for v in base_terms.values() if v['agg'].conv > 0)}.")
    if hits:
        d.append("  Baseline converting terms now blocked by a negative (a HUMAN must judge each phrase - it may be a real customer "
                 "or an irrelevant query that happened to convert; do not restore automatically):")
        d.append(table([[h[0]["term"][:42], f"{h[0]['agg'].conv:.1f}", f"{h[0]['agg'].clicks:.0f}", f"[{h[2][:1]}] {h[1]}"[:32], h[3][:36], h[4] or "-", f"{h[5]:.1f}"]
                        for h in sorted(hits, key=lambda x: -x[0]["agg"].conv)],
                       ["Search term", "Base leads", "Clicks", "Blocking negative", "Where", "Added", "Cur leads"]))
    else:
        d.append("  No baseline converting term is blocked by a current negative.")
    return (WARN if hits else OK), (f"{len(hits)} converting term(s) now blocked" if hits else "no converting term blocked"), \
        ("Review each phrase: restore only if it is a genuine customer query" if hits else "Our negatives are not the cause"), d, hits


# ------------------------------------------------------------------ Stage 7: landing page / device / URL changes
def stage7_landing(ctx, cur, base, dev_c, dev_b, dev_camp_c, dev_camp_b, lp_c, lp_b, changes):
    d, issues = [], []
    rows = []
    for dv in sorted(set(dev_c) | set(dev_b)):
        c, b = dev_c.get(dv, Agg()), dev_b.get(dv, Agg())
        rows.append([dv, f"{b.clicks:.0f}", f"{c.clicks:.0f}", f"{b.cvr:.1f}", f"{c.cvr:.1f}", f"{b.conv:.1f}", f"{c.conv:.1f}", f"{safe_div(c.clicks, cur.clicks)*100:.0f}%"])
        if c.clicks >= 30 and b.clicks >= 30 and b.cvr and pct(c.cvr, b.cvr) < -DROP_PCT:
            issues.append(f"{dv} CVR {b.cvr:.1f}% -> {c.cvr:.1f}%")
    d.append("  By device (CVR = primary leads / clicks):")
    d.append(table(rows, ["Device", "Clicks b", "Clicks c", "CVR b", "CVR c", "Leads b", "Leads c", "Click share now"]))
    # device CVR comparison now: any device far worse than others
    allc = {k: v for k, v in dev_c.items() if v.clicks >= 30}
    if len(allc) >= 2:
        best = max(allc.values(), key=lambda x: x.cvr)
        for k, v in allc.items():
            if best.cvr and v.cvr < best.cvr * 0.5 and v.clicks / max(cur.clicks, 1) > 0.3:
                issues.append(f"{k} converts at {v.cvr:.1f}% vs {best.cvr:.1f}% on the best device, with {v.clicks/cur.clicks*100:.0f}% of clicks")
    # device per campaign for lead campaigns
    rows2 = []
    for (cn, dv), c in sorted(dev_camp_c.items()):
        b = dev_camp_b.get((cn, dv), Agg())
        if c.clicks + b.clicks >= 20:
            rows2.append([cn[:30], dv, f"{b.clicks:.0f}>{c.clicks:.0f}", f"{b.cvr:.1f}>{c.cvr:.1f}", f"{b.conv:.1f}>{c.conv:.1f}"])
    if rows2:
        d.append("")
        d.append("  Device x campaign (base > current):")
        d.append(table(rows2, ["Campaign", "Device", "Clicks", "CVR %", "Leads"]))
    rows3 = []
    for u in sorted(set(lp_c) | set(lp_b), key=lambda u: -(lp_b.get(u, Agg()).clicks + lp_c.get(u, Agg()).clicks))[:10]:
        c, b = lp_c.get(u, Agg()), lp_b.get(u, Agg())
        rows3.append([u[:52], f"{b.clicks:.0f}>{c.clicks:.0f}", f"{b.cvr:.1f}>{c.cvr:.1f}", f"{b.conv:.1f}>{c.conv:.1f}"])
        if c.clicks >= 30 and b.clicks >= 30 and b.cvr and pct(c.cvr, b.cvr) < -DROP_PCT:
            issues.append(f"landing {u.replace('https://', '')[:45]} CVR {b.cvr:.1f}% -> {c.cvr:.1f}%")
    d.append("")
    d.append("  Landing pages (base > current):")
    d.append(table(rows3, ["Final URL", "Clicks", "CVR %", "Leads"]) if rows3 else "  (no landing page data)")
    url_changes = [c for c in changes if any("final_urls" in p or "final_url" in p for p in c["paths"])]
    if url_changes:
        d.append("")
        d.append("  Final URL changes recorded:")
        for c in url_changes[:8]:
            d.append(f"    {c['t'][:16]} {c['user']}: {describe_change(c)}")
        issues.append(f"{len(url_changes)} final URL change(s)")
    return (WARN if issues else OK), ("; ".join(issues[:2]) if issues else "no URL change, no weak device or landing page"), \
        ("Conversion rate is the problem: check the page / form / mobile experience" if issues else "Page/device not the cause"), d


# ------------------------------------------------------------------ Stage 8: weekday, YoY, noise
def stage8_season(ctx, cur, base, daily, yoy):
    d = []
    # typical leads per weekday over the 8 weeks before the current period vs current
    typ = defaultdict(list)
    for day, x in daily.items():
        if str(ctx.lt_from) <= day <= str(ctx.b_to):
            typ[date.fromisoformat(day).weekday()].append(x["agg"].conv)
    rows, below = [], 0
    cur_days = [(day, x["agg"].conv) for day, x in sorted(daily.items()) if str(ctx.c_from) <= day <= str(ctx.c_to)]
    for day, conv in cur_days:
        wd = date.fromisoformat(day).weekday()
        t = typ.get(wd, [])
        avg = sum(t) / len(t) if t else 0
        rows.append([day, WEEKDAYS[wd], f"{conv:.1f}", f"{avg:.1f}", f"{conv-avg:+.1f}"])
        below += conv < avg
    d.append("  Current days vs the typical same weekday (average of the 8 weeks + baseline before):")
    d.append(table(rows, ["Date", "Day", "Leads", "Typical", "Delta"]))
    d.append(f"  {below} of {len(cur_days)} current days are below their typical weekday level.")
    if yoy:
        y = yoy
        d.append(f"  Same period last year: {y.imps:.0f} impr, {y.clicks:.0f} clicks, {y.conv:.1f} leads (now {cur.conv:.1f}).")
    else:
        d.append("  Same period last year: no data in this account.")
    holiday = [str(ctx.c_from + timedelta(days=i)) for i in range(ctx.n_days)]
    # significance: Poisson-style, difference of two counts
    diff = cur.conv - base.conv
    sd = (cur.conv + base.conv) ** 0.5
    noise = abs(diff) <= 1.5 * sd
    d.append(f"  Noise check: lead difference {diff:+.1f}, one-sigma noise about {sd:.1f}; "
             + ("the change is within normal random variation." if noise else "the change is larger than random variation."))
    if yoy and yoy.conv and base.conv:
        d.append(f"  YoY lead change now: {fmt_pct(pct(cur.conv, yoy.conv))}; baseline vs the same weeks last year not computed (use /seasonality for monthly view).")
    return (WARN if (noise and diff < 0) else OK), \
        (f"{below}/{len(cur_days)} days below weekday norm; " + ("within noise" if noise else "beyond noise")), \
        ("Use as the last explanation only if every stage above is clean" if noise else "Not random: look for the real cause above"), d, noise


# ------------------------------------------------------------------ drill-down: ad groups / keywords
def drill(ctx, ag_c, ag_b, kw_c, kw_b, deltas):
    d = []
    # ad groups with the biggest lead change
    rows = []
    for k in set(ag_c) | set(ag_b):
        c, b = ag_c.get(k), ag_b.get(k)
        ca, ba = (c["agg"] if c else Agg()), (b["agg"] if b else Agg())
        if ba.conv or ca.conv:
            rows.append(((ca.conv - ba.conv), [(c or b)["camp"][:26], (c or b)["name"][:26], f"{ba.conv:.1f}>{ca.conv:.1f}", f"{ba.imps:.0f}>{ca.imps:.0f}",
                         f"{ba.ctr:.1f}>{ca.ctr:.1f}", f"{ba.cpc:.2f}>{ca.cpc:.2f}",
                         f"{(b or {}).get('is', 0)*100:.0f}>{(c or {}).get('is', 0)*100:.0f}", f"{(b or {}).get('abs', 0)*100:.0f}>{(c or {}).get('abs', 0)*100:.0f}"]))
    rows.sort(key=lambda x: x[0])
    d.append("  Ad groups, biggest lead losses first (base > current):")
    d.append(table([r[1] for r in rows[:12]], ["Campaign", "Ad group", "Leads", "Impr", "CTR %", "CPC", "IS %", "AbsTop %"]) if rows else "  (none)")
    gains = [r for r in rows if r[0] > 0][-3:]
    if gains:
        d.append("  Biggest gains (they can hide losses in the account total):")
        d.append(table([r[1] for r in reversed(gains)], ["Campaign", "Ad group", "Leads", "Impr", "CTR %", "CPC", "IS %", "AbsTop %"]))
    # keywords
    krow = []
    for k in set(kw_c) | set(kw_b):
        c, b = kw_c.get(k), kw_b.get(k)
        ca, ba = (c["agg"] if c else Agg()), (b["agg"] if b else Agg())
        if ba.conv or ca.conv or ba.clicks >= MIN_CLICKS_ROW:
            ref = c or b
            krow.append((ca.conv - ba.conv, ba.cost + ca.cost, [ref["kw"][:30], ref["mt"][:6], ref["ag"][:20], f"{ba.conv:.1f}>{ca.conv:.1f}", f"{ba.imps:.0f}>{ca.imps:.0f}",
                          f"{ba.ctr:.1f}>{ca.ctr:.1f}", f"{ba.cpc:.2f}>{ca.cpc:.2f}",
                          f"{(b or {}).get('is', 0)*100:.0f}>{(c or {}).get('is', 0)*100:.0f}", f"{(b or {}).get('abs', 0)*100:.0f}>{(c or {}).get('abs', 0)*100:.0f}",
                          f"{(c or b).get('lr', 0)*100:.0f}",
                          "gone" if (b and not c) else ("new" if (c and not b) else "")]))
    krow.sort(key=lambda x: (x[0], -x[1]))
    d.append("")
    d.append("  Keywords, biggest lead losses first (base > current):")
    d.append(table([r[2] for r in krow[:15]], ["Keyword", "Match", "Ad group", "Leads", "Impr", "CTR %", "CPC", "IS %", "AbsTop %", "LostRank %", ""]) if krow else "  (none)")
    # keywords that spent without leads now
    waste = [r for r in krow if r[0] <= 0 and r[2][3].endswith(">0.0") and float(r[2][3].split(">")[0]) == 0 and r[1] > 0]
    return d, krow


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description="Lead drop diagnosis (read-only)")
    ap.add_argument("client")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--from", dest="date_from")
    ap.add_argument("--to", dest="date_to")
    ap.add_argument("--base-from")
    ap.add_argument("--base-to")
    ap.add_argument("--no-peers", action="store_true")
    ap.add_argument("--lead-def", choices=["registry", "primary"], default="registry",
                    help="registry (default): leads = calls + forms from client_registry conversion_actions; primary: Google Ads Conversions column")
    args = ap.parse_args()
    try:
        ctx = Ctx(args.client, args)
    except KeyError as e:
        print(e)
        sys.exit(2)
    ctx.connect()
    cf, ct, bf, bt = ctx.c_from, ctx.c_to, ctx.b_from, ctx.b_to

    cur_c, base_c, lt_c = pull_campaigns(ctx, cf, ct), pull_campaigns(ctx, bf, bt), pull_campaigns(ctx, ctx.lt_from, ctx.lt_to)
    cur, base = Agg(), Agg()
    for v in cur_c.values():
        for f in Agg.__slots__:
            setattr(cur, f, getattr(cur, f) + getattr(v["agg"], f))
    for v in base_c.values():
        for f in Agg.__slots__:
            setattr(base, f, getattr(base, f) + getattr(v["agg"], f))
    daily, camp_day = pull_daily(ctx, ctx.lt_from, ct)
    yoy = None
    try:
        ya, yb = cf - timedelta(days=364), ct - timedelta(days=364)
        yoy = Agg()
        for r in ctx.q(f"SELECT metrics.impressions, metrics.clicks, metrics.cost_micros, metrics.conversions, metrics.all_conversions FROM campaign WHERE {between(ya, yb)}{{F}}"):
            yoy.add(r.metrics)
        if ctx.lead_names:
            yoy.conv = sum(ctx.lead_sum("campaign.id", "campaign", ya, yb, lambda r: r.campaign.id).values())
        if yoy.imps == 0:
            yoy = None
    except Exception:  # noqa: BLE001
        yoy = None

    s0 = stage0_delivery(ctx)
    cur_act, base_act, settings = pull_by_action(ctx, cf, ct), pull_by_action(ctx, bf, bt), pull_action_settings(ctx)
    s1 = stage1_definition(ctx, cur_act, base_act, settings)
    extra = (sum(ctx.lead_sum("campaign.id", "campaign", bf, bt, lambda r: r.campaign.id, names=ctx.extra_names).values()),
             sum(ctx.lead_sum("campaign.id", "campaign", cf, ct, lambda r: r.campaign.id, names=ctx.extra_names).values())) if ctx.lead_names and ctx.extra_names else (0.0, 0.0)
    s2 = stage2_decomp(ctx, cur, base, daily, extra)
    camp_lines, deltas = split_by_campaign(ctx, cur_c, base_c)
    ag_c, ag_b = pull_adgroups(ctx, cf, ct), pull_adgroups(ctx, bf, bt)
    kw_c, kw_b = pull_keywords(ctx, cf, ct), pull_keywords(ctx, bf, bt)
    drill_lines, _ = drill(ctx, ag_c, ag_b, kw_c, kw_b, deltas)
    s3 = stage3_reach(ctx, cur_c, base_c, daily)
    changes, cerr = pull_changes(ctx)
    s3b = stage3b_changes(ctx, changes, cerr)
    peers = [] if args.no_peers else peer_benchmark(ctx)
    s4 = stage4_ctr(ctx, cur, base, cur_c, base_c, lt_c, peers)
    s5 = stage5_cpc(ctx, cur, base, daily)
    base_terms, cur_terms = pull_search_terms(ctx, bf, bt, only_converting=False), pull_search_terms(ctx, cf, ct)
    s6 = stage6_negatives(ctx, base_terms, cur_terms, changes)
    s7 = stage7_landing(ctx, cur, base, pull_devices(ctx, cf, ct), pull_devices(ctx, bf, bt), pull_device_campaign(ctx, cf, ct),
                        pull_device_campaign(ctx, bf, bt), pull_landing(ctx, cf, ct), pull_landing(ctx, bf, bt), changes)
    s8 = stage8_season(ctx, cur, base, daily, yoy)

    P = ctx.p
    P("=" * 100, f"LEAD DROP DIAGNOSIS - {ctx.meta['name']} ({ctx.slug})", f"Current  : {cf} -> {ct} ({ctx.n_days} days)",
      f"Baseline : {bf} -> {bt}", f"Long history (8 wk): {ctx.lt_from} -> {ctx.lt_to}   |   generated {datetime.now():%Y-%m-%d %H:%M}",
      f"Leads = {'calls + forms: ' + '; '.join(ctx.lead_names) if ctx.lead_names else 'primary conversions (metrics.conversions)'}", f"Extra signals (not leads): {'; '.join(ctx.extra_names) or 'none'}", "=" * 100, "", "SUMMARY", "")
    summary = [["0 Delivery", s0[0], s0[1], "Active, approved, site up", s0[2]],
               ["1 Lead actions", s1[0], s1[1], "Same actions both periods", s1[2]],
               ["2 Funnel math", s2[0], s2[1], "-", s2[2]],
               ["3 Reach (IS)", s3[0], s3[1], "IS and abs top IS stable", s3[2]],
               ["3b Changes", s3b[0], s3b[1], "No bid/budget/URL edits", s3b[2]],
               ["4 CTR", s4[0], s4[1], "Own history + peers", s4[2]],
               ["5 CPC / bids", s5[0], s5[1], "Baseline CPC", s5[2]],
               ["6 Own negatives", s6[0], s6[1], "No converting term blocked", s6[2]],
               ["7 Page / device", s7[0], s7[1], "CVR stable per device/page", s7[2]],
               ["8 Season / noise", s8[0], s8[1], "Weekday norm, YoY", s8[2]]]
    summary = [[r[0], r[1], (r[2][:105] + "...") if len(r[2]) > 108 else r[2], r[3], r[4]] for r in summary]
    P(table(summary, ["Stage", "Status", "Fact", "Reference", "Verdict"]), "")
    P("DETAIL", "", "-" * 100)
    for title, st in [("0  DELIVERY (paused / budget / disapproved / site)", s0), ("1  LEAD ACTIONS (calls + forms; changes in which actions count)", s1)]:
        P(f"[{st[0]}] {title}", *st[3], "")
    P(f"[{s2[0]}] 2  FUNNEL MATH (account level)", *s2[3], "", *camp_lines, "")
    P("   DRILL-DOWN: ad groups and keywords", *drill_lines, "")
    P(f"[{s3[0]}] 3  REACH: impression share, lost IS, bid strategy", *s3[3], "")
    P(f"[{s3b[0]}] 3b CHANGE HISTORY (what we changed, last 30 days only)", *s3b[3], "")
    P(f"[{s4[0]}] 4  CTR", *s4[3], "")
    P(f"[{s5[0]}] 5  CPC AND BIDS", *s5[3], "")
    P(f"[{s6[0]}] 6  OWN NEGATIVES vs CONVERTING TERMS", *s6[3], "")
    P(f"[{s7[0]}] 7  LANDING PAGE / DEVICE / URL CHANGES", *s7[3], "")
    P(f"[{s8[0]}] 8  WEEKDAY / YEAR-ON-YEAR / NOISE", *s8[3], "")
    text = "\n".join(ctx.out)
    print(text)
    rep = REPO / "clients" / ctx.slug / "reports"
    rep.mkdir(parents=True, exist_ok=True)
    (rep / f"lead_drop_diagnosis_{ctx.today}.log").write_text(text + "\n")


if __name__ == "__main__":
    main()
