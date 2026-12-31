#!/usr/bin/env python3
"""
55Digital AI Toolkit - ChatGPT Ads Bulk Upload Builder
=============================================================
Purpose  : Turn a structured plan (campaigns / ad groups / ads, built
           interactively with the client via /55-chatgpt-ads-structure) into a
           bulk-upload .xlsx that matches OpenAI's own ChatGPT Ads template
           byte-for-byte on structure: same 3 sheets (campaigns, adgroups,
           ads), same column headers, same rows 1-3 (header / required-optional
           / description) verbatim, real data starting row 4 — so the output
           is a drop-in replacement for OpenAI's template, ready to import.

           Validates every row against the platform's hard rules before
           writing anything (see system-prompts/frameworks/chatgpt-ads-framework.md
           for the full rule set this encodes):
             - ads.title <= 24 chars, ads.copy <= 48 chars (hard platform limit)
             - adgroups.campaign_name and ads.adgroup_name must reference a
               name that actually exists in the sheet above (bulk upload
               links rows by exact name match, not an ID)
             - campaigns.objective in {Views, Clicks, Conversions}
             - Conversions objective requires exactly one
               conversion_event_setting_ids value
             - Clicks/Conversions objective requires adgroups.max_bid
             - campaigns.target_countries are 2-letter codes
             - campaigns.budget_type in {Daily, Lifetime} (Daily recommended
               for predictable pacing per platform's own template note)
           Errors block file generation. Warnings (e.g. a name with unusual
           punctuation, a context hint that reads like a bare keyword instead
           of a natural-language phrase) are printed but don't block --
           surface them to the user before they upload.

Usage    : python3 scripts/chatgpt_ads_builder.py validate <plan.json>
           python3 scripts/chatgpt_ads_builder.py build <plan.json> --out <output.xlsx>

           plan.json shape:
           {
             "campaigns": [
               {"campaign_name": str, "budget_max": number, "budget_type": "Daily"|"Lifetime",
                "launch_date": "YYYY-MM-DD"?, "end_date": "YYYY-MM-DD"?,
                "objective": "Views"|"Clicks"|"Conversions",
                "conversion_event_setting_ids": [str]?, "target_countries": [str]?}
             ],
             "adgroups": [
               {"campaign_name": str, "adgroup_name": str, "max_bid": number?,
                "context_hints": [str]?, "hint_style": "question"|"situational"?}
             ],
             "ads": [
               {"adgroup_name": str, "title": str, "copy": str, "link": str, "image_link": str}
             ]
           }

           adgroups[].hint_style is optional and purely cosmetic (see
           framework doc §6 vs §6b for what the two styles mean) — set it
           whenever a plan is deliberately testing both hint styles side by
           side (one ad group per theme per style, same products/ads
           duplicated under each), so build_workbook() can tint each
           ad group's row (and its ads' rows on the ads sheet, matched by
           adgroup_name) a light, distinct color per style. Leave unset for
           a plan using a single hint style throughout — rows then fall
           back to plain alternating grey banding, no color coding.
"""

import argparse
import json
import re
import sys
from pathlib import Path

from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

TITLE_MAX = 24
COPY_MAX = 48
VALID_OBJECTIVES = {"Views", "Clicks", "Conversions"}
VALID_BUDGET_TYPES = {"Daily", "Lifetime"}
VALID_HINT_STYLES = {"question", "situational"}
COUNTRY_CODE_RE = re.compile(r"^[A-Z]{2}$")
# Loose check: flags names with characters beyond letters/digits/spaces and a
# handful of punctuation marks the platform's own examples already use in
# production (colon, parens, ampersand, hyphen, apostrophe). Warning only —
# "no special characters" in the template's own description row is not
# strictly enforced (OpenAI's own example file uses ":", "(", ")", "&").
UNUSUAL_CHAR_RE = re.compile(r"[^\w\s:()&\-'.,ąćęłńóśźżĄĆĘŁŃÓŚŹŻäöüßÄÖÜàâçéèêëîïôûùüÿñæœ]", re.UNICODE)

