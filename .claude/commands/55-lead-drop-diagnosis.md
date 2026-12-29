---
description: Read-only diagnosis of why leads dropped - walks delivery, tracking set, CTR/CVR, impression share, bids, negatives, landing pages and noise down to keyword level
---

Diagnose a lead drop for client **$1**. Optional arguments after the slug: a period (`--days 7`, or `--from/--to` and `--base-from/--base-to`). Read-only, never changes the account. Write everything in English unless the user asks for another language.

## Step 1 - Run it
`.venv/bin/python3 scripts/lead_drop_diagnosis.py $ARGUMENTS`

Default: current = last 7 complete days, baseline = the 7 days before. If the user names two periods, pass them as `--from/--to` and `--base-from/--base-to`. Log is saved to `clients/<slug>/reports/lead_drop_diagnosis_YYYY-MM-DD.log`.

## Step 2 - Read the output in this order (never skip a stage)
0. Delivery: paused campaigns, budget, disapproved ads/keywords, site uptime.
1. Lead actions: LEAD DEFINITION = the actions listed in the client's `conversion_actions` in `clients.json` (for example calls and forms); without that key, the Google Ads Conversions column; address / directions clicks are only "extra signals", the Google Ads Conversions column is shown for reference. Report only whether a LEAD action changed (stopped recording, demoted); changes to extra/other actions have no effect on leads. NEVER say the conversion setup is wrong or tracking is broken: the user configures it correctly. If the set changed, say the drop is partly a counting change and quote the "Leads incl. secondary" row.
2. Funnel math: leads = impressions x CTR x CVR. Name the factor that moved most, then go down to campaigns, ad groups and keywords. Check the "biggest gains" table: one campaign improving can hide another that got worse. Never conclude from account totals alone.
3. Reach: Search IS, abs top IS, bid strategy and BOTH lost-IS causes: Lost IS (budget) = needs more daily budget; Lost IS (rank) = the auction was lost on bid x quality, and with manual CPC the lever is a HIGHER MAX CPC (name the campaign, ad group or keyword, the current avg CPC / max CPC and the lost-rank %). Always check both, not only budget. Also and the change history (what WE changed, with date and user). Tie every lead change to a change date or an IS/position change when the data supports it, with real numbers ("keyword X had 3 leads at 70% abs top IS, now 0 leads at 30%").
4. CTR: compare with the campaign's own baseline and 8-week history first, then with the other same-country lead-gen accounts (peer table). Say what to lift only as "CTR is below baseline / below peers", no ad-copy advice unless asked.
5. CPC / bids: which daily CPC level produced the most leads. If a bid or target change preceded the drop, say so.
6. Own negatives: converting baseline search terms now blocked. Show each phrase and judge it against `clients/<slug>/client-brief.md` (KEEP/EXCLUDE rules). Never restore a negative just because the term converted; recommend restoring only phrases that are genuine customer queries, and ask for approval before any account write.
7. Landing / device: CVR per device and landing page, final URL changes. If CTR, CPC and position are fine and CVR fell, say "the problem is on the page / form / mobile experience" and point at the device or URL with numbers. The user inspects the site.
8. Weekday / YoY / noise: compare each current day to the typical same weekday, YoY only when data exists. Seasonality and statistical noise are LAST-resort explanations: use them only when stages 0-7 are clean. With under ~12 baseline leads say plainly that the change may be noise. If the baseline contains the campaign launch (NOTE line), say the baseline is a ramp-up week.

## Step 3 - Answer format (fixed)
1. **Summary table first**: Stage | Status | Fact | Reference | Verdict, one line per stage (the script's SUMMARY, corrected by your judgement).
2. **Then one section per stage** with campaigns, ad groups, keywords, dates, IS and CTR numbers. Concrete, e.g. "3 leads from 'boiler repair near me' in the baseline, abs top IS fell 60% -> 25% on 12-15, leads now 0".
3. **Root cause + fixes**: ranked list "what to change to get leads back to the previous level" (bids/budget, restore a specific negative after review, URL, device-specific issue). Mark each fix as needing approval; do not apply anything.
4. If the user asked for another language or a client summary, translate the final answer only.

Rules: no em dash (use -), leads = the client's `conversion_actions`, never the Google Ads primary column unless the client has no `conversion_actions` (use `--lead-def primary` only if the user asks). Do not volunteer unrelated analysis.
