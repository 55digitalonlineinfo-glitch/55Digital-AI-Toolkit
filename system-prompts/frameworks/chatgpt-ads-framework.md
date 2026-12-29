# ChatGPT Ads (OpenAI) — Structure & Best Practices Framework

This is a new, immature ad platform (few benchmarks yet, features still in development) — treat every account as test & learn, not a mature Google Ads account. Read this before proposing or building any ChatGPT Ads structure.

## 1. The structure is flat, and that's the whole job

```
Campaign → Ad Group → Ad (creative) → Context Hints
```

No keyword match types, no Search Terms report, no classic keyword expansion loop. Almost all of the SEM work moves into three things: planning the structure, writing the ads, and writing the context hints.

## 2. Campaign = category, never a problem

The campaign should be a broad category. The ad group is where a specific problem/theme lives. Getting this backwards collapses the account into one ad group per campaign and loses the ability to test problem-framing within a category.

**Wrong:** `Acme Cosmetics → Dry skin → ...`
**Right:** `Acme Cosmetics → Face skincare → [ad group: Dry skin] / [ad group: Blemishes] / [ad group: Skin barrier]`

This gives you multiple ad groups per campaign, each one a distinct problem/theme, each with its own context hints and its own ad(s).

## 3. One theme, one or many products — this is the thing to A/B test

Within an ad group (theme/problem), decide how many products/SKUs answer it:

- **Variant 1 — 1 theme → 1 product.** Tightest mapping. Ad group "Dry skin" → hints about dry skin → one SKU (e.g. Moisturising Cream). Simple, but you're betting the whole theme on one product.
- **Variant 2 — 1 theme → 2-3 products.** Same theme, same hints, multiple related SKUs each with their own ad. The model decides which product best answers the specific user question. Good when several products genuinely solve the same stated problem.

When in doubt, and especially on a first campaign, run both variants side by side on comparable themes to learn which performs — genuinely one of the only real "SEM levers" this platform gives you today.

## 4. Ad copy — hard limits, not soft guidance

- **Title: 24 characters max.**
- **Description/copy: 48 characters max.**

These are enforced at the bulk-upload/template level (not the 50/100 sometimes quoted informally) — always validate against 24/48 before generating a file. The interface does *not* reject longer text outright, but truncates it, and the user has to hover or click through to read the rest. **Put the most important information first** — never bury the offer or CTA past character ~20.

## 5. Creative — no text in images

The single highest-value creative insight from early launches:

- Images render small; on desktop text in them is often unreadable, on mobile worse.
- **Do:** clean product/brand visuals, minimal-to-zero text.
- **Don't:** claim-heavy, "Google-Ads-style" creative packed with text and badges.
- Format: square, up to 1200×1200 px (min ~640×640), PNG or JPG.

## 6. Context hints are not keywords

This is the most common mistake carried over from Google Ads muscle memory.

- **Not** a keyword list, not match types, not something to "expand."
- **Write them as natural-language questions/statements describing the user's intent or conversation context** — the way a real person would phrase a question to ChatGPT, or the way you'd write an audience signal for PMax.
- No hard max per ad group — but keep them tightly on-theme for that specific ad group's problem, not account-wide generic phrasing.
- Good: `"how do I moisturize very dry skin"`, `"what helps dehydrated skin"`, `"which bike is best for a school run"`.
- Bad: `"dry skin"`, `"family bike"` (bare keyword fragments — thin, not conversational).

### 6a. Question patterns to mix - use these as the model, not a template to copy verbatim

Hints tend to cluster into recurring question *types*. When drafting hints for a new client, generate a mix of these types for each ad group's specific theme (roughly 5-15 per ad group), not 10 variations of the same phrasing. All examples below are invented:

- **Where/availability:** `"where can I buy a city e-bike near me"`, `"which shop has e-bikes in stock"` - "where can I get/do X" framing, strong for retail and local.
- **Recommendation-seeking:** `"which e-bike should I consider for commuting"`, `"what is a good e-bike for a beginner"` - the person wants a pick, not just information.
- **Comparison:** `"hub motor vs mid-drive e-bike"`, `"is a step-through frame or a classic frame better for errands"` - explicit head-to-head framing.
- **Problem/scenario framing:** `"I arrive at work sweaty from cycling, what can I do"`, `"can I carry two kids on a bike"` - starts from a concrete situation, not the category name.
- **Planning/list-building:** `"help me plan what I need to start cycling to work"` - asks the model to *do* something.
- **Finance/offers:** `"can I pay for an e-bike in instalments"` - worth its own ad group whenever the category has a financeable price point.
- **Full conversational statements, not just questions:** `"I ride in the city most days and want a bike that is easy to carry upstairs. What would you recommend?"` - longer, first-person scene-setting is legitimate and mixes well with shorter hints in the same ad group.

**Anti-pattern, do not do this:** bare product or model names as hints (`"city e-bike"`, `"cargo bike"`) with no question framing at all. That is a plain keyword list, which is exactly what §6 says not to do - a real ChatGPT user does not type a bare name, they ask something about it.

### 6b. A second hint style: describing the situation, not asking the question

Everything in §6/§6a is written as a *question* the user might type. There's a second, equally valid style: a hint written as a third-person description of the person and situation a relevant conversation would come from, rather than the question itself. This comes from agency guidance focused on OpenAI Ads - the core argument is that a hint isn't a keyword, it's a **context**, and a fuller situational description gives the matching system more of that context than a single question does.

**The construction formula:** `HINT = USER + NEED + CONTEXT + INTENT MOMENT`

Example: User = "digital marketing teams" + Need = "automate reporting" + Context = "high-volume multichannel campaigns" + Intent moment = "comparing tools" → *"Digital marketing teams that are evaluating and comparing tools to automate multichannel campaign reporting and reduce manual processes."*

