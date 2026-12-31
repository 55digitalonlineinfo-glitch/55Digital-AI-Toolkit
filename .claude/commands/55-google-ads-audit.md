---
description: Full read-only Google Ads account audit (20 sections, every checklist item Pass/Fail/N/A/Manual) from the PPC audit agent prompt, with fix summary first, then the full per-item table
---

Run a full Google Ads account audit for client **$1** (optional extra args: `$2` = lookback days, default 90).

## Setup

1. Resolve `$1` in `scripts/client_registry.py` (customer ID, country, timezone, `ga4_property_id`, `merchant_center_id`). If the slug is unknown, list valid slugs and stop.
2. Read `clients/$1/client-brief.md` (business type: Ecomm or Lead Gen, goals, brand terms, exceptions). Items tagged **(Ecomm)** or **(Lead Gen)** in the checklist apply only to that type; mark the others N/A, except on Lead Gen accounts (next two points).
   - **Lead Gen: leave ecommerce-only points out completely (user, 2026-12-31).** No rows, no N/A rows, no mention in the chat, .md or PDF for: sections 7 (Merchant Center), 8 (Product Feeds) and 17 (Shopping Campaigns); every item tagged **(Ecomm)** in the checklist; product price vs competitors; ecommerce events and the nCAC/LTV report in GA4; feed-only asset groups (section 18); dynamic ads product IDs (section 19). This overrides "one row per checklist item" and "mark N/A".
   - **Do not drop anything a Lead Gen account needs by mistake.** Keep all lists (Customer Match, remarketing/audience lists, shared negative lists, placement exclusion lists), every output list (fix summary, what is working, action checklist, manual verification, all failed items, pick list), every **(Lead Gen)** item and every untagged item. When unsure whether a point is ecommerce-only, keep it. Ecomm accounts are unchanged.
3. Read the checklist below (sections 1-20). Also read `system-prompts/frameworks/core-ppc-reasoning.md` for judgement rules.
4. Use `docs/gaql-examples.md` for query patterns.

## Data rules

