#!/usr/bin/env python3
"""
monthly_report_data.py - pull everything a monthly client report needs, in one read-only run.

What it does
    Google Ads: totals for the last 7 months, conversions by action (with category), and for the
    target month and the one before it: campaigns (with impression-share loss), top 40 keywords,
    devices, hour of day and day of week.
    GA4 (only if clients.json has "ga4_property_id"): channels, key events by channel and, for
    ecommerce, the purchase funnel and top products.
    Saves one JSON file, so every number in the report comes from the same verified snapshot.

Usage
    python3 scripts/monthly_report_data.py <client_slug> [--month YYYY-MM] [--no-ga4]
    Default month: the previous calendar month.
    Output: clients/<slug>/reports/report_data/report_data_YYYY-MM.json

Setup: google-ads.yaml in the repo root and the client in clients.json. Never changes the account.
"""
import argparse
import calendar
import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from client_registry import resolve  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def month_range(month):
    y, m = map(int, month.split("-"))
    return f"{month}-01", f"{month}-{calendar.monthrange(y, m)[1]:02d}"


def shift(month, k):
    y, m = map(int, month.split("-"))
    y, m0 = divmod(y * 12 + m - 1 + k, 12)
    return f"{y}-{m0 + 1:02d}"


def ads_data(client, month):
    from google.ads.googleads.client import GoogleAdsClient
    svc = GoogleAdsClient.load_from_storage(str(ROOT / client.get("credentials_file", "google-ads.yaml"))).get_service("GoogleAdsService")
    cid = client["customer_id"]

    def q(sql):
        return list(svc.search(customer_id=cid, query=sql))

    months = {}
    for k in range(-6, 1):
        key = shift(month, k)
        d1, d2 = month_range(key)
        where = f"segments.date BETWEEN '{d1}' AND '{d2}'"
        rec = {"cost": 0.0, "clicks": 0, "impr": 0, "conv": 0.0, "all_conv": 0.0, "value": 0.0,
               "is": None, "lost_budget": None, "lost_rank": None, "actions": []}
        for x in q(f"SELECT metrics.cost_micros, metrics.clicks, metrics.impressions, metrics.conversions, "
                   f"metrics.all_conversions, metrics.conversions_value, metrics.search_impression_share, "
                   f"metrics.search_budget_lost_impression_share, metrics.search_rank_lost_impression_share "
                   f"FROM customer WHERE {where}"):
            m = x.metrics
            rec.update(cost=m.cost_micros / 1e6, clicks=m.clicks, impr=m.impressions, conv=m.conversions,
                       all_conv=m.all_conversions, value=m.conversions_value, **{
                           "is": m.search_impression_share, "lost_budget": m.search_budget_lost_impression_share,
                           "lost_rank": m.search_rank_lost_impression_share})
        for x in q(f"SELECT segments.conversion_action_name, segments.conversion_action_category, metrics.conversions, "
                   f"metrics.all_conversions, metrics.conversions_value, metrics.all_conversions_value FROM customer WHERE {where}"):
            m = x.metrics
            if m.all_conversions or m.conversions:
                rec["actions"].append({"name": x.segments.conversion_action_name,
                                       "category": x.segments.conversion_action_category.name,
                                       "conv": m.conversions, "all": m.all_conversions,
                                       "value": m.conversions_value, "all_value": m.all_conversions_value})
        months[key] = rec

    periods = {}
    for label, key in (("cur", month), ("prev", shift(month, -1))):
        d1, d2 = month_range(key)
        where = f"segments.date BETWEEN '{d1}' AND '{d2}'"
        p = {"campaigns": {}, "keywords": [], "devices": {}, "hours": []}
        for x in q(f"SELECT campaign.name, campaign.advertising_channel_type, metrics.cost_micros, metrics.clicks, "
                   f"metrics.impressions, metrics.conversions, metrics.all_conversions, metrics.conversions_value, "
                   f"metrics.search_impression_share, metrics.search_budget_lost_impression_share, "
                   f"metrics.search_rank_lost_impression_share FROM campaign WHERE {where} AND metrics.impressions > 0"):
            m = x.metrics
            p["campaigns"][x.campaign.name] = {
                "name": x.campaign.name, "type": x.campaign.advertising_channel_type.name, "cost": m.cost_micros / 1e6,
                "clicks": m.clicks, "impr": m.impressions, "conv": m.conversions, "all_conv": m.all_conversions,
                "value": m.conversions_value, "is": m.search_impression_share,
                "lost_budget": m.search_budget_lost_impression_share, "lost_rank": m.search_rank_lost_impression_share,
                "actions": []}
        for x in q(f"SELECT campaign.name, segments.conversion_action_name, segments.conversion_action_category, "
                   f"metrics.conversions, metrics.all_conversions, metrics.conversions_value, metrics.all_conversions_value "
                   f"FROM campaign WHERE {where}"):
            c = p["campaigns"].get(x.campaign.name)
            m = x.metrics
            if c and (m.all_conversions or m.conversions):
                c["actions"].append({"name": x.segments.conversion_action_name,
                                     "category": x.segments.conversion_action_category.name,
                                     "conv": m.conversions, "all": m.all_conversions,
                                     "value": m.conversions_value, "all_value": m.all_conversions_value})
        p["campaigns"] = sorted(p["campaigns"].values(), key=lambda c: -c["cost"])
        for x in q(f"SELECT ad_group_criterion.keyword.text, ad_group_criterion.keyword.match_type, campaign.name, "
                   f"metrics.clicks, metrics.conversions, metrics.all_conversions, metrics.conversions_value, metrics.cost_micros "
                   f"FROM keyword_view WHERE {where} AND metrics.clicks > 0 ORDER BY metrics.cost_micros DESC LIMIT 40"):
            m = x.metrics
            p["keywords"].append({"kw": x.ad_group_criterion.keyword.text, "match": x.ad_group_criterion.keyword.match_type.name,
                                  "campaign": x.campaign.name, "clicks": m.clicks, "conv": m.conversions,
                                  "all_conv": m.all_conversions, "value": m.conversions_value, "cost": m.cost_micros / 1e6})
        for x in q(f"SELECT segments.device, metrics.cost_micros, metrics.clicks FROM customer WHERE {where}"):
            d = p["devices"].setdefault(x.segments.device.name, {"cost": 0.0, "clicks": 0, "actions": []})
            d["cost"] += x.metrics.cost_micros / 1e6
            d["clicks"] += x.metrics.clicks
        for x in q(f"SELECT segments.device, segments.conversion_action_name, segments.conversion_action_category, "
                   f"metrics.conversions, metrics.all_conversions FROM customer WHERE {where}"):
            d = p["devices"].get(x.segments.device.name)
            if d is not None:
                d["actions"].append({"name": x.segments.conversion_action_name,
                                     "category": x.segments.conversion_action_category.name,
                                     "conv": x.metrics.conversions, "all": x.metrics.all_conversions})
        for x in q(f"SELECT segments.day_of_week, segments.hour, segments.conversion_action_name, "
                   f"segments.conversion_action_category, metrics.conversions, metrics.all_conversions "
                   f"FROM customer WHERE {where}"):
            if x.metrics.all_conversions or x.metrics.conversions:
                p["hours"].append({"day": x.segments.day_of_week.name, "hour": x.segments.hour,
                                   "name": x.segments.conversion_action_name,
                                   "category": x.segments.conversion_action_category.name,
                                   "conv": x.metrics.conversions, "all": x.metrics.all_conversions})
        periods[label] = p
    return months, periods