Side by side, same underlying need, two valid hint styles:

| Question-style (§6/§6a) | Situation-style (§6b) |
|---|---|
| `"which bike is best for a school run"` | `"A parent comparing cargo bikes who needs two child seats and somewhere to put the shopping."` |
| `"where can I buy a city e-bike near me"` | `"Someone starting to commute by bike who wants a reliable shop with servicing, without overpaying."` |

**Intent-stage segmentation** (useful for organizing situation-style ad groups specifically, though it applies to either style):
- **Aspiration/Discovery** — exploring ideas or general improvements. Ad focus: educational, value-driven.
- **Consideration/Evaluation** — comparing named alternatives. Ad focus: differentiation, proof points.
- **Decision/Conversion** — ready to act. Ad focus: low-friction, direct CTA.

**Best practices specific to this style:** write it the way a real person would be described, not as internal segment/taxonomy language; use high-intent verbs (compare, evaluate, implement, switch, request) where the category supports them; don't let the hint collapse into a price-only pitch — situational/infrastructure context (e.g. "already using X, wants to connect Y") sharpens matching far more than a discount mention would.

**Which style to use — always ask, never default silently.** Question-style and situation-style are both legitimate and the right choice is client- and even ad-group-dependent (a "where do I buy this" retail moment reads naturally as a question; a considered, multi-factor B2B or big-ticket purchase reads naturally as a situation). Step 1 of `/55-chatgpt-ads-structure` asks the client which to use, or whether to test both in parallel — don't pick one unprompted.

## 7. Targeting is contextual, not query-matched

There is no Search Terms report and no keyword matching to audit. The model reads the conversation and decides contextually when a brand/product is relevant; context hints are the signal that helps it decide, not a trigger list. Don't promise a client "we'll see what triggered the ad" the way Search does — that visibility doesn't exist yet.

## 8. Measurement

- UTMs are supported — always put a tracking suffix on the `link` field (for example `?utm_source=chatgpt&utm_medium=cpc&utm_campaign=<name>`).
- CID/mediacode-style platform-native tracking was not confirmed working at the time of writing — don't promise it, rely on UTMs.
- Conversion campaigns need exactly one `conversion_event_setting_ids` value (JSON array of one ID) — get this ID from the client's OpenAI Ads account before building a Conversions-objective campaign; for Views/Clicks objectives it's not required.

## 9. Brand safety

Whitelisting and negative-phrase control exist as a conversation to have directly with OpenAI for clients that need extra brand safety guarantees — not something configurable purely from the bulk template.

## 10. Third-party verification (IAS / DoubleVerify)

Not confirmed available at the time of writing. Flag this proactively for any client whose stack requires third-party viewability/verification sign-off before spend.

## 11. Bulk upload — always go this route for anything non-trivial

The platform has a working bulk upload template (3 sheets: `campaigns`, `adgroups`, `ads`) that links rows by exact name match (`campaign_name` in adgroups must match a `campaign_name` in campaigns; `adgroup_name` in ads must match an `adgroup_name` in adgroups). For anything beyond a single throwaway test, build the file and import it rather than clicking through the UI. See `scripts/ads/chatgpt_ads_builder.py` and `/55-chatgpt-ads-structure`.

### Exact bulk-upload schema (validate every file against this before handing it to the user)

**`campaigns` sheet**
| Column | Required? | Notes |
|---|---|---|
| `campaign_name` | Required | No special characters. |
| `budget_max` | Required | Number, account currency. |
| `budget_type` | Optional | `Daily` or `Lifetime` — prefer `Daily` for predictable pacing (campaign total budget has no pacing yet). |
| `launch_date` | Optional | |
| `end_date` | Optional | |
| `objective` | Optional | `Views`, `Clicks`, or `Conversions` — decides ad group bidding (CPM / CPC / oCPC). |
| `conversion_event_setting_ids` | Required for Conversions objective | JSON array with exactly one ID, e.g. `["6a983810d0dc81a2b8a870d14eae57f1"]`. |
| `target_countries` | Optional | JSON array of 2-letter country codes, e.g. `["PL"]`. |

**`adgroups` sheet**
| Column | Required? | Notes |
|---|---|---|
| `campaign_name` | Required | Must exactly match a `campaign_name` in the campaigns sheet. |
| `adgroup_name` | Required | No special characters. This is the theme/problem. **Minimum 3 characters** - the platform's own upload validator rejected 2-character names ("X5", "X7") with "Ad group name must be at least 3 characters" even though this isn't documented anywhere in the template's own row 2/3 text — `chatgpt_ads_builder.py`'s validator doesn't check for it either, so catch short model-name-only ad group names yourself before building. |
| `max_bid` | Required for Clicks/Conversions objectives | CPC/CPM/effective-CPA ceiling depending on objective. |
| `Context Hints` | Optional (no max) | JSON array of natural-language hint strings. |

**`ads` sheet**
| Column | Required? | Notes |
|---|---|---|
| `adgroup_name` | Required | Must exactly match an `adgroup_name` in the adgroups sheet. |
| `title` | Required | **Max 24 characters.** |
| `copy` | Required | **Max 48 characters.** |
| `link` | Required | Destination URL, UTMs/CID suffix recommended. |
| `image_link` | Required | Hosted image URL, square, 640-1200px, PNG/JPG. |

Rows 1-3 of every sheet in the real template are header/required-optional/description rows, not data — row 1 is the column header, row 2 says Required/Optional, row 3 is a human-readable description. Real data starts at row 4. Preserve rows 1-3 verbatim when generating a new file so it stays a drop-in replacement for the platform's own template.
