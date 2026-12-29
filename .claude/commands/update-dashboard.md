---
description: Rebuild the local dashboard and push it live to the hosted copy workers use
---

Rebuild and redeploy the dashboard (same steps the hourly automation runs).

1. Run: `bash scripts/run_dashboard_build.sh`
   - This regenerates `dashboard/index.html` from current client briefs/reports/scripts, then uploads it to Hostinger via `scripts/deploy_dashboard.sh`.
   - If `scripts/.hostinger-credentials` is missing, the deploy step skips itself silently — tell the user if that happens, since it means only the local file updated, not the hosted copy.
2. Verify the live page updated by checking the hosted dashboard URL returns `200`.
   - If credentials aren't available or the check fails, say so plainly rather than assuming success.
3. Report back briefly: confirm it rebuilt (mention client/report counts from the build output) and that the hosted copy is current.

## Optional: Meta Ads cards
Clients that also run Meta Ads get extra Overview cards from `clients/<slug>/data/meta_pulse.json`. There is no Meta API key in this toolkit: if the Meta Ads connector is connected, pull the numbers read-only (never guess or reuse old ones), write the file, then rebuild. Shape:

```json
{"date": "YYYY-MM-DD", "account_id": "...",
 "budget": {"monthly_budget": 0, "mtd_spend": 0, "currency": "USD", "actual_pct": 0, "expected_pct": 0, "status": "ok|flag", "direction": null},
 "campaigns": [{"name": "...", "spend": 0, "results": 0, "result_label": "leads"}],
 "conversion_flags": [], "conversion_summary": "one sentence",
 "trend": [{"date": "DD.MM", "cost": 0, "conv_value": 0, "roas": 0}]}
```
Spend and pacing run from the 1st of the month through yesterday.

