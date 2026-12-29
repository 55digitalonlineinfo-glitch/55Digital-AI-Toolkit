---
description: Monthly client report as a self-contained HTML page - one layout for online shops, one for lead generation
---

# /55-monthly-report <client-slug> [YYYY-MM]

Build the monthly report for **$ARGUMENTS**. Reply in the user's language. Default month: the previous calendar month.
Read-only against every ad and analytics account.

## Step 1 - Pick the report type
`business_type` in clients.json: `ecommerce` -> `scripts/report_ecomm.py`, otherwise `scripts/report_leadgen.py`.

## Step 2 - Pull the data
`.venv/bin/python3 scripts/monthly_report_data.py <slug> --month YYYY-MM`
GA4 sections (sources, funnel, products) need `ga4_property_id` in clients.json. If GA4 fails, say so and go on.

## Step 3 - Settings (first time only, confirm with the user)
Optional `"report"` object in the client's clients.json entry:

| Key | Meaning |
|---|---|
| `color`, `logo` | brand colour `#rrggbb`, image path - take both from the client's website |
| `labels` | translation file, see Step 5 |
| `agency` | name shown in the footer |
| `count` | lead gen: `primary` (default) or `all` conversions |
| `exclude_actions` | lead gen: action names that are not leads |
| `purchase_actions` | shop: action names that are orders (default: primary PURCHASE actions) |

Lead gen: list the conversion actions from the data file and ask which are real contacts. Page views, "get directions"
and a GA4 copy of an action Google Ads already counts are not leads.

## Step 4 - Notes for the month (ask, never invent)
`clients/<slug>/reports/report_data/notes_YYYY-MM.json`, every key optional:
`headline`, `conclusions[{t,x}]`, `next_steps[{t,x}]`, `updated`,
`auction[{domain,is,is_prev,top}]` (from a Google Ads Auction Insights export the user provides),
and for shops `store{revenue,orders,revenue_prev,orders_prev}` (the shop's own totals),
`other_spend[{name,spend,spend_prev}]` (Meta and others), `margin` (percent, only if the user gives it).
Draft conclusions from the data file only, and show them to the user before building.

## Step 5 - Language
For a non-English client: build once with `--labels-template clients/<slug>/report_labels.json`, translate the values
(keep `{placeholders}` as they are, set `lang` and the number separators), add
`"labels": "clients/<slug>/report_labels.json"` to the settings, build again.

## Step 6 - Build and check
```
.venv/bin/python3 scripts/report_ecomm.py <slug>        # or report_leadgen.py
.venv/bin/python3 scripts/report_check.py clients/<slug>/reports/<slug>.html --shots clients/<slug>/reports/shots
```
The check must print `FAILS: 0`. Look at the screenshots. Compare spend, clicks and results with the Google Ads
interface for the same dates, and tell the user any gap.

To see the layout without an account: `.venv/bin/python3 scripts/report_ecomm.py --example` (or `report_leadgen.py`).

## Rules
The file holds client data: do not upload or send it unless asked, and only to a protected location.