CAMPAIGNS_HEADERS = [
    "campaign_name", "budget_max", "budget_type", "launch_date", "end_date",
    "objective", "conversion_event_setting_ids", "target_countries",
]
CAMPAIGNS_ROW2 = [
    "Required", "Required", "Optional", "Optional", "Optional", "Optional",
    "Required for conversion campaigns", "Optional",
]
CAMPAIGNS_ROW3 = [
    "How we will identify each campaign (no special characters).",
    "Maximum you will spend on this campaign in your account's currency.",
    "Lifetime or daily. For more predictable pacing, select daily budget. Campaign total budget does not yet have pacing enabled.",
    "When this campaign should start",
    "When this campaign should end (if budget does not run out first)",
    "Views, clicks, or conversions - this will decide adgroup bidding of CPM, CPC, or oCPC",
    "For conversion campaigns, provide exactly one conversion event setting ID as a JSON array.",
    "List of countries you'd like to target (AT, AU, BE, BG, BR, CA, CH, CY, CZ, DE, DK, EE, ES, FI, FR, GB, GR, HR, HU, IE, IN, IS, IT, JP, KR, LI, LT, LU, LV, MT, MX, NL, NO, NZ, PL, PT, RO, SE, SI, SK, US) (2-letter country codes only)",
]

ADGROUPS_HEADERS = ["campaign_name", "adgroup_name", "max_bid", "Context Hints"]
ADGROUPS_ROW2 = ["Required", "Required", "Required for click and conversion campaigns", "Optional (no max)"]
ADGROUPS_ROW3 = [
    "The campaign that this adgroup belongs to. Please match this to the appropriate CampaignID from the Campaign schema",
    "How we will identify each AdGroup (no special characters).",
    "Maximum bid in your account's currency. Clicks: maximum CPC. Views: maximum CPM. Conversions: the most you're willing to bid per conversion; we use predicted conversion rate to convert it to a per-click auction bid. You're billed per click.",
    "A JSON array of context hints for the adgroup with each hint wrapped in quotes.\nNo max on context hints per adgroup.",
]

ADS_HEADERS = ["adgroup_name", "title", "copy", "link", "image_link"]
ADS_ROW2 = ["Required", "Required - max 24 chars", "Required - max 48 chars", "Required", "Required"]
ADS_ROW3 = [
    "The adgroup this creative belongs to. Please match this with the appropriate AdGroupID from the AdGroups schema.",
    "Title for the ad (max 24 characters)",
    "Copy for the ad (max 48 characters)",
    "What will happen when the user clicks this ad. For links, you may include UTMs or other tracking suffixes. This can be a URL, an app install link, or a deep link to a product or search.",
    "The URL for your image. The image should be square and at least 640 x 640 but no larger than 1200 x 1200. PNG and JPG accepted.",
]


