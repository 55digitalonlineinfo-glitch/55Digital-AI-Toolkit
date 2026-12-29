---
description: Answer a GA4 question in plain language from 40+ predefined reports (acquisition, retention, engagement, conversion, ecommerce). Read-only
---

Answer a GA4 question for client **$1** (rest of the arguments is the natural-language question, e.g. "how's the purchase path looking?", "top products this month", "where's our traffic coming from"). Read-only - this never writes to the account. 43 reports total across 6 categories.

## Step 1 - Map the question to a report
Run `.venv/bin/python3 scripts/ga4_reports.py list --client $1` to see the reports available for this client (ecommerce-only reports are hidden automatically for non-ecommerce clients). Match the user's question to the closest report name:

**Acquisition** - "where's traffic coming from" / "channels" → `acquisition_channels` · exact source/medium → `source_medium` · named campaigns → `campaign_performance` · "what got them here originally" (first-touch) → `first_touch_channels` · by country → `country_breakdown` · by language → `language_breakdown`

**Retention** - "retention" / "new vs returning" → `new_vs_returning` · "do returning visitors engage more" → `returning_user_engagement`

**Engagement** - landing pages that convert → `top_landing_pages` · most-viewed pages → `top_pages` · mobile vs desktop → `device_breakdown` · browser issues → `browser_breakdown` · OS → `os_breakdown` · where customers are (city) → `geo_breakdown` · best time to run ads (hour) → `hourly_pattern` · best day of week → `day_of_week_pattern` · trend over time → `daily_trend` · what events fire → `conversion_events` · engagement/bounce by channel → `engagement_by_channel` · worst-performing pages → `high_bounce_landing_pages`

**Conversion** - which channel lands on which page → `landing_page_channel_mix` · conversion rate per page → `conversion_rate_by_page` · lead form funnel → `lead_funnel` · phone/email/social clicks → `contact_clicks`

**Ecommerce (ecommerce clients only)** - "purchase path" / "funnel" / "where do people drop off" → `purchase_funnel` (or `ecommerce_funnel_by_channel` for the channel-level cut) · "top products" / "best sellers" → `top_products` (or `top_products_by_units` for units instead of revenue) · "what do people look at but not buy" → `most_viewed_products` or `product_view_to_cart_rate` · per-product conversion → `product_purchase_to_view_rate` · categories → `product_categories` · cart abandonment → `cart_abandonment` · revenue by channel/source/page/device/country/day/new-vs-returning → `revenue_by_channel` / `revenue_by_source_medium` / `revenue_by_landing_page` / `revenue_by_device` / `revenue_by_country` / `revenue_by_day_of_week` / `revenue_by_new_vs_returning` · "AOV" / "average order value" → `aov_trend` · ecommerce conversion rate over time → `ecommerce_conversion_rate_trend` · items per order → `average_items_per_order`

If nothing matches well, run `list` output and pick the closest - don't guess a report name that isn't in the list. `lead_funnel` and `contact_clicks` filter to a fixed set of common event names (`form_start`, `generate_lead`, `click_tel`, etc.) - if a client uses a differently-named event, note in your answer that it may be missing and check `conversion_events` for the account's actual event names.

## Step 2 - Run it
`.venv/bin/python3 scripts/ga4_reports.py run $1 <report_name> [--days N] [--limit N]`

Default lookback is 30 days - use a longer window (`--days 90`) if the question implies a trend ("this quarter", "over time") or the client is low-traffic and 30 days would be too thin a sample.

## Step 3 - Answer with commentary, not just the table
Don't just paste the raw output. Lead with the direct answer to what was asked, then show the numbers, then add 1-3 sentences of commentary - what's notable, what's a concern, what's worth a follow-up action. Reference specific rows/numbers from the output, not generic observations. If a number looks like it needs Ads-side context (e.g. a channel's conversions look low - is that a GA4 attribution gap or a real problem?), say so rather than overclaiming certainty from GA4 data alone.

If the client's `ga4_property_id` isn't set in `clients.json`, the script will say so - don't try to guess a property ID.
