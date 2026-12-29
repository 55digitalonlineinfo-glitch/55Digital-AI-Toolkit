---
description: Launch a time-limited sale in Google Ads - labelled sale ads, sitelinks with end date, promotion assets, switch back after the end date
---

# Google Ads promo

Request: $ARGUMENTS

Answer the user in their language. Client IDs come from `clients.json`, rules from `clients/<slug>/client-brief.md`.

## 1. Collect the inputs

Per offer: model or service, discount (amount in the account currency, or percent), landing URL. Overall: end date, budget until the end date, extra sitelinks to keep (stock, service, other offers). Ask only for what is missing. If the site blocks you, ask the user to confirm the prices or send screenshots; never bypass the block.

## 2. Read the account (no writes)

- Find the campaigns and ad groups for each offer, plus the brand campaigns. Prefer enabling existing paused campaigns over creating new ones.
- Look at how this client ran the last sale (check their `clients/<slug>/` folder for earlier scripts): ad labels, ad group sitelinks, promotion assets.
- Check current budgets, shared budgets, bidding, campaign end dates and remaining account budget.

## 3. Show the full plan and wait for approval

Show every campaign, budget (old -> new), every ad text, sitelink and promotion. Approval of the approach is not approval of the list.

## 4. What gets created

1. **Sale ads:** one new RSA per enabled ad group, label `sale_DD.MM`, with every field filled: 15 headlines and 4 descriptions, all pinned.

   | Pin | Count | Content |
   |---|---|---|
   | HEADLINE_1 | 5 | product or brand, matching the ad group's topic in general wording ("Acme Trail Bike", "New Acme Trail Bike", "Trail Bike in stock"). Do not turn individual keywords into headlines. Business name goes in HEADLINE_3, except in a dealer-name ad group |
   | HEADLINE_2 | 5 | promo only: amount/percent, deadline. Never trim, model year or other text |
   | HEADLINE_3 | 5 | call to action only ("Book a test ride", "Check the price") |
   | DESCRIPTION_1 | 2 | the offer: product + discount + deadline |
   | DESCRIPTION_2 | 2 | why us (business, stock, address) + call to action |

   Any D1 must read well next to any D2, without repeating it. Same for the headlines: every H1 + H2 + H3 combination must make sense. All 15 headlines and 4 descriptions are different texts. If there are not enough confirmed facts to fill a field, say so instead of inventing one. Trim names go in descriptions, only when confirmed. Include the deadline in several H2 headlines and both D1. Final URL = the offer page, plus both display path fields (max 15 chars each). Brand ad groups: H2 has no model names, only the general offer ("Discounts up to <max> on all models"); the specific models with their discounts go in the descriptions.

   **Performance Max** (when the sale includes a PMax campaign): no pinning, fill each asset group to its own maximum: 15 headlines (30 chars, at least one up to 15), 5 long headlines (90), 5 descriptions (90, at least one up to 60), business name (25), up to 20 images (landscape, square, portrait), up to 5 logos, videos the client has, search themes. Keep the same mix of product, promo and call to action. Use only real client images and videos; list what is missing.
2. **Ongoing ads:** the ads enabled right now get label `ongoing` and are paused. Leave already paused ads alone.
3. **Sitelinks at ad group level** with `sitelink_asset.end_date`. The ad group's own model goes first, then the other offers, stock, service.
4. **Promotion assets**, linked at campaign level: `promotion_target` (max 20 chars), `money_amount_off` or `percent_off` (30% = 300000), `language_code`, `end_date`, `redemption_end_date`, final URL. Each model campaign gets its own, brand campaigns get all.
5. **Budgets:** total daily = budget / days left.
6. **Switch back (manual Google Ads rules):** the Google Ads API cannot create automated rules. Do not write a script or a launchd job for this. Ask the user to create the two rules by hand and give them ready values: Tools > Bulk actions > Rules > new ad rule; (a) pause ads with label `sale_DD.MM`, (b) enable ads with label `ongoing`, limited to the sale campaigns (list their names, `ongoing` is reused across the account); frequency once, on the day after the end date. If campaigns have an end date, say that the ongoing ads will not serve until it is removed.

## 5. Apply

Save the script as `clients/<slug>/scripts/promo_<name>_<yyyy_mm>.py` with a header comment. Run with `validate_only` first, then apply. Create new ads before pausing old ones, enable campaigns last, make re-runs safe (no duplicate ads or assets).

## 6. Verify and report

Query the account: campaign status, daily total, ads per label and their review status, sitelinks, promotions. Remind the user to create the two switch-back rules. End with a short client summary, ready to forward.

## Rules

- Ad copy in the language of the client's landing page only.
- No phone numbers in ads. No em dash (use a hyphen).
- Headlines max 30 characters, descriptions 90, sitelink text 25, sitelink descriptions 35. Check every length in code before showing the plan.
- Never claim a discount or attribute that the user or the landing page has not confirmed.