def load_plan(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def validate(plan, allow_over_limit=False, allow_incomplete=False):
    errors = []
    warnings = []

    campaigns = plan.get("campaigns", [])
    adgroups = plan.get("adgroups", [])
    ads = plan.get("ads", [])

    if not campaigns:
        errors.append("plan has no campaigns")
    if not adgroups:
        errors.append("plan has no adgroups")
    if not ads:
        errors.append("plan has no ads")

    campaign_names = set()
    for i, c in enumerate(campaigns):
        tag = f"campaigns[{i}] '{c.get('campaign_name', '?')}'"
        name = c.get("campaign_name")
        if not name:
            errors.append(f"{tag}: missing campaign_name")
            continue
        if name in campaign_names:
            errors.append(f"{tag}: duplicate campaign_name")
        campaign_names.add(name)
        if UNUSUAL_CHAR_RE.search(name):
            warnings.append(f"{tag}: campaign_name has unusual punctuation, double-check it's intentional")

        if c.get("budget_max") in (None, ""):
            errors.append(f"{tag}: missing budget_max")

        budget_type = c.get("budget_type")
        if budget_type and budget_type not in VALID_BUDGET_TYPES:
            errors.append(f"{tag}: budget_type must be one of {sorted(VALID_BUDGET_TYPES)}, got {budget_type!r}")

        objective = c.get("objective")
        if objective and objective not in VALID_OBJECTIVES:
            errors.append(f"{tag}: objective must be one of {sorted(VALID_OBJECTIVES)}, got {objective!r}")

        if objective == "Conversions":
            ids = c.get("conversion_event_setting_ids") or []
            if len(ids) != 1:
                (warnings if allow_incomplete else errors).append(f"{tag}: Conversions objective requires exactly one conversion_event_setting_ids value, got {len(ids)}")

        countries = c.get("target_countries") or []
        for code in countries:
            if not COUNTRY_CODE_RE.match(code):
                errors.append(f"{tag}: target_countries value {code!r} is not a 2-letter uppercase code")

    adgroup_names = set()
    adgroup_campaign_map = {}
    for i, ag in enumerate(adgroups):
        tag = f"adgroups[{i}] '{ag.get('adgroup_name', '?')}'"
        name = ag.get("adgroup_name")
        campaign_name = ag.get("campaign_name")
        if not name:
            errors.append(f"{tag}: missing adgroup_name")
            continue
        if len(name) < 3:
            errors.append(f"{tag}: adgroup_name must be at least 3 characters (the upload validator rejects shorter names, so use brand plus model)")
        if not campaign_name:
            errors.append(f"{tag}: missing campaign_name")
        elif campaign_name not in campaign_names:
            errors.append(f"{tag}: campaign_name {campaign_name!r} does not match any campaigns[].campaign_name")
        if name in adgroup_names:
            errors.append(f"{tag}: duplicate adgroup_name (adgroup_name must be unique across the whole plan, not just per campaign)")
        adgroup_names.add(name)
        adgroup_campaign_map[name] = campaign_name
        if UNUSUAL_CHAR_RE.search(name):
            warnings.append(f"{tag}: adgroup_name has unusual punctuation, double-check it's intentional")

        objective = next((c.get("objective") for c in campaigns if c.get("campaign_name") == campaign_name), None)
        if objective in ("Clicks", "Conversions") and ag.get("max_bid") in (None, ""):
            errors.append(f"{tag}: max_bid required for a {objective} campaign")

        hints = ag.get("context_hints") or []
        for h in hints:
            words = h.strip().split()
            if len(words) <= 2:
                warnings.append(f"{tag}: context hint '{h}' reads like a bare keyword, not a natural-language question/phrase — see framework doc section 6")

        hint_style = ag.get("hint_style")
        if hint_style and hint_style not in VALID_HINT_STYLES:
            warnings.append(f"{tag}: hint_style {hint_style!r} not recognized (expected one of {sorted(VALID_HINT_STYLES)}) — row won't be color-coded")

    for i, ad in enumerate(ads):
        tag = f"ads[{i}] '{ad.get('title', '?')}'"
        adgroup_name = ad.get("adgroup_name")
        if not adgroup_name:
            errors.append(f"{tag}: missing adgroup_name")
        elif adgroup_name not in adgroup_names:
            errors.append(f"{tag}: adgroup_name {adgroup_name!r} does not match any adgroups[].adgroup_name")

        title = ad.get("title", "")
        copy = ad.get("copy", "")
        if not title:
            errors.append(f"{tag}: missing title")
        elif len(title) > TITLE_MAX:
            (warnings if allow_over_limit else errors).append(f"{tag}: title is {len(title)} chars, max {TITLE_MAX} — {title!r}")
        if not copy:
            errors.append(f"{tag}: missing copy")
        elif len(copy) > COPY_MAX:
            (warnings if allow_over_limit else errors).append(f"{tag}: copy is {len(copy)} chars, max {COPY_MAX} — {copy!r}")

        if not ad.get("link"):
            (warnings if allow_incomplete else errors).append(f"{tag}: missing link")
        if not ad.get("image_link"):
            (warnings if allow_incomplete else errors).append(f"{tag}: missing image_link")

    # Warn (not error) about ad groups / campaigns with no ads/adgroups at all
    ads_by_adgroup = {}
    for ad in ads:
        ads_by_adgroup.setdefault(ad.get("adgroup_name"), 0)
        ads_by_adgroup[ad.get("adgroup_name")] += 1
    for name in adgroup_names:
        if not ads_by_adgroup.get(name):
            warnings.append(f"adgroup '{name}' has zero ads")
    for name in campaign_names:
        if not any(ag.get("campaign_name") == name for ag in adgroups):
            warnings.append(f"campaign '{name}' has zero ad groups")

    return errors, warnings


def _write_sheet(ws, headers, row2, row3, rows, row_to_cells):
    ws.append(headers)
    ws.append(row2)
    ws.append(row3)
    for row in rows:
        ws.append(row_to_cells(row))


# Visual styling only — the platform's bulk-upload parser reads cell values by
# column header, not formatting, so none of this affects import behavior.
# Brand-neutral palette: deep slate header, muted blue-grey accents.
HEADER_FILL = PatternFill("solid", fgColor="2F3B4C")
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
ROW2_FILL = PatternFill("solid", fgColor="E8EAED")
ROW2_FONT = Font(italic=True, bold=True, color="4A5568", size=9)
ROW3_FILL = PatternFill("solid", fgColor="F4F5F7")
ROW3_FONT = Font(italic=True, color="7A8699", size=9)
BAND_FILL = PatternFill("solid", fgColor="F7F9FC")
THIN_BORDER = Border(*(Side(style="thin", color="D9DCE1") for _ in range(4)))
DATA_FONT = Font(size=10)

# Columns that benefit from wrapped text + extra width (long free-text content).
WRAP_COLUMNS = {"Context Hints", "copy", "link", "campaign_name"}
# Columns that read better centered (short codes/numbers/dates).
CENTER_COLUMNS = {"budget_max", "budget_type", "launch_date", "end_date", "objective", "max_bid", "target_countries", "conversion_event_setting_ids"}

COLUMN_WIDTH_OVERRIDES = {
    "Context Hints": 70,
    "link": 55,
    "image_link": 45,
    "copy": 45,
    "title": 24,
    "adgroup_name": 28,
    "campaign_name": 24,
}

# Light, subtle tints for the two context-hint styles (framework §6 vs §6b) —
# (base, alternate) so banding still reads within a single style's block.
HINT_STYLE_FILLS = {
    "question": (PatternFill("solid", fgColor="EAF2FB"), PatternFill("solid", fgColor="DCEAFA")),
    "situational": (PatternFill("solid", fgColor="FDF2E9"), PatternFill("solid", fgColor="FBE7D6")),
}


def _style_sheet(ws, headers, n_data_rows, row_styles=None):
    row_styles = row_styles or [None] * n_data_rows
    for col_idx, name in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        for r, fill, font in ((2, ROW2_FILL, ROW2_FONT), (3, ROW3_FILL, ROW3_FONT)):
            c = ws.cell(row=r, column=col_idx)
            c.fill = fill
            c.font = font
            c.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

        wrap = name in WRAP_COLUMNS
        align = "center" if name in CENTER_COLUMNS else "left"
        for r in range(4, 4 + n_data_rows):
            c = ws.cell(row=r, column=col_idx)
            c.font = DATA_FONT
            c.border = THIN_BORDER
            c.alignment = Alignment(horizontal=align, vertical="top", wrap_text=wrap)
            style_key = row_styles[r - 4]
            tint = HINT_STYLE_FILLS.get(style_key)
            if tint:
                c.fill = tint[(r - 4) % 2]
            elif (r - 4) % 2 == 1:
                c.fill = BAND_FILL

        width = COLUMN_WIDTH_OVERRIDES.get(name)
        if width is None:
            col_cells = [ws.cell(row=r, column=col_idx) for r in range(1, 4 + n_data_rows)]
            length = max((len(str(c.value)) for c in col_cells if c.value is not None), default=10)
            width = min(max(length + 2, 12), 60)
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    ws.row_dimensions[1].height = 28
    ws.row_dimensions[2].height = 24
    ws.row_dimensions[3].height = 36
    for r in range(4, 4 + n_data_rows):
        ws.row_dimensions[r].height = 30

    ws.freeze_panes = "A4"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{3 + n_data_rows}"


def build_workbook(plan):
    from openpyxl import Workbook

    wb = Workbook()
    wb.remove(wb.active)

    ws_c = wb.create_sheet("campaigns")
    campaigns = plan.get("campaigns", [])
    _write_sheet(
        ws_c, CAMPAIGNS_HEADERS, CAMPAIGNS_ROW2, CAMPAIGNS_ROW3,
        campaigns,
        lambda c: [
            c.get("campaign_name"),
            c.get("budget_max"),
            c.get("budget_type"),
            c.get("launch_date"),
            c.get("end_date"),
            c.get("objective"),
            json.dumps(c["conversion_event_setting_ids"], ensure_ascii=False) if c.get("conversion_event_setting_ids") else None,
            json.dumps(c["target_countries"], ensure_ascii=False) if c.get("target_countries") else None,
        ],
    )
    _style_sheet(ws_c, CAMPAIGNS_HEADERS, len(campaigns))

    ws_ag = wb.create_sheet("adgroups")
    adgroups = plan.get("adgroups", [])
    _write_sheet(
        ws_ag, ADGROUPS_HEADERS, ADGROUPS_ROW2, ADGROUPS_ROW3,
        adgroups,
        lambda ag: [
            ag.get("campaign_name"),
            ag.get("adgroup_name"),
            ag.get("max_bid"),
            json.dumps(ag["context_hints"], ensure_ascii=False) if ag.get("context_hints") else None,
        ],
    )
    adgroup_style_map = {ag.get("adgroup_name"): ag.get("hint_style") for ag in adgroups}
    _style_sheet(ws_ag, ADGROUPS_HEADERS, len(adgroups), row_styles=[ag.get("hint_style") for ag in adgroups])

    ws_ads = wb.create_sheet("ads")
    ads = plan.get("ads", [])
    _write_sheet(
        ws_ads, ADS_HEADERS, ADS_ROW2, ADS_ROW3,
        ads,
        lambda ad: [ad.get("adgroup_name"), ad.get("title"), ad.get("copy"), ad.get("link"), ad.get("image_link")],
    )
    _style_sheet(ws_ads, ADS_HEADERS, len(ads), row_styles=[adgroup_style_map.get(ad.get("adgroup_name")) for ad in ads])

    return wb


def cmd_validate(args):
    plan = load_plan(args.plan)
    errors, warnings = validate(plan, args.allow_over_limit, args.allow_incomplete)
    for w in warnings:
        print(f"WARNING: {w}")
    for e in errors:
        print(f"ERROR: {e}")
    print(f"\n{len(errors)} error(s), {len(warnings)} warning(s)")
    sys.exit(1 if errors else 0)


def cmd_build(args):
    plan = load_plan(args.plan)
    errors, warnings = validate(plan, args.allow_over_limit, args.allow_incomplete)
    for w in warnings:
        print(f"WARNING: {w}")
    if errors:
        for e in errors:
            print(f"ERROR: {e}")
        print(f"\n{len(errors)} error(s) — fix the plan before building. No file written.")
        sys.exit(1)

    wb = build_workbook(plan)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    n_c = len(plan.get("campaigns", []))
    n_ag = len(plan.get("adgroups", []))
    n_ads = len(plan.get("ads", []))
    print(f"Wrote {out_path} — {n_c} campaign(s), {n_ag} ad group(s), {n_ads} ad(s), {len(warnings)} warning(s) above.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_validate = sub.add_parser("validate", help="Check a plan.json against platform rules without writing a file")
    p_validate.add_argument("plan")
    p_validate.set_defaults(func=cmd_validate)

    p_build = sub.add_parser("build", help="Validate and write the bulk-upload .xlsx")
    p_build.add_argument("plan")
    p_build.add_argument("--out", required=True)
    p_build.set_defaults(func=cmd_build)
    for p in (p_validate, p_build):
        p.add_argument("--allow-over-limit", action="store_true", help="Downgrade title/copy length errors to warnings (user explicitly chose unchanged copy)")
        p.add_argument("--allow-incomplete", action="store_true", help="Downgrade missing link/image_link/conversion ID errors to warnings (user will fill them in before upload)")

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
