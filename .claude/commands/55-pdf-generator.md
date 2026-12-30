---
description: Build a client-branded PDF (audit, campaign summary, work summary, tracking explainer, feed, policy, CRO)
---

# /55-pdf-generator <client-slug> [what the PDF is about]

Generate a client PDF for **$ARGUMENTS**. Reply in the user's language.

Read `system-prompts/frameworks/pdf-design-guidelines.md` before building.

## Step 0 - Decide, ask only what is missing
1. What it is (see the table below).
2. The report language (the client's landing page language; default English).
3. Data period.

## Step 1 - Pick the renderer
| PDF | Command | Example spec |
|---|---|---|
| Full account audit (after /55-google-ads-audit) | `.venv/bin/python3 scripts/audit_report_pdf.py <spec.json> --out <file.pdf>` | `scripts/assets/audit_spec.example.json` |
| One campaign summary | `.venv/bin/python3 scripts/campaign_summary_pdf.py <spec.json>` | `scripts/assets/campaign_summary_spec.example.json` |
| "What we did" with before/after screenshots | `.venv/bin/python3 scripts/work_summary_pdf.py <spec.json>` | `scripts/assets/work_summary_spec.example.json` |
| Server-side tracking explainer | `.venv/bin/python3 scripts/tracking_summary_pdf.py <spec.json>` | `scripts/assets/tracking_spec.example.json` |
| Strategy, review or budget plan (any block layout) | `.venv/bin/python3 scripts/strategy_pdf.py <spec.json>` | `scripts/assets/strategy_spec.example.json` |
| Keyword Planner research (search demand) | `.venv/bin/python3 scripts/keyword_research_pdf.py <spec.json>` | `scripts/assets/keyword_research_spec.example.json` |
| Keywords set up in the account, by cluster | `.venv/bin/python3 scripts/keyword_clusters_pdf.py <spec.json>` | `scripts/assets/keyword_clusters_spec.example.json` |
| Store orders by traffic source with ROAS | `.venv/bin/python3 scripts/sales_by_source_pdf.py <spec.json>` | `scripts/assets/sales_by_source.example.json` |
| Meta Ads spend day by day | `.venv/bin/python3 scripts/meta_daily_cost_pdf.py <spec.json>` | `scripts/assets/meta_daily.example.json` |
| Feed titles and descriptions | `scripts/feed_report_pdf.py` | see /55-feed-title-optimizer |
| Merchant policy check | `scripts/policy_report_pdf.py` | see /55-merchant-policy-check |
| CRO audit | `scripts/cro_report_pdf.py` | see /55-cro-audit |

Do not hand-write a new HTML/PDF generator when one of these fits.

## Step 2 - Brand and data
- Colours, font and logo from the client's own website. No agency branding.
- Numbers only from the Google Ads / GA4 / Merchant APIs (read-only). Save the raw pull next to the spec.
- Images: only real client photos, screenshots and ad creatives.
- Keep specs and PDFs in `clients/<slug>/reports/` (gitignored).

## Step 3 - Build and check
1. Copy the example spec, replace EVERY value, build.
2. On macOS look at every page in `qa/pageN.png`; elsewhere open the PDF. Fix clipped, empty or overflowing pages.
3. Numbers on the cover must equal numbers inside.
4. Tell the user the path, page count and what each page shows.

## Rules
Never upload or send a PDF unless asked. Never invent a number, date or cause.