def ga4_data(client, month):
    """Channel, funnel and product numbers from the GA4 Data API (read-only)."""
    import requests
    from ga4_reports import GA4_DATA_API, get_credentials
    headers = {"Authorization": f"Bearer {get_credentials().token}"}
    pid = client["ga4_property_id"]
    shop = client.get("business_type") == "ecommerce"

    def run(key, dims, mets, event_filter=None, limit=50):
        d1, d2 = month_range(key)
        body = {"dateRanges": [{"startDate": d1, "endDate": d2}], "dimensions": [{"name": d} for d in dims],
                "metrics": [{"name": m} for m in mets], "limit": limit,
                "orderBys": [{"desc": True, "metric": {"metricName": mets[0]}}]}
        if event_filter:
            body["dimensionFilter"] = {"filter": {"fieldName": "eventName", "inListFilter": {"values": event_filter}}}
        r = requests.post(f"{GA4_DATA_API}/properties/{pid}:runReport", headers=headers, json=body, timeout=60)
        if r.status_code != 200:
            raise RuntimeError(f"GA4 API error {r.status_code}: {r.text[:300]}")
        return [([v["value"] for v in row.get("dimensionValues", [])], [float(v["value"]) for v in row.get("metricValues", [])])
                for row in r.json().get("rows", [])]

    out = {}
    for label, key in (("cur", month), ("prev", shift(month, -1))):
        g = {}
        mets = ["sessions", "keyEvents"] + (["purchaseRevenue", "ecommercePurchases"] if shop else [])
        g["channels"] = [{"channel": d[0], "sessions": v[0], "key_events": v[1],
                          "revenue": v[2] if shop else 0, "purchases": v[3] if shop else 0}
                         for d, v in run(key, ["sessionDefaultChannelGroup"], mets)]
        g["events"] = [{"event": d[0], "channel": d[1], "count": v[0]}
                       for d, v in run(key, ["eventName", "sessionDefaultChannelGroup"], ["keyEvents"], limit=200) if v[0]]
        if shop:
            steps = ["session_start", "view_item", "add_to_cart", "begin_checkout", "purchase"]
            found = {d[0]: v[0] for d, v in run(key, ["eventName"], ["totalUsers"], event_filter=steps)}
            g["funnel"] = [{"step": s, "users": found.get(s, 0)} for s in steps]
            g["products"] = [{"name": d[0], "revenue": v[0], "qty": v[1]}
                             for d, v in run(key, ["itemName"], ["itemRevenue", "itemsPurchased"], limit=10)]
        out[label] = g
    return out


def main():
    ap = argparse.ArgumentParser(description="Read-only data pull for a monthly client report")
    ap.add_argument("slug")
    ap.add_argument("--month", default=f"{date.today().replace(day=1) - timedelta(days=1):%Y-%m}")
    ap.add_argument("--no-ga4", action="store_true")
    a = ap.parse_args()
    client = resolve(a.slug)
    months, periods = ads_data(client, a.month)
    out = {"slug": a.slug, "month": a.month, "currency": client.get("currency", ""), "months": months, "periods": periods}
    if client.get("ga4_property_id") and not a.no_ga4:
        try:
            out["ga4"] = ga4_data(client, a.month)
        except Exception as e:  # noqa: BLE001 - the report still builds without GA4
            print(f"WARNING: GA4 data skipped: {e}")
    dest = ROOT / "clients" / a.slug / "reports" / "report_data" / f"report_data_{a.month}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"saved {dest} ({dest.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