- Library `google-ads` Python (gRPC), `GoogleAdsClient.load_from_storage("google-ads.yaml")`. Never REST, never expose credentials.
- Query the client customer ID (no dashes), never the MCC.
- Explicit `segments.date BETWEEN 'YYYY-MM-DD' AND 'YYYY-MM-DD'`, never `DURING`.
- Put the queries in one script in the scratchpad, not in the repo. Header comment (purpose, setup, changelog) on any script that is kept.
- Items the API cannot answer (GA4 Admin, Clarity, Merchant Center UI, PageSpeed, Search Console, Scripts, auto-apply settings, Consent Mode) are **Manual**. Use the GA4 and Merchant scripts when the registry has IDs (`scripts/ga4_reports.py`, `scripts/merchant_review.py`). Never silently mark a Manual item Pass.
- Respect the client brief: documented exceptions are not fails, and campaigns the brief says to leave out of the output are not mentioned.
- **Conversion tracking (section 2) - read what bidding really uses, not just `primary_for_goal`.** Query `conversion_action` with `origin`, `type`, `category`, `primary_for_goal`, `counting_type`, AND `customer_conversion_goal` (`category`, `origin`, `biddable`; `campaign_conversion_goal` for campaign overrides). Bidding uses only primary actions inside BIDDABLE category x origin goals. A primary action in a non-biddable goal only fills the Conversions column, it does not steer bidding, so never write "Smart Bidding chases N primary actions" from the primary count alone. Report both: how many are primary, which of them are in biddable goals, and the gap between primary conversions and the main conversion (e.g. 300 primary conversions vs 60 purchases).
- **Three checks added 2026-12-29, all in the checklist below, never skip them:** (1) call conversions wired to an existing action (section 2: account `call_reporting_setting.call_conversion_action` resolves, call assets, 0 conversions despite calls = Fail); (2) expired sitelinks/callouts/promotions with an end date in the past still ENABLED = Fail, Low priority (account hygiene, not critical: they no longer serve), fix by PAUSING them (section 16); (3) assets make sense per campaign (sitelinks, callouts, snippets, promotions, call, price: right theme, market, landing page, no leftover seasonal offers; section 16).
- **Search Partners (section 4, Networks): compare SEARCH vs SEARCH_PARTNERS over ALL TIME (from 2019) and the audit window, with cost per conversion AND conversion count side by side**, per campaign and account-wide; details in the checklist below.
- **Ads, assets and keywords: analyse only ACTIVE objects (campaign, ad group and the ad/asset itself ENABLED). Paused items are not ongoing, so they never count as findings (strength, freshness, policy flags, counts, expired assets), unless they are a seasonal set explicitly due to return (e.g. Christmas switch-back).**
- **Display (section 19) and YouTube (section 20) are one row per sub-item (see the checklist below), never one merged row.** Run the listed queries (frequency caps, placement report, exclusions at campaign and account level, devices, freshness, policy flags, bidding, inventory control); quote real numbers per row.
- **Google-hosted actions cannot be switched to Secondary** (`origin` = GOOGLE_HOSTED, YOUTUBE_HOSTED, CALL_FROM_ADS, STORE, APP_STORE; e.g. YouTube follow-on views, Calls from ads, store visits). Mark them as such and propose the goal-level `biddable` flag (customer or campaign conversion goals) instead of a Secondary change. Only WEBSITE-origin actions (tag, GA4 import, website call) can be set to Secondary.
- Device, ad-schedule and audience bid adjustments are ignored by Smart Bidding (Max Conversions / Max Conversion Value without a CPA/ROAS target); check `campaign.bidding_strategy_type` before recommending them, they only work on Manual CPC (or adjust the target on tCPA/tROAS).
- Reports count ALL conversions (`all_conv`), never primary vs secondary only. But value/ROAS and cost per purchase are quoted from the primary purchase action; the "All conversions" value is never a ROAS source and secondary event values (`view_item`, `add_to_cart`, `begin_checkout`) are NOT a fail (Google's standard events carry value).
- **Ecomm: server-side tagging and the three purchase variants (new to web, first click buy, repeating) are a Low "recommended, not required" item**, never High/Medium. Secondary purchase variants are analytics, not duplication; fail only for more than one PRIMARY purchase action. A gap between Ads and shop orders up to ~25-30% is not a finding; explain it: the shop (e.g. WooCommerce) source cookie is session-based and dies with the session, so a Monday ad click followed by a Wednesday organic/direct purchase is organic in the shop but Google Ads in Ads (Ads credits the earlier click inside its window).
- **Ecomm scaling order is Shopping/PMax feed only first, then Search**; "Search before PMax" applies to Lead Gen only. Query overlap counts only for Search vs Search; Shopping/PMax vs Search and branded-vs-generic PMax are not fails.
- **Never recommend uncapped Maximize Conversions / Conversion Value to fix low volume.** Without a target CPCs can jump (e.g. 4x higher without a target than with one). Keep the target as guardrail and move it in 10-15% steps; if removal is ever proposed, label it risky and require a daily budget cap, a bid limit where available (PMax has none), a 7-day check and rollback, as a client-approved test only. Prefer consolidating campaigns for volume.
- **ROAS/CPA targets need the client's breakeven.** Delivered ROAS below target is a note. Ask for breakeven ROAS (margin after goods, delivery, fees, returns; 1 / margin); cold generic/PMax traffic runs lower than brand and may still be profitable. Never write "lower the target to X" before breakeven is known; write the question plus an if/then (if breakeven is X, keep/lower/raise to Y), status Manual.
- **Brand is a client decision.** Never write "raise brand CPC / Target IS" as a fix. Ask whether the client wants maximum brand, propose a with-brand vs without-brand test (check organic takeover), check competitor pressure (brand stays on if competitors bid on it), ask about resellers/partners and their margin vs ours (keep brand if our margin is higher). Measure the real click-to-purchase lag with `segments.conversion_lag_bucket` before advising on the click-through window.
- Do not use the em dash anywhere. Use a short hyphen.

## Checklist (sections 1-20)

The single source of truth for what to check. Items marked **(Ecomm)** or **(Lead Gen)** apply only to that business type. Where the API cannot answer, the item says **Manual check**: ask for access rather than guessing. Write one row per item, and before closing the findings table re-read each section and match its items to your rows.

### 1. Account Structure & Scaling Strategy

Evaluate top-down: does the structure show the most relevant ad to each query, and does budget follow performance? There is no single "correct" structure — judge whether *this* account's structure serves *its* goals.

- Ad groups with 15–20+ keywords, or products not isolated into their own ad group/campaign → likely too broad. **Exception: a group of 15–20+ keywords is fine (Pass) when the keywords are very close to each other by category or theme (e.g. one product with word-order and synonym variants, such as "acme cooker" / "acme gas cooker"). Read the actual keyword list; fail only when the group mixes different products, intents or brand/generic/info terms.**
- Every active ad group has 2–3 active ads.
- tCPA campaigns with <30 conv/mo, or tROAS campaigns with <50 conv/mo → undersized for the strategy.
- Multi-country campaigns that should be split by country.
- Campaigns/ad groups limited by budget despite good performance.

**(Ecomm) Brand vs. non-brand shopping/search split**: branded campaigns should target branded terms only (own brand + products by brand) at high tROAS since branded traffic converts best; non-branded campaigns should exclude all brand terms and run at lower tROAS. Once branded click share is 70–80%, expand into phrase/exact non-brand search.

**Recommended scaling order (Lead Gen only; for Ecomm see the next paragraph)** for new or immature accounts: **Search (brand + geo-specific, non-self-brand product terms) → DSA → Performance Max → Display/YouTube.** Don't fund Display/YouTube/PMax before search has captured 60–80% of relevant click share — PMax in particular can spend on irrelevant queries with ad copy you can't fully control; use it to mine new keywords for standard Search campaigns rather than as a first move on a limited budget.

**(Ecomm) Scaling order is the reverse, never a fail for having Shopping/PMax ahead of Search.** A shop with a feed starts with **standard Shopping or PMax feed only**, then adds Search (brand, then generic), then DSA, Demand Gen/Display/YouTube. Do not flag "PMax gets more spend than Search" as a structure fail; judge PMax on its own ROAS against target and its brand exclusions.

**(Lead Gen)** Same principle applies: start with branded + geo-specific product terms (not just the company's own name), capture 80–90% click share before broadening to higher-funnel/generic terms, and only introduce DSA/PMax/Display/YouTube once search is optimized.

### 2. Attribution & Conversion Tracking

- **Primary conversion recording correctly.** `SELECT conversion_action.name, conversion_action.status, conversion_action.category FROM conversion_action` — confirm the purchase/lead action is `ENABLED` and actually has recent conversions (cross-check against `metrics.conversions` on the campaign report). Zero conversions on an enabled action = tracking is broken, not just quiet.
- **Check which goals are biddable before judging primary actions.** `SELECT customer_conversion_goal.category, customer_conversion_goal.origin, customer_conversion_goal.biddable FROM customer_conversion_goal` (and `campaign_conversion_goal`). Only primary actions in biddable goals drive bidding; others just fill the Conversions column. Google-hosted actions (`conversion_action.origin` = YOUTUBE_HOSTED, GOOGLE_HOSTED, CALL_FROM_ADS, STORE, APP_STORE) cannot be changed to Secondary: use the goal's biddable flag instead.
- **Only one primary action, correctly counted.** `conversion_action.primary_for_goal` should be true only for the main goal. **(Ecomm)** count every purchase (`counting_type = MANY_PER_CLICK` / every transaction is incremental revenue). **(Lead Gen)** count once per lead (`ONE_PER_CLICK`) to avoid inflating results with duplicate submissions from the same person.
- **Event values are not a fail.** Google's recommended GA4 ecommerce events (`add_to_cart`, `begin_checkout`, `add_payment_info`, ...) carry `items`, `value` and `currency` by design, and `view_item` value does not count as revenue. Secondary actions never steer bidding and only appear in the "All conversions" column. Do not recommend stripping values from them. Instead, in the Finding state that ROAS/value must be read from the primary purchase action only and that the "All conversions" value is not a ROAS source.
- **(Ecomm) Server-side tracking and purchase segments are a recommendation, not a requirement.** Check (a) whether server-side tagging exists (conversion actions named/typed as server-side, `ServerSide - ...` actions, or the client's GTM server container; otherwise Manual) and (b) whether three secondary purchase-type actions exist for analysis: first purchase new to web (new customer), first-click buy, repeating purchase (returning customer). Present = Pass and name them. Missing = Fail, **Low priority, worded "recommended, not required"** with the benefit (new vs returning split, server vs browser comparison, better matching). Never a High or Medium item.
- **Several purchase actions are fine when only one is primary.** Secondary purchase variants (server-side copy, GA4 import, new/returning segments) are analytics and not a duplication fail. Fail only if more than one purchase action is PRIMARY (the same order counted twice in bidding), or a primary action fires twice per order. A gap between Ads-attributed and shop orders up to ~25-30% is normal and is not a finding by itself. Explain it in the Finding: Google Ads credits a purchase to a click inside the attribution window (data-driven, cross-device, view-through), while the shop's own source data is usually session-based. WooCommerce's order attribution cookie dies with the session, so a person who clicked an ad on Monday and bought from organic or direct on Wednesday shows as organic/direct in the shop but as Google Ads in Ads. When comparing, state the shop's attribution method (WooCommerce native vs first-touch plugin vs GA4) and expect Ads to show more than the shop's last-session source.
- **Call conversions are wired to the right action (otherwise ad calls can go uncounted for months).** (a) `SELECT customer.call_reporting_setting.call_reporting_enabled, customer.call_reporting_setting.call_conversion_reporting_enabled, customer.call_reporting_setting.call_conversion_action FROM customer` - the `call_conversion_action` must be an existing ENABLED `conversion_action` (resource name resolves in `conversion_action`, origin CALL_FROM_ADS for ad calls); a dangling ID (e.g. `conversionActions/<id>`) = Fail, ad calls are silently never credited. (b) `asset.call_asset.call_conversion_action` / `call_conversion_reporting_state` on every call asset: `USE_ACCOUNT_LEVEL_CALL_CONVERSION_ACTION` must resolve to (a), a resource-level override must point to an existing action. (c) The "Calls from ads" and "Calls from website" (phone-number click / WEBSITE call) actions exist, are ENABLED and sit in the goal the campaigns actually use (`customer_conversion_goal` / `campaign_conversion_goal`, custom goals included). (d) Cross-check: call assets or `metrics.phone_calls` > 0 while the call action has 0 all_conversions for the whole window = Fail (state the call count and the 0). Fix = set the account call conversion action to the existing CALL_FROM_ADS action and add it to the custom goal if one is used.
- **Secondary goals are tracked** (add-to-cart, checkout, phone calls, form submissions, chat, other higher-intent actions relevant to the business) and are all set to **Secondary**, not Primary, in `conversion_action.primary_for_goal`.
- **(Ecomm) New-value reporting isn't inflating ROAS.** Check "Customer Acquisition" new-customer value in the campaign view (segment by New vs. Returning customer + "New customer lifetime value" metric) if customer lists are uploaded — Google auto-assigns a value to new customers that can distort reported ROAS. Not a fail by itself, but flag if it's materially inflating numbers the client is using to judge performance.
- **New vs. repeat customers separated**, with a target new-customer CAC (nCAC) set relative to LTV × margin (e.g. LTV USD 300 @ 50% margin → target nCAC ≤ USD 150). Flag if this segmentation isn't in place.
- **Attribution model**: `SELECT conversion_action.attribution_model_settings.attribution_model FROM conversion_action` — data-driven is the default expectation; a different model needs a stated reason to pass.
- **Attribution window sanity check**: measure the real click-to-purchase lag instead of guessing. `SELECT segments.conversion_lag_bucket, metrics.all_conversions FROM customer WHERE segments.conversion_action_name = '<primary purchase>' AND segments.date BETWEEN ...` and compare the share of purchases landing after the click-through window (`conversion_action.click_through_lookback_window_days`). Fail only when more than ~10% of purchases fall outside the window. Quote the measured shares in the Finding; never write "raise to 30 days" without that number. Fallback if the query is unavailable: Manual (Attribution > Path metrics).
- **(Lead Gen) Offline conversions analyzed and budget adjusted after import.** If the client runs GCLID-based offline conversion imports (lead → CRM outcome), check the imports are actually happening and that budget/bidding has been adjusted based on which channels/campaigns produce real (not just raw) leads.
- **Google Consent Mode** enabled where required (EU traffic). Manual check (Tools & Settings > Conversions > Status column).
- **Google Ads Scripts** installed and running without errors. Manual check (Scripts section isn't exposed via the standard API).

### 3. Account Settings

- Auto-apply recommendations: should be **off**. Read from the API (`recommendation_subscription`, 0 rows = Pass); Manual only if the query fails.
- Auto-applied assets (sitelinks/callouts/etc. generated automatically): should be **off**. Manual check (Assets > Account-level automated assets).
- Auto-tagging: `SELECT customer.auto_tagging_enabled FROM customer` — should be `true` unless there's a documented reason.
- Timezone and data-protection contact: confirm against client's actual location. Manual check (Admin > Account Settings).
- Tracking template includes UTMs for CRM attribution — `{lpurl}?utm_source=google&utm_medium=cpc&utm_campaign={campaignid}&utm_content={creative}&utm_term={keyword}` — check `campaign.tracking_url_template` / `customer.tracking_url_template`. This matters most for lead gen: it lets hidden form fields pass campaign/ad data into the CRM so sales can see which ad actually drove a lead.

### 4. Campaign Settings & Bid Strategy

`SELECT campaign.name, campaign.bidding_strategy_type, campaign.target_cpa.target_cpa_micros, campaign.target_roas.target_roas, campaign.campaign_budget, metrics.conversions FROM campaign WHERE segments.date BETWEEN 'X' AND 'Y'`

- **Location targeting** matches the client's actual service area; **Presence** targeting only (not "presence or interest") unless there's a reason to broaden.
- **Ad schedule bid adjustments**, if present, should be justified by data — pull hourly/day-of-week performance and check adjustments track it.
- **Bid strategy fit** — match strategy to conversion volume:

  | Strategy | Use when | Avoid when |
  |---|---|---|
  | Manual CPC | New account, no data, brand campaigns, <30 conv/mo | Smart bidding data already exists |
  | Maximize Clicks | Strong CVR, need traffic fast | Tight budget, need CPA/ROAS control |
  | Maximize Conversions | Converting well, need volume, <30 conv/mo, high seasonality | Efficiency matters more than volume |
  | Target CPA | ≥30 conv/mo, efficiency-focused | <30 conv/mo, volume-focused |
  | Target ROAS | ≥50 conv/mo with solid revenue data | Small budget, sparse conversion data |
  | Target Impression Share | Brand campaigns, must hold top slot | Non-brand |

  Flag any campaign on the wrong strategy for its volume, and any campaign capped by budget when performance justifies more spend.
- **Never judge a ROAS/CPA target without the client's breakeven.** Delivered ROAS under the campaign target is a note, not a fail. Ask for the breakeven ROAS (margin after cost of goods, delivery, payment fees and returns; breakeven ROAS = 1 / margin) and compare delivered ROAS to that number, not to the target. Prospecting and generic/cold-traffic campaigns (PMax generic, Shopping non-brand) always return less than brand and remarketing, so a lower ROAS there can still be profitable (for example 2.55 may pay if the margin is above 40%). Do not recommend lowering or raising a target until breakeven is known; status Manual with the question. Frame the proposal as: if breakeven is X, then keep/lower/raise the target to Y.
- **Is the tROAS/tCPA target itself the problem?** (one row only: tCPA/tROAS vs volume in section 1; do not repeat it here.) A target set too high throttles volume unnecessarily; too low starves the campaign of impressions. If performance recently dropped, check whether **avg. CPC also dropped** — a falling CPC can mean lower ad positions (lost auctions), which then depresses ROAS/conversions even though the target itself didn't change. Compare current CPC to the CPC during the account's best-performing period before concluding the target is wrong.
- **New-customer acquisition bidding** — check customer-acquisition value rules/goal if in use; recommend when ad-spend-to-total-sales correlation is weak.

### 5. Competitor Analysis

- **Competitors bidding on your keywords/brand** — Auction Insights (impression share, overlap rate, position above rate) plus [Google Ads Transparency Center](https://adstransparency.google.com/) to see competitor ad copy directly.
- Competitors using the client's brand name in their own ad copy — check via Transparency Center; may warrant a trademark complaint or defensive brand-bid increase.
- New competitors that have entered the market recently (new names in Auction Insights that weren't there historically).
- Existing competitors that have recently increased spend/bids (rising overlap rate / position-above rate / impression share in Auction Insights).
- Competitors that have recently launched a new offer/promotion (visible in their live ad copy via Transparency Center).
- **(Ecomm)** Client's pricing vs. competitors for the same/similar products — relevant if CPA/ROAS is weak despite a healthy account structure (a pricing problem can look like a PPC problem).

### 6. Google Analytics (GA4) — Manual check

Not exposed via the Google Ads API; verify directly in GA4 or via the client's GA4 Admin access:
- Run a full GA4 audit (e.g. the GA4 Audit Marketplace app) rather than checking items one by one where a tool can do it faster.
- **Microsoft Clarity installed** ([clarity.microsoft.com](https://clarity.microsoft.com/)) for session recordings/heatmaps — free, high-value signal for diagnosing landing page and conversion issues that GA4 numbers alone won't explain.
- Page view tracking fires on all key pages (Tag Assistant).
- Correct timezone and currency in Property Settings.
- GA4 ↔ Search Console and GA4 ↔ Google Ads links are active and pointed at the right accounts.
- Ads personalization and Google Signals enabled (14-month retention) — required for audience export and predictive audiences.
- **(Ecomm)** E-commerce events (view_item, add_to_cart, purchase) populate the Monetisation report with product-level detail, and roughly reconcile against backend order data.
- Self-referrals and payment-gateway domains **(Ecomm: PayPal, Stripe, etc.)** excluded from channel grouping — check Traffic Acquisition by Session source/medium.
- UTM parameters are lowercase, consistent, and don't misuse `medium=cpc` on non-search traffic (this misattributes paid social as Paid Search).
- Scroll-depth or other micro-conversion tracking, useful as a leading signal in low-conversion-volume accounts.
- **(Ecomm)** Build a custom Explore report for nCAC and LTV and use it to set/validate performance targets, not just gut-feel CPA goals.

### 7. Merchant Center (Ecomm) — Manual check

Not exposed via the Google Ads API; verify in Merchant Center:
- Domain claimed/verified, primary feed live, linked to the correct Google Ads account.
- **Feed update cadence** — website/product data refreshes at least hourly, Merchant Center re-fetches at least every 24h. Stale feeds cause price/availability mismatches and disapprovals.
- Diagnostics: disapproved and warning-status products each under ~10% of catalog.
- Product ratings live (if the client has 50+ reviews and isn't showing them, that's a gap).
- Shipping settings accurate per market.
- **Return settings** configured and accurate per market (return window, return method) — missing/incorrect return policy data causes disapprovals and hurts trust signals.
- Promotions added when the client is currently running any (Merchant Center Promotions, distinct from Ads promotion assets in §13).

### 8. Product Feeds (Ecomm)

- Titles 45–70 characters, with the single highest-converting keyword as early as possible — Google prioritizes roughly the first 70 characters on most surfaces. Cross-check "best-converting keyword" against the Search Terms report (§10) before rewriting, don't guess.
- Titles and descriptions include relevant keywords generically (not just the top converter) — review against the client's actual product vocabulary.
- Descriptions 500–1,000 characters, keyword-enriched in the first ~150 characters, but written for customers — informative and descriptive, not keyword-stuffed.
- Images meet Google's spec (no excessive text/watermarks, adequate resolution) — use the Diagnostics tab first, then spot-check top sellers manually.
- GTIN present on all products where obtainable.
- **`product_type`** (client's own taxonomy) is structured hierarchically and specifically (e.g. `Patio, Lawn & Garden > Outdoor Cooking > Outdoor Grills & Smokers > Charcoal Grills`, not `Grills > Outdoors`) — this is a **separate attribute** from Google's taxonomy below.
- **`google_product_category`** uses Google's own taxonomy, as specific as it allows (e.g. `Apparel & Accessories > Clothing > Baby & Toddler Clothing > Baby & Toddler Sleepwear`, not just `...Baby & Toddler Clothing`).
- `Brand` attribute populated on all products.
- Custom labels in use to segment Shopping/PMax campaigns by margin, season, bestseller status, etc.
- Reference: [Google Ads Shopping Feed Optimization Cheat Sheet](https://elemental-shawl-765.notion.site/Google-Ads-Shopping-Feed-Optimization-Cheat-Sheet-2e9eb8dac2f5817eadd3fc8e4ca2b787).

### 9. Audiences

- Customer Match lists present — note the account must qualify; if it doesn't, mark N/A rather than fail.
- Audience breadth beyond the basics: site visitors by recency window, cart/checkout abandoners, key on-site behaviors, predictive audiences (GA4).
- Irrelevant audiences targeted, or clearly relevant ones missing, in top campaigns.
- Buyer/visitor audiences added as **Observation** (not Targeting) where the goal is signal, not restriction — and any bid adjustments on those observed audiences make sense (not left at defaults, not arbitrarily aggressive).
- Underperforming audience segments that should be excluded or bid down.
- **(Ecomm)** If the client also runs Meta, check whether scaling Meta spend correlates with an increase in branded search traffic or returning-customer conversions in Google Ads — a sign Meta is driving upper-funnel awareness that Google Ads is harvesting rather than generating itself. Illustrative pattern: Meta budget doubles, Google Ads spend falls while its conversion value rises, and the growth comes from returning customers rather than new ones, which means last-click credits Google (especially branded search) for demand Meta created. Don't let the client cut Meta budget based on last-click Google ROAS alone without checking this split; server-side/edge tracking (e.g. a Tier 11-style setup) gives a cleaner read than GTM/cookie-based tracking here.

### 10. Keyword & Search Term Analysis

Pull with GAQL and analyze in Python rather than manual spreadsheets:

```sql
-- Keywords: spend, conversions, and QS in one pass
SELECT campaign.name, ad_group.name, ad_group_criterion.keyword.text,
       ad_group_criterion.keyword.match_type,
       ad_group_criterion.quality_info.quality_score,
       metrics.impressions, metrics.clicks, metrics.cost_micros,
       metrics.conversions, metrics.conversions_value
FROM keyword_view
WHERE segments.date BETWEEN 'X' AND 'Y'
  AND ad_group_criterion.status = 'ENABLED'
```

```sql
-- Search terms, for negative-keyword mining and ad group overlap
SELECT campaign.name, ad_group.name, search_term_view.search_term,
       metrics.impressions, metrics.clicks, metrics.cost_micros,
       metrics.conversions, metrics.conversions_value
FROM search_term_view
WHERE segments.date BETWEEN 'X' AND 'Y'
```

From these, flag:
- Keywords/search terms with cost ≥ 3× target CPA and zero (or poor) conversions.
- Keywords with cost < 3× target CPA but strong conversion rate — candidates for more budget/bid.
- Weighted average Quality Score (`Σ(impressions × QS) / Σ(impressions)`) — below 7 is a flag; check whether it's concentrated in specific campaigns/ad groups.
- **Zombie keywords** — enabled keywords with ~0 impressions over a long lookback (90+ days). They add clutter and dilute ad group relevance; either fix (bid/QS/landing page) or pause.
- Search terms triggering across many ad groups/campaigns (query overlap) — signals ad group structure or negative-keyword gaps. **Only Search-vs-Search overlap counts.** Shopping and PMax versus Search sit in different SERP sections, so the same query in a Search campaign and a Shopping/PMax campaign is not a fail. Brand overlap between a brand Search campaign and a branded PMax is a note for the brand test below, not a fail.
- Match type mix: broad match on brand terms, or heavy broad match in a low-spend account without a stated reason for scaling, is a fail — broad should default to **off** unless there's a deliberate, budgeted reason to use it for expansion/mining.
- **Final URLs correspond to the actual keyword/ad intent** — if a keyword or ad group serves a generic landing page when a dedicated one would convert better, flag it (separate from the keyword-level override below).
- Final URLs set at keyword level where the client needs query-specific landing pages (e.g. different keywords in the same ad group routed to different product/service pages).

**Shared negative lists** — `SELECT shared_set.name, shared_set.type FROM shared_set WHERE shared_set.type = 'NEGATIVE_KEYWORDS'`. Every account should have at minimum: Brand (excluded from non-brand), Product/Competitor terms, and an Always-Exclude list (free/cheap/jobs/adult/etc. as relevant). Note this workspace already runs automated negative-keyword audits per client — see the client's entry in `CLAUDE.md` for its shared list IDs before recommending new ones.

### 11. Budgets

- Any campaign/ad group capped by budget while delivering good CPA/ROAS.
- Shared budgets in use — only justified when testing multiple new campaigns and letting Google split spend; otherwise should be per-campaign.

### 12. Website — Manual check

- HTTPS everywhere, HTTP redirects to HTTPS.
- PageSpeed Insights Performance score ≥90; flag unused scripts/render-blocking resources it calls out.
- Sitemap submitted and indexed without errors in Search Console.
- No critical on-page SEO errors (crawler tool of choice); a few warnings/notices are acceptable. Consider whether meta data and other on-page SEO elements could be improved to support ads (especially dynamic assets that pull from page content).
- Responsive and functionally consistent across devices — no broken layout, unreadable text, or blocked interactions on mobile.
- Any significant performance differences across devices (conversion rate, bounce, load time) that should inform device bid adjustments (§13).

---

### 13. Search Campaigns — Structural Deep Dive

Beyond §1/§4/§10, walk each active Search campaign against this list:

- **Naming convention** is consistent and self-describing across the whole account, e.g. `US_Search_NonBrand_ProductA_Exact` — inconsistent naming makes reporting and account hygiene harder for everyone downstream.
- **(Ecomm)** Custom columns built for the funnel: View Item → Add to Cart → Begin Checkout → Purchase, so drop-off is visible per campaign/ad group.
- **(Lead Gen)** Custom columns built for the funnel: Calls → Form Submission → Email Click.
- **Networks**: `campaign.network_settings.target_search_network` / `target_content_network` / `target_partner_search_network` — Search campaigns should generally exclude the Display/Content network and Search partners unless deliberately tested and performing.
  - **Search Partners: compare over ALL TIME, not only the audit window.** For every Search campaign with `target_search_network = TRUE`, query `campaign` with `segments.ad_network_type` over the full history (`segments.date BETWEEN '2019-01-01' AND <today>`) and again for the audit window. Per campaign and account-wide, put side by side SEARCH vs SEARCH_PARTNERS: cost, clicks, impressions, CTR, CPC, **conversions (count) and cost per conversion**. Quote both numbers in the Finding (e.g. all time: partners 4 conv at 200 EUR per conv vs Google Search 600 conv at 50 EUR). Fail when partners are on and their cost per conversion is clearly worse than Google Search (or they have ~0 conversions on meaningful spend); fix = turn Search Partners off for that campaign (`network_settings.target_search_network = False`, explicit update-mask path). Note that old conversion definitions changed over the years, so absolute all-time CPA is indicative, the direction matters. Partners on with a CPA equal or better = Pass.
- **Ad rotation** set to optimize (not indefinite/even rotation) — largely moot with RSAs' built-in optimization, but still worth a check on older setups.
- **Device bid adjustments** (`campaign_criterion` of type `DEVICE` with `bid_modifier`) reflect actual device-level performance, not defaults. Justify with data: CPA differs meaningfully by device (e.g. mobile €15 vs desktop €30 → shift bids toward mobile); the business model favors one device (B2B lead gen often desktop-heavy, e-commerce/local often mobile-heavy); landing page UX is weaker on one device; call-focused campaigns should skew mobile; or budget should simply follow whichever device delivers the best ROAS/CPA.
- **Demographic bid adjustments** (age/gender `ad_group_criterion` with `bid_modifier`) reflect actual demographic performance where the client has enough data to judge it.
- **Languages** targeted match the client's actual customer base — but weight this appropriately by campaign type. Language targeting filters by the user's Google interface/browser language setting, not the language of the query itself; on a **pure Search campaign** (no Display/YouTube/PMax in the mix), the keyword text itself already enforces language relevance — someone querying in Ukrainian matches Ukrainian keywords regardless of what interface language their browser reports. Missing or narrow language targeting on a Search-only campaign is a minor note, not a Fail — don't flag it as a real gap unless there's concrete evidence of mismatched traffic. It matters far more on **Display, YouTube, and Performance Max**, where there's no keyword text doing that filtering job, so language targeting is one of the few relevance signals available and should be set deliberately there.
- **Brand vs. non-brand split** is real, not just labeled — verify with the search term data, not the campaign name.
- **Brand ⇄ generic cross-exclusions** (covered by the section 1 brand/generic row and the section 18 PMax brand row; no separate row): brand campaigns exclude generic terms and vice versa; a dedicated brand-exclusion negative list is applied to all non-brand campaigns (excluding Brand Search and Brand Shopping themselves).
- **Brand strategy is a client decision, never a one-line fix.** Do not write "raise the brand bid" or "buy more brand share" as a fix. Write it as a question and a test, in this order:
  1. Ask whether the client wants to maximise brand visibility at all (some do not want to pay for their own brand).
  2. Propose a controlled test with brand ads and without brand ads and check whether the traffic moves to organic (compare total brand clicks and purchases, brand organic in Search Console).
  3. Check competition on the brand (Auction Insights, Transparency Center). If competitors bid on the brand, recommend keeping the brand on: otherwise they intercept the traffic.
  4. Ask whether resellers or partners also sell the product and whether their margin is higher or lower than ours. If buyers purchase through us at our higher margin, keep the brand.
  5. Measure the real click-to-purchase lag first (§2) before judging attribution or brand value.
  Impression-share loss on brand is reported as a finding with these questions, with status Manual until the client answers.
- **Impression share diagnostics** — three distinct failure modes, don't conflate them:
  - Good-performing campaign with **low** impression share → likely budget-constrained; check whether branded campaigns already have 80–99% click share before reallocating budget toward them.
  - Poor-performing campaign with **high** impression share → overspending on a losing structure/targeting; the fix is structural, not more budget.
  - Good-performing campaign with high **search lost IS (rank)** → losing auctions on quality/bid, not budget; the fix is bid/QS, not budget.

### 14. Dynamic Search Ads

- DSA targets are pointed at the correct, converting pages (category/product-level, not everything).
- DSA excludes purely informational pages and branded terms (branded traffic should convert through Brand Search, not DSA).
- Exact-match keywords already running in other Search campaigns are excluded from DSA targeting to prevent DSA cannibalizing controlled, high-performing exact-match traffic.

### 15. A/B Testing Program

Confirm a live testing program exists, not just one-off manual changes. Use Google Ads' native Campaign Experiments (Campaigns → Experiments → Custom Experiment) with a 50/50 traffic split wherever possible, rather than before/after comparisons that get confounded by seasonality:

- **Broad match vs. Phrase match** (where broad is in use at all) — duplicate the campaign, keep phrase in the control, convert to broad in the experiment, and require Smart Bidding (tCPA/tROAS) in both arms since broad match without automated bidding isn't a fair test. Compare conversion volume, conversion value, ROAS/CPA, CPC, and the incremental search terms broad actually surfaces — the question is whether broader reach adds *value*, not just *traffic*.
- **Manual CPC vs. Smart Bidding**, when the account has enough data to make the comparison meaningful. Compare conversion volume, value, ROAS/CPA, CPC, and impression share.
- **AI Max** enabled/disabled — compare conversion volume/value/ROAS/CPA/CPC, and specifically what Google changed on its own (bids, keywords, targeting, creatives). Watch for the trap: performance "improving" only because AI Max increased spend/volume, not because it improved efficiency; also verify any new keywords AI Max introduces are actually converting and that ROAS is stable over time, not just at the start of the test.
- **Ad copy variations tested systematically**, not just "add another RSA and hope." Concrete angles worth running as controlled tests: features vs. benefits, hard CTA vs. soft CTA, scarcity vs. none, urgency vs. none, numbers vs. no numbers, ALL CAPS vs. normal capitalization, unique selling proposition vs. generic messaging, discount in currency vs. percentage, social proof vs. none, keyword insertion vs. static text, limited quantity vs. exact numbers, countdown timer vs. "limited availability" wording. Small wording changes here can move CTR 15–30%.

### 16. Ads, Assets & Dynamic Insertion

- Any disapproved ads.
- Ad Strength (`ad_group_ad.ad_strength`) scored `POOR`/`AVERAGE` — **but check for deliberate pinning before flagging this as a fail.** Ad Strength measures message flexibility, not profitability; pinning a proven high-converting headline to a fixed position will often drop the score to Poor/Average by design. If a pinned ad is outperforming, leave it pinned and don't "fix" the score.
- Every ad group has at least 1–2 ad variations actively testing against each other (one row in section 1, not repeated in 15/16).
- **RSA structure**: at least 4 descriptions and 9 headline variants per ad, deliberately covering different angles rather than near-duplicates — urgency/FOMO, freebies/risk-reversal, social proof, authority/expertise, clarity/simplicity, control/transparency, efficiency/cost-control, problem→solution, customization, and results/scalability all work as distinct angles depending on the business.
- **Headline position strategy** (RSA): Position 1 = identity — confirm the user found what they searched for (brand/exact-match phrasing). Position 2 = psychology — this is where to test angles; pin one "social proof" headline and one "savings/value" headline both to Position 2 and let Google rotate them to see which drives more clicks. Position 3 = action/CTA — since it's sometimes truncated on small screens, keep the essential message in 1 and 2 and use 3 for the final push.
- Ad copy follows **Identity → Value → Action**: brand name established (ideally Position 1), a clear benefit/keyword-driven value statement, and a verb-led CTA ("Shop Premium Shoes Now", not "Quality Shoes Available"). Headlines include relevant keywords.
- Display paths used meaningfully — e.g. for keyword "probiotics for women," paths like `/probiotics/women`, not left blank or filled with generic filler.
- **Dynamic insertion** used where it fits the business:
  - Countdown insertion for time-limited offers, e.g. `{=COUNTDOWN("2026/05/10 23:59:59")}`.
  - Location insertion for multi-location/service-area businesses, e.g. `Best Plumbing Services in {LOCATION(City):Nearby}`.
  - Keyword insertion where ad group themes are tight enough to make it safe, e.g. `{KeyWord:Running Shoes}`.
  - Advanced: dynamic on-page Headline 1 driven by a URL query parameter matching the search keyword, for higher landing-page message match.
- **Asset coverage: EVERY enabled campaign is checked on its own (user, 2026-12-31). One row per campaign, never one account-wide Pass.** A well-filled account level or another campaign never covers a campaign that is short.
  - Count what can serve in that campaign: ENABLED, non-expired links from `campaign_asset`, `ad_group_asset` and `customer_asset`. Account assets do not count for a type the campaign blocks (`campaign.excluded_parent_asset_field_types`). State the count per type and the level it comes from; an ad-group asset counts only for its ad group, not for the whole campaign.
  - **Always required:** at least 4 sitelinks, 6 callouts, 1 structured snippet, 4 images without embedded text, business name and logo.
  - **Required when it applies to the client:** call asset (phone is a real lead or sales path), lead form (Lead Gen), price (products or services with a price), promotion (an offer running now).
  - **Fail** every campaign below a minimum and name each missing type and how many to add. A type is N/A only with the reason stated (does not apply to the client, or the campaign type does not support it).
  - **Expired assets are not left live.** Query `asset` joined with `campaign_asset`/`ad_group_asset`/`customer_asset` (`asset.sitelink_asset.end_date`, `asset.callout_asset.end_date`, `asset.promotion_asset.end_date`, `asset.price_asset`/others with a date field, `asset.sitelink_asset.start_date`) and list every link whose end date is in the past while `status` is still ENABLED. Fail, but **Low priority, account hygiene only, never High/Medium**: Google already stops serving an asset after its end date, so nothing is shown and no money is lost; say so in the Finding. Fix = PAUSE the link (campaign_asset / ad_group_asset / customer_asset status), never delete, so it can be reused. Also list assets whose end date falls within the next 7 days (switch-back/renewal reminder).
  - **Assets make sense for each campaign (relevance per campaign and ad group).** For every ENABLED campaign (and ad group where ad-group-level assets exist) list the sitelinks (text + final URL), callouts, structured snippets, promotions, price, call and image assets actually serving there (`campaign_asset`, `ad_group_asset`, plus inherited `customer_asset`) and judge each against the campaign's theme, language/market, landing page and active offers. Fail examples: a sitelink to another product line or another country's page, a callout or promotion for a product the campaign does not sell, a Christmas/Black Friday promotion left on after the sale, a German asset on a Polish campaign, a sitelink pointing at a 404/redirect, duplicated links, a campaign inheriting account-level assets that do not fit its theme (e.g. brand sitelinks on a generic-product campaign), a call asset with a number that does not match the market. Name campaign + asset + why it does not fit; fix = remove/pause the link from that campaign and attach the right one. Verify URLs return 200 where cheaply possible, else Manual.
  - Price extensions enabled where the client sells discrete priced products/services.
  - Promotion assets enabled when currently relevant (e.g. active discount).
  - Call extensions enabled where phone contact is a real conversion path.
  - Google Ads native lead form enabled where appropriate for lead gen.

- **Ads say what is true today and match the landing page (user, 2026-12-31). One row per enabled campaign.**
  - **Read every active text:** headlines (pinned ones too), descriptions and display paths of enabled ads, Performance Max asset group texts, sitelink texts and descriptions, callouts, snippets and promotion assets. Include keyword-level final URLs.
  - **Ended offers and dates:** Fail for a promotion, holiday, date, year or countdown that has passed (e.g. an 8 March sale still running in April).
  - **Text against final URL:** open each final URL and compare. Fail when the text and the page are about different things (e.g. the ad says bathroom, the page is about kitchens).
  - **Claims against the website:** prices, discounts, free delivery or measurement, warranty, years on the market and review counts must match what the site says now. Claims that contradict each other between ads fail too. A claim the site does not mention is **Manual**: confirm it with the client.
  - Quote the exact text, campaign, ad group, URL and what the page says. An ended offer or a wrong price is High priority. A page that cannot be opened is Manual, never Pass. Exceptions documented in the client brief are not fails.

### 17. Shopping Campaigns (Ecomm)

- Standard Shopping campaign priority (High/Medium/Low) is set correctly relative to other Shopping/PMax campaigns targeting overlapping products.
- No two campaigns silently compete for the same products without a deliberate priority/exclusion setup.
- No campaign limited by budget while converting efficiently.
- Targeting/observation audiences on Shopping campaigns are the right ones for the campaign's goal — specifically, a remarketing audience added under **Targeting** (not Observation) on a prospecting campaign silently restricts delivery to only that audience, which is rarely the intent.
- Search terms feeding each Shopping campaign are actually relevant to that campaign's product set (mine via `search_term_view` filtered to Shopping campaigns).

### 18. Performance Max

- Campaign split is logical (e.g. branded vs. generic vs. category, not one PMax campaign trying to do everything).
- Each campaign has enough budget to realistically reach 30+ conversions/month — under that, Smart Bidding won't have enough signal.
- Asset groups are broken down logically (by product category/theme), not one asset group for the whole catalog.
- Automatically created assets: check whether enabled, and specifically watch **final URL expansion** via the landing page report — this is the most common source of PMax showing ads for the wrong destination.
- No two PMax campaigns effectively competing for the same audience. Two PMax that show the same products are fine when they target different audiences (for example branded vs generic with brand excluded from the generic one). Fail only when both aim at the same audience and search themes without an exclusion split.
- **Brand terms excluded from generic PMax campaigns.** PMax has a documented tendency to over-bid on branded keywords and remarketing audiences because they're cheap conversions — if the campaign's goal is growth/new demand, cold-audience focus needs brand actively excluded, not left to the algorithm.
- A negative keyword list is applied to the campaign (via account-level or campaign-level exclusions, since PMax keyword control is limited).
- **Never recommend Maximize Conversions / Maximize Conversion Value without a target "just because volume is low".** Removing a tCPA/tROAS target can raise CPCs sharply (for example CPC can grow about 4x once the target is removed, because the algorithm then spends the whole budget at any price). So uncapped Maximize is a risky move, not a default fix. Rules: (1) keep the existing target as the guardrail and change it in small steps (10-15%), (2) if you do propose removing it, say it is risky, give the expected CPC jump, require a hard daily budget cap and a bid limit where the campaign type supports one (Search portfolio strategy max CPC; Performance Max has no max CPC cap, so the target ROAS is its only guardrail) and a 7-day check with a rollback rule, (3) prefer consolidating campaigns to add volume over removing the target, (4) it is a test for the client to approve, never a plain recommendation.
- **Bid strategy vs target level**: judge the strategy by conversion volume (below), and the target by the client's breakeven ROAS (see §4), never by the gap to the current target alone.
- **Bid strategy matches conversion volume** (judged inside the goals / conversion rows; no separate "strategy vs volume" row): under 30 conv/mo, standard Shopping may outperform PMax outright; 30–50 conv/mo, Maximize Conversions is the safer choice; 50+ conv/mo, Maximize Conversion Value becomes viable; Target ROAS/Target CPA need more data still than that — treat these as rough benchmarks, not hard cutoffs.
- Locations and languages are set appropriately — don't assume defaults are correct just because PMax "handles it automatically."
- Audience signals in use per asset group, ideally including first-party signals (customer lists, site visitors — shown as "Your data" under Audience signals) to speed up Smart Bidding's learning, plus relevant search themes.
- Search terms/themes insights reviewed regularly and relevant terms fed back into standard Search campaigns.
- Any disapproved or "limited" assets/extensions — these quietly cap delivery without an obvious error banner.
- Feed-only asset groups tested (Shopping-only signal, no text/image assets) where the client has a strong product feed but weaker creative assets.

### 19. Display Campaigns

**Every sub-item below is its own row in the findings table (never one merged "Display" row).** **Judge only ACTIVE ads: campaign ENABLED, ad group ENABLED and ad ENABLED. Paused ads and ads inside paused ad groups are not ongoing and will not be turned back on, so they are never counted in strength, freshness, policy or counts (e.g. 20 RDAs counted including paused ones, only 6 active).** Scope: enabled Display campaigns, plus Demand Gen for items 4, 6, 7 (same inventory). Pull with GAQL (explicit dates, query the client customer ID): `campaign` (`bidding_strategy_type`, `network_settings`, `geo_target_type_setting.positive_geo_target_type`, `frequency_caps`, `primary_status_reasons`, `start/end_date_time`), `campaign_criterion` (LOCATION, LANGUAGE, PLACEMENT, MOBILE_APPLICATION, MOBILE_APP_CATEGORY, CONTENT_LABEL, USER_LIST negatives), `ad_group_criterion` (non-keyword), `ad_group` (`status`, `ad_rotation_mode`), `ad_group_ad` (`ad.type`, `ad_strength`, `policy_summary`, responsive_display_ad asset counts), `campaign` segmented by `segments.device` and month, `group_placement_view` (placement, type, cost, conversions), `customer_negative_criterion` (PLACEMENT / MOBILE_APPLICATION / YOUTUBE_VIDEO counts and CONTENT_LABEL types), `campaign_shared_set` (attached placement lists) and `shared_set` of type NEGATIVE_PLACEMENTS.

1. **Naming, location and language.** Naming follows the account convention; `positive_geo_target_type` = PRESENCE only; language matches the rest of the account.
2. **Ad rotation** set to optimize (`ad_group.ad_rotation_mode`; if the API returns empty, Manual).
3. **Devices: mobile vs desktop vs tablet.** Compare the key metrics per device (`segments.device`): impressions and share, CTR, CPC, cost, primary conversions, all conversions and cost per all-conv, per campaign where it differs. No Manual preview row. Fix: separate campaigns/groups with own budgets (Smart Bidding ignores device bid adjustments).
4. **Frequency cap** (`campaign.frequency_caps`) in place where warranted. Remarketing without a cap = Fail; quote impressions and cost.
5. **Dynamic ads** pull relevant products: check that the product ID the site sends (`item_id` / `ecomm_prodid` in the dataLayer of a product page) equals the Merchant Center item ID (`shopping_performance_view` `segments.product_item_id`), compare across the sitemap products; match = Pass, mismatch = Fail. Quote the campaign cost/conversions.
6. **Placement and content exclusions.** Campaign-level placement/app/app-category exclusions, account-level exclusions (counts by type) and content labels; shared placement lists (`shared_set` NEGATIVE_PLACEMENTS) (an unattached ready-made list is NOT a finding, do not write a row for it). Then read `group_placement_view`: list the most expensive websites/apps with 0 conversions and quote cost; a campaign spending >250 EUR on foreign or unrelated sites with 0 conversions = Fail (e.g. a Demand Gen campaign with 500 sites, 600 EUR, one site alone 100 EUR).
7. **Creative freshness.** Number of enabled ad groups vs paused; old ads still enabled inside paused groups; seasonal ads past their season; CTR by month (a fall of 30%+ = fatigue).
8. **Formats and strength.** Responsive Display Ads where appropriate; `ad_strength`, image/headline/logo counts per ad.
9. **Policy flags.** `primary_status_reasons` such as HAS_ADS_LIMITED_BY_POLICY and `policy_summary.approval_status` (APPROVED_LIMITED / DISAPPROVED). Judge ACTIVE ads only; if every active ad is APPROVED the row is Pass (a campaign-level HAS_ADS_LIMITED_BY_POLICY flag fed by paused ads is not a fail). Fail only when an active ad is limited or disapproved.
10. **Bidding strategy** fits volume (manual CPC with 0 conversions, Max Conversions with 1 conversion = Fail) with cost and conversions. Fix: remarketing/bottom-funnel Display = Maximize Conversions with tCPA (never uncapped, move target 10-15%); manual CPC gives no journey signal.

### 20. YouTube Campaigns

**Every sub-item below is its own row in the findings table.** Pull: `campaign` (`bidding_strategy_type`, `network_settings.target_youtube / target_google_tv_network / target_content_network` (content = video partners), `video_campaign_settings.video_ad_inventory_control.allow_in_stream / allow_in_feed / allow_shorts`, `frequency_caps`, `primary_status_reasons`), `campaign_criterion` (YOUTUBE_CHANNEL, YOUTUBE_VIDEO negatives, LOCATION, LANGUAGE, DEVICE), `ad_group_ad` (VIDEO_RESPONSIVE_AD videos), `campaign` by `segments.device` and day, `group_placement_view` (YOUTUBE_CHANNEL placements with cost), `video` (`metrics.video_trueview_views`, cost), `customer_negative_criterion` counts and content labels.

1. **YouTube channel linked** to Google Ads (not returned by the API: Manual, note whether videos run).
2. **Naming, goal, location (PRESENCE), language, devices.**
3. **Rotation, devices and frequency cap.** Impressions per device (all on mobile and 0 on desktop/TV is a finding), cap in `frequency_caps`.
4. **Bidding strategy fits the goal** (Target CPV / tCPM are manual tests of placements/audiences, not for conversions; a sales goal uses Maximize Conversions with tCPA after the test, and it learns slowly at low volume) (awareness: Target CPV / CPM; consideration; conversion). Quote views, cost per view and budget constraint (`primary_status_reasons` BUDGET_CONSTRAINED).
5. **Video partners disabled** (`target_content_network` = FALSE) unless deliberately tested and performing.
6. **Inventory type and content exclusions** set deliberately (in-stream / in-feed / Shorts flags, content labels, channel and video exclusions).
7. **Placements spot-check.** Number of channels, spend per channel, most expensive channels; channel names are not in the API, so the review of the top 20 is Manual.
8. **YouTube Shorts** tested as a distinct format where the audience fits (Shorts off and never tested = Fail, Low).
9. **Creative freshness.** Videos still running after their season (e.g. Black Friday 2026 clips in January) and view rate per video.

## Row format (ALWAYS, every audit: chat, .md and PDF)

Each column has its own job and its own order of thought. Follow that logic on every row and every run; it is not a character count. A reader who never opens the account must understand what was checked, what is there, why it matters and what to do. Rows in the PDF are the same as in the .md, never shortened for layout or translation.

### Item - the subject of the check
A short name of what was looked at, with the threshold or comparison when there is one: "Keyword group size and theme", "tROAS target vs conversion volume (30 / 50 a month)", "Search partners (all time vs window)", "Top products live in the feed and on the site". Not a single word ("Calls", "Budgets") and not the verdict.

### Status
Pass / Fail / Manual / N/A, plus **Fixed** when the problem was found and then changed with the client's approval (renderer status `fixed`).

### Finding - facts first, then the judgement
Write it in this order, skipping only what does not exist:
1. **Object and setting**, in bold: campaign (bid target), ad group, action, list, asset, URL, ID.
2. **Numbers** for each object with the period: count, cost, cost per conversion, ROAS, share, list size. Several objects are listed one by one, each with its own numbers.
3. **The judgement, in the same breath:** what the numbers mean against the norm, the threshold or the other source ("so the theme is narrow", "7% more, inside the usual 25-30% gap", "far below the 20% line").
4. **The exception or counter-argument** that changes the reading: "slightly above 3x the cost per purchase, but it is a search for the shop address, so a valid visit". Also what was deliberately left alone and why.
5. **How it was checked, when it matters:** "read from the API, no interface check needed", "the API does not return it", "checked by curl, confirm in a browser", "measured on GA4 **purchase** because the primary action is capped by its window".
6. **Already changed:** "**Done 12.05:** <exactly what, on which object>, now <new state>". What still remains open.

### Why fix it - one sentence, about this account
The purpose of the good state, tied to the object or number on this row where possible: "Bidding follows purchases only.", "High relevance keeps the brand click price at 5-6.", "The measured loss is far below the 20% line, so budget is not the limit." Not a textbook definition.

### If we do not fix it - the loss, worked out
- **Fail:** what keeps happening, with the loss calculated from this account: "4% of category clicks go to products not sold; at 7 per click about 350 in 90 days (estimate)", "the branded campaign pays 250 per purchase against 80 in search". Name the assumption of any estimate.
- **Be honest about size:** "Only clutter, costs 0, not urgent." or "0 calls lost so far, but the first ad call will not show in reports." Never inflate a small problem.
- **Pass:** the counterfactual, "If <setting> were changed or broke, <concrete harm with the number at stake>".
- **Manual:** "If it turns out <X>, then <harm>."
- **N/A:** when it would start to matter and what would then be lost.
Never invent a number, and never quote another client's account in a client's report.

### How to fix it - the action and the decision rule
- Exact object, edit and value: "add <tokens> to <list>", "raise budget A to B", "point sitelink <name> to <page>".
- When an answer is missing, say what to ask first and give the rule: "Ask for the margin. If breakeven is about 2.5, keep the target; if 3.0 or higher, leave it. Change nothing before the answer."
- A test has its size, budget, length and success measure.
- Say when to recheck and what to compare ("after 14 days compare CTR of both ads").
- Anything that needs approval says so.
- **Pass:** "No change.", plus what to keep or watch. **Manual:** where to click and what to look for. **Fixed:** what to verify next, or "Nothing.". **N/A:** "No change.", or what to prepare before the situation changes.

### Depth
The same on every run and every status. Pass and Manual findings are not shorter versions. "Not found", "was not read" or a bare setting name is an unfinished finding: add what the account shows around it. Before saving, read each column from top to bottom and complete every row that only restates its status or gives a general truth instead of this account's facts. N/A rows may be short.

### Automatic check
`scripts/audit_rows_check.py <spec.json>` runs inside the PDF renderer and stops the build on empty columns, filler text, a Finding with no number or named object, a Fail with no number in "If we do not fix it", or the same text on two rows. Fix the rows; never pad them or reword them just to get past the check. `--allow-thin` only when the user says so. Passing it does not mean the rows are good: still read them.

### Model rows (made-up data)

| Item | Status | Finding | Why fix it | If we do not fix it | How to fix it |
|---|---|---|---|---|---|
| tROAS target vs conversion volume (30 / 50 a month) | Fail | **pmax - tents** (tROAS 200%): 6 purchases in 90 days, 1,800 cost, 300 per purchase, ROAS 1.4. **pmax - brand** (tROAS 500%): 60 purchases, about 20 a month. **pmax - chairs** (tROAS 300%): 120, about 40 a month. All three are below 50, tents far below. | Target bidding needs about 50 conversions a month to learn who buys. | The tent campaign keeps spending about 600 a month for two purchases, while the chair campaign sells to the same buyers and has the data. | Merge **pmax - tents** into **pmax - chairs** after approval, keep the tROAS target and move it in 10-15% steps. Recheck after 14 days. |
| Keywords spending without conversions | Pass | The largest are **store opening hours** (40 clicks, 190, 0 purchases) and **brand tent** (15 clicks, 90). Cost per purchase is 60, so 3x is 180: the first is just above, but it is a search for the shop itself, a valid visit. | Brand spend is almost fully productive. | If that search were excluded, people on their way to the shop would no longer see the ad. | No change. Consider an ad with opening hours for these searches. |
| Sitelinks fit the campaign | Fixed | **Camping chairs** pointed to the tables page, the same page as **Tables**. **Done 12.05:** it now points to the chairs category. **Free returns** still opens all products. | A sitelink must open what its name promises. | About 1 in 100 clicks uses a sitelink, so roughly 10 of 1,000 clicks landed on the wrong page (estimate). | Point **Free returns** to the returns page if one exists. |
| Offline conversions | N/A | Online shop, orders are paid on the site: 20 phone copies and 4 forms against 180 purchases. No sales through consultation. | For a shop the purchase is the only goal. | If sales by phone start (wholesale orders), bidding will not see them. | No change. If phone sales start, store the GCLID with the lead and import the sale with its real value. |

## Output (strictly this order, in chat AND saved in full)

Save the same complete content to `clients/$1/reports/full_account_audit_YYYY-MM-DD.md`. The chat reply carries the complete report too, not "see the file".

1. **Fix summary first**: High / Medium / Low lists. Each line says what to fix and how, naming the real campaign, ad group, keyword or list and the metric. Critical items (broken tracking, budget cap on winners, disapproved ads/products) go at the top of High.
2. **Executive summary** (3-5 sentences) and **Account health score** (1-100, one-line reason).
3. **Full findings table**, one row per checklist item actually evaluated, every row filled, no merged rows. Columns: `Category | Item | Status (Pass/Fail/Fixed/N/A/Manual) | Finding | Why fix it | If we do not fix it | How to fix it`, each column written as in **Row format**.
4. **What's working well** (named explicitly so it does not get "fixed" by accident).
5. **Action checklist**: every Fail as a numbered imperative one-liner naming the exact object and the concrete edit (bid strategy X to Y, budget A to B, add negative Z). Close with a separate **Manual verification needed** list.
6. **All failed items (complete)**: flat numbered list of every Fail row, tagged with its section, e.g. `[§10] Weighted avg QS = 2.62 - keyword X, ad group Y`. Completeness backstop, no trimming.

### Pick list (ALWAYS, at the end of every audit reply, followed only by the PDF offer)

After the report, give one numbered list of proposed changes so the user can answer with numbers only.
- List ONLY what Claude can do itself: **API** (a change) or **Check** (look up or test, nothing changes). Never list work the user or client has to do (panel, website, developer, missing access); it stays in the report tables.
- Skip nothing Claude can do: go through every Fail and every Manual row. Rows solved by one action share a number.
- Order by criticality (Critical, High, Medium, Low) with one continuous numbering.
- Each line: the exact change (object + edit) and its tag. Tag API only when the API really supports the edit. If Claude does the work but first needs a fact from the user (margin, budget, phone number), list it and name the fact.
- When the user replies with numbers, that approves the API changes written out in those lines. If a line does not contain the exact content (new ad text, negative keywords, budget amount), show it and get a yes before writing. Then report what was changed, verified by reading it back.

Language of the chat output: English (Ukrainian or Polish only if the user asks for a client-facing version).

## Rules

- Strictly read-only. Never propose-and-apply in the same step. If the user later wants fixes applied, show the exact change list and get explicit approval before any account write (negatives: also offer broad single-word tokens per CLAUDE.md Preferences).
- Do not volunteer analysis beyond the checklist.
**"If we do not fix it" rule (user, 2026-12-29): never write "no risk" / "brak ryzyka" on any row that has something to fix.** Explain the loss in numbers: the metric (e.g. 32% impression share lost to budget), what the campaign delivers now (X conversions for Y in account currency) and what it could deliver (about Y more conversions at the same efficiency: extra = all_conv x lost share / impression share, extra cost the same way), naming the campaign. State it as an estimate at constant efficiency. "No risk" is only allowed on a true Pass row with nothing to fix. A capped winner (good CPA/ROAS) is a Fail only when the budget loss is critical (20-30-40%+); about 10% is a Pass (see the budget-loss threshold rule).
- Every finding cites actual figures from the API. No hypothetical numbers. If a query fails or returns nothing, say so in the row instead of guessing.

## Step 7 - Audit PDF (offer after every audit, build on "yes")

When the chat report and the .md are done, make the very last line of the reply, after the pick list, one line offering the PDF ("Zrobic PDF z audytu przez /55-pdf-generator?"). Do not build it unprompted. On yes, run `/55-pdf-generator $1 audit` with the rules below. Renderer: `scripts/audit_report_pdf.py <spec.json>` (built 2026-12-22, dark glass look, auto-paginates blocks measured in Chromium, spec keys in its header; reference spec `scripts/assets/audit_spec.example.json`, run `.venv/bin/python scripts/audit_report_pdf.py <spec.json> --out <pdf>`). Never hand-roll another generator. Do NOT use the old reportlab `scripts/generate_audit_pdf.py` (plain tables).

**Page order (fixed):**

1. **Cover slide = score + SWOT.** Account health score **1-100** as a gauge (`pdf_visuals.gauge`) with a one-line reason, the client logo, a real creative or photo, then a short **SWOT** (Strengths, Weaknesses, Opportunities, Threats): 3-4 bullets each, 1 line per bullet, real numbers. Strengths = what is working well, Weaknesses = top fails, Opportunities = fixes with upside, Threats = external or growing risk (budget loss, tracking, policy, competitors). The score in the chat and .md report is also 1-100 (not 1-10), so cover = chat.
2. **Fix summary**, High then Medium then Low (what to fix + how, named campaign/keyword/list + metric). Critical items first in High.
3. **Executive summary** (3-5 sentences).
4. **Findings table**, one row per evaluated item, columns exactly:
   `Item | Status | Finding | Why fix it | If we do not fix it | How to fix it`
   - All four text columns follow **Row format** above. Never an invented number.
   - Status as a small colour dot + word (Pass / Fail / N/A / Manual), no filled pills. Group rows under category sub-headings. Wide table: landscape-safe column widths, 8.5pt minimum, and phone-friendly stacked cards are not needed for PDF.
5. **What's working well.**
6. **Action checklist** (every Fail, numbered imperative one-liner) + **Manual verification needed**.
7. **All failed items (complete)**, flat numbered list with `[section]` tags.

**Rules:** **language = the language of the client's landing page** (the site the ads point to), not the registry language and not the chat language. Detect it: fetch the final URL of the top campaign (or the homepage) and read `<html lang>` plus the visible copy; for a multilingual site use the main market of the account (e.g. a PL site with a DE section -> Polish). `pl` -> Polish (write "koszt konwersji", never CPA), `uk` -> Ukrainian, anything else -> English. Set `lang` in the spec (renderer supports pl, uk, en). If the site blocks the fetch or the language is unclear, ask the user once. The audit text in the spec (rows, SWOT, fix summary) must be written in that language. Dark glass look, client brand from its site, no agency branding. Page 2+ keep a visual per page (gauge, bars of High/Medium/Low counts, icons per category). Numbers on the cover must equal numbers inside. Check against `.claude/commands/55-pdf-generator.md` Design checklist and QA (`qa/pageN.png`, `sips -Z 700`), then `open` the PDF and report path + page count. Save to `clients/$1/reports/audit/full_account_audit_YYYY-MM-DD.pdf`. Never upload or send it unless asked. No em dash.

**Budget-loss threshold (user, 2026-12-29): flag lost impression share to budget only when critical, 20-30-40% or more. A winner losing about 10% is a Pass (state the small loss, do not Fail it).**

**Client rule: when the brief says the client wants MAXIMUM brand, follow it.** Brand budget / impression-share loss is judged normally (critical only at 20%+). There are specific cases where the client does not want to show on brand (e.g. certain people/queries); those cases must be named exactly in the client brief and only they are exempt. Never write a blanket "brand is limited on purpose".

**Goals rule (user, 2026-12-29): for an Ecomm shop the purchase is the only main goal, with one exception: if the products are expensive and the client needs a consultation before buying (calls/forms clearly outnumber purchases), optimise for calls and email clicks as well, with a real value (offline import), not a flat number. If there is no such tendency, purchase only. Ask the client which case it is.**

**Scaling order rationale (user, 2026-12-29): for an online shop the order is Shopping/PMax feed first, Search keywords second. Write the reason as: the Shopping section usually has a lower CPC, shows higher in results than a text ad, has product images, and most people prefer to buy through Shopping. Do not use the older wording about feed price/stock or informational searches.**

**Duplicate purchase actions in one bidding goal: check the custom goals (`custom_conversion_goal`) and campaign goals, not only `primary_for_goal`. If two purchase actions (e.g. GA4 purchase and a second `Zakup`) sit in the same goal that a campaign bids on, the same order can be counted twice: Fail. Compare their conversions per campaign (e.g. 20 GA4 vs 6 Zakup). Fix: keep only one purchase action (the GA4 purchase) in the goal. Write it simply: the same purchase is saved by two actions, so Google sees more sales than there were and ROAS looks better than in the shop.**

**Calls from ads (user, 2026-12-29): never write that `Połączenie z reklamy` must always be removed from the goal. It cannot be set to Secondary, so the choice is stay or leave: keep it in the goal when the product is expensive and needs a consultation before buying, remove it when sales happen without a call.**

**"If we do not fix it" on EVERY row, also Pass (user, 2026-12-29): never write "no risk" / "brak ryzyka". On a Pass row write what would happen if the setting changed or broke (e.g. if the add-to-cart event became primary, its value would inflate the Conversions column and ROAS). Specific, in plain language.**

**Server-side and purchase variants (user, 2026-12-29): Low priority (recommended, not required) but always write the consequence. Without server-side tagging, ad blockers and privacy limits block the standard tag, so part of the sales is never sent to Google (it can be a large share), ROAS looks worse and the algorithm learns on incomplete data. Without the three purchase segments (first-click buyer, first-time buyer not new to web, repeat buyer) you cannot optimise for new users: the algorithm chases returning customers, nCAC grows and ROAS looks good only because of returning buyers (illustrative: ROAS 3.0 to 5.0 while new customers fall 1,000 to 600 and nCAC rises 40 to 70).**

**New-customer value (user, 2026-12-29): Google lets you artificially add value to new customers (e.g. product costs 100, a new customer is credited 120) so the algorithm looks for more new customers. Explain it this way and always state the catch: ROAS in Google Ads then no longer matches the shop. Manual check in Goals > Customer acquisition.**

**New vs returning customers and nCAC (user, 2026-12-29, replaces the earlier version): explain why (platforms optimise for easy sales, brand and returning buyers show high ROAS but would often buy anyway; nCAC measures real growth; illustrative example: ROAS 3.0 to 5.0 while new customers fall 1,000 to 600 and nCAC rises 40 to 70). How to find it: check nCAC and LTV in GA4, better in the shop (WooCommerce / Shopify), then use the new-purchase conversion (the segments recommended with server-side) and a custom column in Google Ads: cost divided by the conversions of new users. Give an example (cost 10,000 and 40 new-customer purchases = nCAC 250). Target nCAC = customer value x margin (LTV 300, margin 50%: at most 150). Do not send the user to Goals > Customer acquisition for this.**

**Purchase segments, exact meaning (user, 2026-12-29): (1) First Click Buyer = a new visitor who buys on the first interaction (primary KPI for new-customer optimisation); (2) First-Time Buyer, not new to web = bought for the first time but had visited the site before; (3) Repeating purchaser = has bought more than once. Always name all three this way.**

**Conversion window (user, 2026-12-29): choose it from the data, not by habit. Method: segment the purchase action by `segments.conversion_lag_bucket` over 180 days and compute the cumulative share (same day, 7, 30, 60, 90 days). The window must cover at least ~95% of purchases; Google: at least 7 days, set at least as long as the buying cycle, and a longer window captures more conversions but also more organic, less incremental ones. There is no standard window: set it per client from its own historical data, never from habit or a default. Example: 70% under 1 day, 94% in 30 days, 97% in 60 days: keep 90 (45-60 also fine).**

**Offline conversions flow (user, 2026-12-29): always describe how it works: with call tracking the GCLID goes into the CRM together with the call; with a form the GCLID is stored in a hidden field and goes to the CRM with the lead; when the CRM shows that GCLID ended in a sale, import it back to Google Ads with the real value. Why it matters: the algorithm learns on real customers instead of flat values, and we see which campaigns and keywords really sell.**

**Consent Mode (user, 2026-12-29): check it on the live site, do not leave it Manual. Method: fetch the page and the GTM container (googletagmanager.com/gtm.js?id=GTM-...) and grep for the CMP (Cookiebot, CookieYes, Complianz, ...), then open the page in a headless browser and read `window.google_tag_data.ics.entries` (ad_storage, analytics_storage, ad_user_data, ad_personalization must be default denied) plus the CMP dialog and requests. Pass when the CMP loads and the defaults are denied; the Ads status (Tools > Conversions > Status) stays an optional confirmation. Example: CMP loaded via GTM, defaults denied = Pass.**

**Auto-apply recommendations (user, 2026-12-29): if it is on or unverified, state the consequence: we do not have certain control over the campaigns. Example: with Add broad match keywords on, Google can add a broad keyword tomorrow that spends the daily budget in 2 hours. Fix: switch all auto-apply types off.**

**Automatically created assets (user, 2026-12-29): Google can add sitelinks, logo, callouts and other extensions on its own. Keep all off for full control. Where to find the switch: Assets > More > More again > Advanced settings (Google hides it on purpose). State this in the row.**


**Ad schedule (user, 2026-12-29): in the row always state the exact period analysed (dates and number of days, which campaigns), then name the best and worst hours and weekdays by purchase ROAS (GA4 purchase value / total cost, enabled campaigns) with cost and purchase counts, and give a concrete schedule recommendation. Hours with zero purchases and real cost (e.g. nights) = off. Smart Bidding ignores bid adjustments, so recommend on/off hours or budget shifts, never percentage modifiers. Per-hour purchase counts are small (1-9), so say the data is thin and trim only the clearly worst blocks once more purchases are collected. Example: best 18-20:00 and Wed/Thu; worst 00-06 (spend, 0 purchases) and weekends.**

**New-customer bidding (user, 2026-12-29): the campaign "Customer acquisition" setting is not the first choice. It is better to optimise directly for our own conversion action for new users (new-customer purchase, a Google Ads tag conversion for the new-user purchase) than to rely on the setting that makes Google pay more for new buyers. Recommend the own conversion; turn the setting on only once nCAC and new-customer value are known.**


**Row hygiene (user, 2026-12-29): never duplicate a check across sections. Budget loss of capped winners lives only in section 1 (not again in 11); brand/generic exclusions and PMax brand live in sections 1 and 18 (no separate cross-exclusion or brand-decision row, the brand questions go into the PMax brand row: maximum brand? who else sells it and at what margin?); the "goal itself is the problem / target throttling" check lives only once (tCPA/tROAS vs volume); impression-share loss is described in the budget-limited and QS rows, not in a separate diagnostics row. Never refer to fix numbers ("Poprawka 11") in a row: write the concrete fix. Audit only ENABLED campaigns, ad groups, ads and experiments; never write about old ended or paused campaigns or old experiments.**

**Experiments (user, 2026-12-29): the row says only whether a test is running now (status ENABLED/SETUP with dates covering today). If none, Fail with consequence (no systematic learning) and 3-4 example tests: 3 RSAs in one ad group with ad rotation optimisation off, brand list in PMax feed only for 14 days, a campaign with and without AI Max, a separate landing page for weak-QS phrases.**

**Ad rotation (user, 2026-12-29): Manual (API does not return it). Explain: to test 3 RSAs in one ad group, optimisation must be switched off (rotate without optimising), otherwise Google picks a winner too early; after the test keep the winner and return to optimise. The panel always allows this, never write a fallback.**

**Funnel columns (user, 2026-12-29): Manual. Fix in one line: add custom columns based on the conversions (add to cart, begin checkout, purchase) and build a mini funnel at campaign level, so we see at which step customers drop off (ads, site or payment).**

**Dynamic insertion mini-audit (user, 2026-12-29): four rows in section 16. (1) Keyword insertion {KeyWord:} - count active RSAs using it. (2) Countdown {=COUNTDOWN("YYYY/MM/DD HH:MM:SS","pl")} for time-limited promos. (3) Ad customizer attributes {CUSTOMIZER.name:default} for price/discount/date from a feed (query customizer_attribute; Manual if the client's prices change often). (4) Location insertion {LOCATION(City):default} - N/A for a nationwide shop, use only for local offers. The IF function is not supported in responsive search ads.**

**Low Quality Score fix (user, 2026-12-29): for phrases with QS 3-5 write: build a separate landing page for these phrases, or add them to the H1, title and meta description (SEO optimisation); until then pause the clearly wasting keywords (name them with cost and 0 conversions).**

**Account stops (user, 2026-12-29): when the whole account stops serving for days while all campaigns are eligible, ask the client first whether the invoice was unpaid (accounts on invoicing can stop with no account budget limit set). Compare to account_budget adjusted limit only as a second step. Fix: pay invoices before the due date, set a reminder, check Billing after each top-up. Consequence in account currency = days stopped x average daily spend.**

**Policy flags (user, 2026-12-29): judge only enabled ads; if all are APPROVED with no policy topics it is Pass, campaign-level primary-status flags are not a finding.**

**Search Partners (user, 2026-12-29): when partners are off on all enabled campaigns write Pass and "keep off"; do not mention old campaigns.**


**Ad strength (user, 2026-12-29): for us CTR and sales matter more than ad strength. A weak rating on pinned RSAs is harmless when CTR and conversions are good (list those as "leave alone"). Treat weak strength only as a signal that something may be improved, and name where: ad groups with weak strength AND weak CTR or no sales (give impressions, CTR, cost, conversions per ad group). Fix = new headlines for customer phrases, keep the pins, compare CTR after 14 days. Never remove pins just for the rating.**


**Ads per ad group (user, 2026-12-29): check "2-3 active ads per ad group" only once, in section 1; do not repeat it as "ad variations" in section 16.**


**RSA completeness (user, 2026-12-29): every enabled RSA must have all 15 headlines and 4 descriptions filled (not just 9+). List each ad group below that with its campaign and counts, and the exact number to add. Consequence: we lose the chance to test combinations; ads with few headlines have nothing to rotate.**


**Shopping search terms (user, 2026-12-29): "relevant" means matching OUR OFFER (what the feed actually sells: product type, feature, brand), not just the category. Classify the top terms into: matching the offer, generic category only, brand (belongs to the brand campaign), off-offer (competitor brands, other product types). Name the terms with cost and conversions and give the split cost.**


**Standard Shopping (user, 2026-12-29): a Standard Shopping campaign is worth keeping for COLD traffic. It brings new people (non-brand generic terms, priority HIGH, brand excluded by phrase, low tROAS such as 50% as guardrail, never Max Clicks) and PMax picks up the same people when they return. Its own ROAS is low by design; judge Standard Shopping and PMax together (total ROAS and nCAC). Never recommend pausing it just for a low ROAS, and never exclude its products from PMax (Shopping does not remarket).**


**PMax automation (user, 2026-12-29): read it from the API, not Manual: `campaign.asset_automation_settings` (TEXT_ASSET_AUTOMATION, GENERATE_IMAGE_ENHANCEMENT, GENERATE_IMAGE_EXTRACTION, GENERATE_ENHANCED_YOUTUBE_VIDEOS, FINAL_URL_EXPANSION_TEXT_ASSET_AUTOMATION; keep all OPTED_OUT) and `asset_group.final_urls`. The final URL expansion toggle itself is not exposed: Manual in the UI (Campaign settings > Final URL expansion). Explain in plain words: Google may change our photos and send customers to any page of the site, e.g. a blog or terms, so clicks are lost with no purchase.**


**Devices (user, 2026-12-29): instead of a Manual "check the preview" row, compare the key metrics mobile vs desktop vs tablet from the API (`segments.device`): impressions and share, CTR, CPC, cost, primary conversions, all conversions and cost per all-conv, per campaign where it differs. Smart Bidding ignores device bid adjustments, so the fix is separate campaigns/groups with own budgets.**


**Frequency cap (user, 2026-12-29): when remarketing runs without a cap, recommend one. YouTube remarketing about 4-7 impressions per user in 30 days (do not trust PMax to do it); too much remarketing raises the cost of acquiring a customer and eats the profit. Use a similarly low cap on Display remarketing.**


**Dynamic remarketing IDs (user, 2026-12-29): check that the product ID sent by the site (dataLayer `item_id` / `ecomm_prodid`, read from a product page) equals the Merchant Center item ID (Ads `shopping_performance_view` `segments.product_item_id`). Compare the sets across the sitemap products (e.g. 9 of 10 matched). Pass when they match; the ads then show the viewed product. If not, Fail: remarketing shows empty or random products.**


**Landing page health: for every ecommerce account, request the top 25 landing pages by cost (`landing_page_view`) and check their HTTP status (curl, mobile user agent) and whether each product is still in Merchant Center (`productstatuses`, compare `productId` to `shopping_performance_view` `segments.product_item_id`). A top page that returns 404 or a top product missing from the feed = Critical, top of High. Quote cost, purchases and share of spend in the window, and the last 9 days. Example: a top product page returns 404 and the product is out of the feed. Say that the check ran by curl and ask for a browser check.**

**Conversion window when the primary action has a short window: the lag of an action is capped by its own window, so measure `segments.conversion_lag_bucket` on a long-window action of the same sale (GA4 purchase, 90 days) and state which action was used. Example: 3 days cover 89%, 7 days 95%.**

**Consent Mode for non-EU targeting: if every campaign targets only a non-EEA country (Ukraine) and the site has no CMP, write N/A with the consequence if an EU country is added; the denied-by-default check applies only to EEA targeting.**

**Auto-apply recommendations are readable from the API: `SELECT recommendation_subscription.type, recommendation_subscription.status FROM recommendation_subscription`; 0 rows = nothing auto-applies = Pass. Only account-level automatically created assets stay Manual.**

**PMax budget loss: the API gives search budget-lost IS only for the Search part of PMax. For PMax judge budget by spend / daily budget (last 7 days) plus the BUDGET_CONSTRAINED status flag, and say so in the row; apply the 20% threshold only to measured loss.**

**Policy flags for restricted categories: APPROVED_LIMITED caused only by the alcohol policy (ALCOHOL_SALE / ALCOHOL_INFORMATION) on an alcohol client is expected and is a Pass; state the topics.**

**Shopping search terms for PMax: PMax returns search-term categories (clicks, conversions), not term cost; classify those and say cost is not available.**

**Dynamic remarketing IDs on WooCommerce: variable products send the parent ID on the site while the feed uses variation IDs; compare simple and variable products separately and list removed products separately.**

**Spend gaps and pacing: list days with under 50 spend in the window with their length, ask whether the pause was planned (clients/<slug>/data/spend_plan.json) before treating it as an unpaid invoice, and compare month-to-date spend with the monthly plan (projection for the remaining days).**

**New-customer segments as secondary actions: when the three segments are secondary, compute nCAC from all-conversions of `First Click Buy` + `First Buy Not New To Web` divided into cost, and say it is an estimate.**

**Merchant Center quick feed check in every Ecomm audit (user, 2026-12-29): for any Ecomm client with a Merchant Center ID, section 7 (and 8) always includes a short feed picture from `/55-feed-title-optimizer`'s read-only check (Title Mode check/fetch-candidates on the top products by revenue, plus `scripts/merchant_review.py`; never an apply step, do not stop to ask which products). Write at most 10 points on how the Merchant Center looks (products approved/disapproved/limited, main issues, title length and structure, description quality, GTIN/brand/product_type/custom labels, image problems, shipping/returns), each with real numbers. End the section with: "For a detailed analysis run /55-feed-title-optimizer <slug>". Do not run Description Mode or propose full rewrites in the audit; those are for the dedicated command.**
