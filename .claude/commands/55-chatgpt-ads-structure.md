---
description: Build a ChatGPT Ads (OpenAI) campaign structure with the client and generate a ready-to-upload bulk .xlsx
---

Build a ChatGPT Ads campaign structure for brand/client **$1** (a short slug for file naming, e.g. `acme` - this doesn't need to be an existing `clients/` entry, ChatGPT Ads is a separate platform from Google Ads). Read `system-prompts/frameworks/chatgpt-ads-framework.md` first - every recommendation below follows from it, don't improvise around it.

This is a discovery-then-build flow. Don't generate the file on the first pass - get the structure right with the user first, since ad copy and context hints need real judgment, not a template fill-in.

## Step 1 - Discovery questions (ask what you don't already know)

Ask the user (batch these, don't interrogate one at a time):
1. **Brand/product scope** - what products or services, and what are the natural categories? (This becomes the campaign list - campaign = category, never a single problem; see framework §2.)
2. **Funnel framing** - does the client want a funnel-stage structure (TOFU/MOFU/BOFU) or a category structure (for example "Weekly offers" / "Loyalty card" / "Deli counter")? Either is valid; pick based on whether the business sells one thing to a cold audience (funnel-stage) or several distinct things/services (category).
3. **Budget** - total or per-campaign budget, and currency. Default to `Daily` budget_type unless the user wants `Lifetime` (framework §11 - daily paces more predictably).
4. **Objective per campaign** - Views, Clicks, or Conversions. If Conversions, get the exact `conversion_event_setting_ids` value from their OpenAI Ads account now - the build will hard-fail without it.
5. **Countries** - 2-letter target country codes.
6. **Dates** - launch date, end date (optional).
7. **Landing pages + tracking** - destination URL(s) per theme/category, and whether they want a UTM/CID suffix pattern (recommend one if they don't have one - for example `?utm_source=chatgpt&utm_medium=cpc&utm_campaign=<name>` pattern).
8. **Creative assets** - do they have hosted product/brand images already (square, 640-1200px, no text - framework §5), or do you need to flag that as an open item? Don't invent image URLs - leave a placeholder and flag it clearly if none are provided.
9. **Max bid** - per ad group (or one default to apply account-wide), required unless every campaign is Views-only.
10. **Ad variations per ad group** - ask directly how many products/ads they want tested per ad group: one fixed number account-wide, a different number per ad group, or "let me decide per theme based on whether there's a real reason to test multiple" (framework §3 - this is the platform's main real optimization lever, don't default to a number without asking).
11. **Context hint style** - ask directly: question-style hints (framework §6/§6a - natural-language questions a person would type), situation-describing hints (framework §6b - third-person USER+NEED+CONTEXT+INTENT MOMENT descriptions), or test both in parallel. Never pick one unprompted - this is a real, client-dependent choice, not a default. If the client has no preference, recommend question-style for retail/local/availability-driven categories and situation-style for considered/multi-factor purchases, but still ask.

## Step 2 - Propose the theme/product structure

For each campaign (category), propose 3-8 ad groups, each one a specific problem/theme the audience has (framework §2). For each ad group, apply the user's Step 1 answer on ad variations per group (framework §3):
- **1 theme → 1 product** where the user wants a fixed single ad, or where a product has a specific, verifiable attribute that *is* the reason for the theme match (don't dilute that signal by adding other products to the same group).
- **1 theme → 2-3 products** where the user asked for variation testing, or where the theme is a general/occasion-based one with no single product clearly better suited than another - let the account's own data pick the winner instead of guessing.

If the user said "let me decide," default to testing 2-3 products on themes with no clear single-product rationale, and single-product on themes tied to one product's specific claim - state which you picked and why for each ad group.

**If the client wants to test both hint styles (Step 1 Q11):** duplicate each ad group into two - same theme, same products/ads, same `max_bid` - one carrying question-style hints, one carrying situation-style hints. Give the situation-style twin a distinct `adgroup_name` (e.g. append " - situational" / a client-language equivalent - plain hyphen, not an em dash) so results are attributable per style in reporting; duplicate every ad row under both adgroup_names (the schema ties each ad to exactly one ad group, there's no way to share ad rows across two groups). Set each ad group's `hint_style` field (`"question"` or `"situational"`) in the plan JSON - `chatgpt_ads_builder.py` uses it to tint each style a light, distinct color in the built file, automatically, so don't skip it when testing both. Flag plainly that this roughly doubles total ad group/ad count for the same budget - real signal on which hint style performs needs the user to know that trade-off, not just see it happen.

## Step 3 - Draft context hints and ad copy

For each ad group:
- Write context hints in the style chosen in Step 1 Q11 (or both, per ad-group pair, if testing both):
  - **Question-style:** 8-12 natural-language questions/phrases a real person would type into ChatGPT - never bare keyword fragments (framework §6). Draw on the real question *types* in framework §6a (where/availability, recommendation-seeking, comparison, problem/scenario, planning, finance/offers, full conversational statements) and mix 3-4 types per ad group rather than repeating one phrasing pattern - don't copy the §6a examples verbatim, they're from other clients' categories.
  - **Situation-style:** 4-8 third-person descriptions built from the USER + NEED + CONTEXT + INTENT MOMENT formula (framework §6b) - describe who the person is and what situation they're in, not a question they'd type.
  Ground either style in the actual problem the theme addresses, not generic category terms.
- For each ad (one per product in that ad group): a title (**hard max 24 characters**) and copy (**hard max 48 characters**), front-loading the offer/hook since anything past ~20 characters risks truncation in the UI (framework §4). Count characters yourself before presenting - don't rely on the build step to catch it, though it will.

## Step 4 - Present the full structure and get explicit approval

Show the user the complete plan as a readable table (campaign → ad group → variant → context hints → ad title/copy/link). **Do not generate the file until the user explicitly approves it.** Approval of the general approach ("looks good, do this for all categories") is not approval of specific copy or hints - if the user only approves some rows, only include those in the plan.

## Step 5 - Write the plan and validate

Write the approved structure to `chatgpt-ads/$1/plan_<YYYY-MM-DD>.json` in the shape documented in `scripts/chatgpt_ads_builder.py`'s docstring. Then run:
```
.venv/bin/python3 scripts/chatgpt_ads_builder.py validate chatgpt-ads/$1/plan_<date>.json
```
Fix any errors yourself (char limits, mismatched names, missing required fields) and re-validate - don't hand the user a file with unresolved errors. Surface warnings (unusual punctuation, keyword-like context hints, empty ad groups) to the user even if you decide they're fine.

## Step 6 - Build the file

Once validation is clean:
```
.venv/bin/python3 scripts/chatgpt_ads_builder.py build chatgpt-ads/$1/plan_<date>.json --out chatgpt-ads/$1/bulk_upload_<date>.xlsx
```
Tell the user the file is at that path and matches OpenAI's own bulk-upload template structure exactly - they can upload it directly to ChatGPT Ads. Remind them of any open items you flagged in Step 1 (missing images, unconfirmed conversion event ID) that need resolving before or after the campaign goes live.
