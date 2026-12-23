#!/usr/bin/env python3
"""
godavari_trend_charts.py — mine Godavari UMC IP monthly Confluence status pages
for umcdat/umccmd reg->reg synthesis timing (WNS/TNS) and area data, and push
live native Confluence "chart" macros (plugin key confluence.extra.chart) to a
dedicated trend page — no PNG/attachment step needed.

Reusable month over month: just add the new month's page id to MONTH_PAGES (or
pass --pages on the command line) and re-run with --push-body.

Usage
-----
  # Normal monthly refresh (mine all configured pages, rebuild the 6 chart
  # macros with fresh data tables, and overwrite the trend page body):
  python3 godavari_trend_charts.py --push-body

  # Dry run: mine + build the macro HTML, validate each one against the
  # sandbox render endpoint, but don't touch the live trend page:
  python3 godavari_trend_charts.py --validate-only

  # Create a brand-new trend page instead of updating an existing one
  # (prints the new page id to re-use as --trend-page-id next time):
  python3 godavari_trend_charts.py --create-page --title "Godavari WNS/TNS and Area Trend (Jan 2027)"

  # Override the mined pages / trend page id without editing this file:
  python3 godavari_trend_charts.py --push-body \\
      --pages sep=1923106924,oct=2021197082,nov=2107215592,dec=2219737820,jan=2345678901 \\
      --trend-page-id 2222556549

Credentials: same as confluence.py (env vars or atlassian_env.csh), reused via
load_credentials()/auth_header()/api_get()/api_put() from confluence.py (must
live in the same script/ directory, or be importable via sys.path).

Why a native chart macro instead of matplotlib PNGs: this Confluence site has
the legacy Chart macro (confluence.extra.chart) installed. It renders a live
chart client-side from a real <table> given in its <ac:rich-text-body>, so a
monthly refresh is just "replace the table data + push the page body" — no
PNG generation or attachment upload/versioning required. Validate any new/
changed macro via the safe, non-destructive `contentbody/convert/view` sandbox
endpoint (see `sandbox_render`) before pushing it live — it renders the macro
the same way editing the page would, without touching any real content.
"""

import sys
import os
import re
import json
import argparse
import urllib.request
import urllib.error
from collections import defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
import confluence as c  # noqa: E402  (load_credentials, auth_header, api_get, api_put)

# ── Configuration (edit these each month, or override via CLI) ─────────────────

# month-tag -> Confluence page id. Add a new entry here as each new monthly
# status page is created; everything downstream (mining, chart tables, trend
# page body) picks it up automatically.
MONTH_PAGES = {
    "sep": "1923106924",
    "oct": "2021197082",
    "nov": "2107215592",
    "dec": "2219737820",
}

SPACE_KEY = "MSIP"
PARENT_PAGE_ID = "1718376848"   # "Godavari UMC IP FEInt Status"
TREND_PAGE_ID = "2222556549"    # "Godavari WNS/TNS and Area Trend (Sep-Dec 2026)"

TILES = ["dat", "cmd"]
RATIOS = ["1to1", "1to2"]
VOLTAGES = ["tt9v", "tt65"]

SERIES_DEF = [
    ("dat", "1to1", "umcdat 1:1"),
    ("dat", "1to2", "umcdat 1:2"),
    ("cmd", "1to1", "umccmd 1:1"),
    ("cmd", "1to2", "umccmd 1:2"),
]
AREA_SERIES_DEF = [("dat", "umcdat"), ("cmd", "umccmd")]

CHART_DEFS = [
    # (key, voltage_tag, kind, title, xlabel, ylabel)
    ("wns_09v", "tt9v", "wns", "WNS Trend @ 0.9v (reg->reg)", "CL", "WNS (ps)"),
    ("tns_09v", "tt9v", "tns", "TNS Trend @ 0.9v (reg->reg)", "CL", "TNS (ns)"),
    ("wns_065v", "tt65", "wns", "WNS Trend @ 0.65v (reg->reg)", "CL", "WNS (ps)"),
    ("tns_065v", "tt65", "tns", "TNS Trend @ 0.65v (reg->reg)", "CL", "TNS (ns)"),
]
AREA_CHART_DEFS = [
    ("area_std_cell", "std_cell_area", "Std Cell Area Trend", "CL", "Std Cell Area (um^2)"),
    ("area_macro", "macro_area", "Macro Area Trend", "CL", "Macro Area (um^2)"),
]


# ── 1. Mining ────────────────────────────────────────────────────────────────

def fetch_page_html(url, user, token, page_id):
    return c.get_page(url, user, token, page_id)["body"]


def parse_page(html, month):
    """Extract timing + area rows from one monthly status page's raw storage HTML."""
    timing_rows = []
    area_rows = []

    prefixes = sorted(set(re.findall(r'local-id="([a-z]+\d+-\d+)-time"', html)))

    for P in prefixes:
        m = re.search(rf'<time datetime="([0-9-]+)" local-id="{re.escape(P)}-time"', html)
        if not m:
            continue
        date = m.group(1)

        mcl = re.search(rf'<p local-id="{re.escape(P)}-cl"><strong>umc_ip/umc_ip_main@(\d+)</strong></p>', html)
        cl = mcl.group(1) if mcl else None

        # Scenario local-ids come in two forms across the history of these pages:
        #   P-1to1-tt9v-dat-wns / P-1to1-tt65-dat-wns  (voltage-tagged, newer entries)
        #   P-1to1-dat-wns                              (untagged legacy = 0.9v)
        for ratio in RATIOS:
            for T in TILES:
                for kind in ["wns", "tns"]:
                    found_tagged = False
                    for vtag in VOLTAGES:
                        lid = f"{P}-{ratio}-{vtag}-{T}-{kind}"
                        mm = re.search(rf'<p local-id="{re.escape(lid)}"(?: */>|>([^<]*)</p>)', html)
                        if mm:
                            found_tagged = True
                            val = _parse_value(mm.group(1), kind)
                            if val is not None:
                                timing_rows.append({
                                    "date": date, "cl": cl, "page_month": month,
                                    "tile": T, "scenario": f"{ratio}-{vtag}",
                                    "kind": kind, "value": val,
                                })
                    if not found_tagged:
                        lid = f"{P}-{ratio}-{T}-{kind}"
                        mm = re.search(rf'<p local-id="{re.escape(lid)}"(?: */>|>([^<]*)</p>)', html)
                        if mm:
                            val = _parse_value(mm.group(1), kind)
                            if val is not None:
                                timing_rows.append({
                                    "date": date, "cl": cl, "page_month": month,
                                    "tile": T, "scenario": f"{ratio}-tt9v",
                                    "kind": kind, "value": val,
                                })

        # Area: <td ac:local-id="P-area-T2"> (std cell) / "...T3" (macro)
        for T in TILES:
            for areaN, areakind in [("2", "std_cell_area"), ("3", "macro_area")]:
                tdid = f"{P}-area-{T}{areaN}"
                tdm = re.search(rf'<td ac:local-id="{re.escape(tdid)}">(.*?)</td>', html, re.S)
                if not tdm:
                    continue
                inner = tdm.group(1)
                pm = re.search(r"<p[^>]*>([^<]*)</p>", inner)
                if pm and pm.group(1).strip():
                    try:
                        val = float(pm.group(1).strip())
                    except ValueError:
                        continue
                    area_rows.append({
                        "date": date, "cl": cl, "page_month": month,
                        "tile": T, "kind": areakind, "value": val,
                    })

    return timing_rows, area_rows


def _parse_value(raw_text, kind):
    if not raw_text:
        return None
    val_raw = raw_text.strip()
    if not val_raw or val_raw == "-":
        return None
    unit = " ps" if kind == "wns" else " ns"
    val_raw = val_raw.replace(unit, "").strip()
    try:
        return float(val_raw)
    except ValueError:
        return None


def mine_all_pages(pages, url, user, token):
    timing, area = [], []
    for month, page_id in pages.items():
        html = fetch_page_html(url, user, token, page_id)
        t, a = parse_page(html, month)
        timing.extend(t)
        area.extend(a)
    return timing, area


# ── 2. Chart-macro table building ───────────────────────────────────────────

def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_timing_table(timing, voltage_tag, kind):
    """Returns (table_html, n_rows). One row per CL/date that has data for
    ANY of the 4 series at this voltage+kind; blank cell = no data for that
    series at that point (gap, not zero) — this is what gives the 0.65v
    charts their "start where data exists" truncation for free."""
    date_vals = defaultdict(dict)
    date_cl = {}
    labels = [lbl for _t, _r, lbl in SERIES_DEF]
    for tile, ratio, label in SERIES_DEF:
        scenario = f"{ratio}-{voltage_tag}"
        for r in timing:
            if r["tile"] == tile and r["kind"] == kind and r["scenario"] == scenario:
                date_vals[r["date"]][label] = r["value"]
                date_cl[r["date"]] = r["cl"]
    dates = sorted(date_vals.keys())
    header = "<tr><th>CL</th>" + "".join(f"<th>{_esc(l)}</th>" for l in labels) + "</tr>"
    rows = []
    for d in dates:
        cells = "".join(
            f"<td>{date_vals[d][l]}</td>" if l in date_vals[d] else "<td></td>"
            for l in labels
        )
        rows.append(f"<tr><td>{_esc(date_cl[d])}</td>{cells}</tr>")
    return header + "".join(rows), len(dates)


def build_area_table(area, kind):
    date_vals = defaultdict(dict)
    date_cl = {}
    labels = [lbl for _t, lbl in AREA_SERIES_DEF]
    for tile, label in AREA_SERIES_DEF:
        for r in area:
            if r["tile"] == tile and r["kind"] == kind:
                date_vals[r["date"]][label] = r["value"]
                date_cl[r["date"]] = r["cl"]
    dates = sorted(date_vals.keys())
    header = "<tr><th>CL</th>" + "".join(f"<th>{_esc(l)}</th>" for l in labels) + "</tr>"
    rows = []
    for d in dates:
        cells = "".join(
            f"<td>{date_vals[d][l]}</td>" if l in date_vals[d] else "<td></td>"
            for l in labels
        )
        rows.append(f"<tr><td>{_esc(date_cl[d])}</td>{cells}</tr>")
    return header + "".join(rows), len(dates)


def make_chart_macro(title, xlabel, ylabel, table_html):
    return (
        '<ac:structured-macro ac:name="chart">'
        '<ac:parameter ac:name="type">line</ac:parameter>'
        f'<ac:parameter ac:name="title">{_esc(title)}</ac:parameter>'
        f'<ac:parameter ac:name="xLabel">{_esc(xlabel)}</ac:parameter>'
        f'<ac:parameter ac:name="yLabel">{_esc(ylabel)}</ac:parameter>'
        '<ac:parameter ac:name="legend">true</ac:parameter>'
        '<ac:parameter ac:name="width">900</ac:parameter>'
        '<ac:parameter ac:name="height">500</ac:parameter>'
        '<ac:parameter ac:name="dataOrientation">vertical</ac:parameter>'
        f"<ac:rich-text-body><table><tbody>{table_html}</tbody></table></ac:rich-text-body>"
        "</ac:structured-macro>"
    )


def build_all_chart_macros(timing, area):
    """Returns list of (title, macro_html, n_rows) in page display order."""
    out = []
    for _key, vtag, kind, title, xlabel, ylabel in CHART_DEFS:
        table_html, n_rows = build_timing_table(timing, vtag, kind)
        out.append((title, make_chart_macro(title, xlabel, ylabel, table_html), n_rows))
    for _key, kind, title, xlabel, ylabel in AREA_CHART_DEFS:
        table_html, n_rows = build_area_table(area, kind)
        out.append((title, make_chart_macro(title, xlabel, ylabel, table_html), n_rows))
    return out


# ── 3. Sandbox validation (non-destructive) ─────────────────────────────────

def sandbox_render(url, user, token, storage_html):
    """POST to contentbody/convert/view — renders a macro exactly like editing
    a page would, WITHOUT writing to any real page. Use this to validate any
    new/changed macro before it goes into a pushed page body."""
    payload = {"value": storage_html, "representation": "storage"}
    data = json.dumps(payload).encode()
    headers = c.auth_header(user, token)
    req = urllib.request.Request(f"{url}/rest/api/contentbody/convert/view", data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return {"error": e.code, "body": e.read().decode()}


def validate_macro(url, user, token, title, macro_html):
    result = sandbox_render(url, user, token, macro_html)
    if "error" in result:
        return False, f"HTTP {result['error']}: {result['body'][:500]}"
    val = result.get("value", "")
    is_placeholder = "Unknown macro" in val or "unknown-macro" in val
    has_bootstrap = "chart-bootstrap-wrapper" in val or "chart-macro" in val
    ok = has_bootstrap and not is_placeholder
    return ok, f"placeholder={is_placeholder} bootstrap_ok={has_bootstrap} len={len(val)}"


# ── 4. Confluence page handling ─────────────────────────────────────────────

def create_trend_page(url, user, token, title):
    payload = {
        "type": "page",
        "title": title,
        "space": {"key": SPACE_KEY},
        "ancestors": [{"id": PARENT_PAGE_ID}],
        "body": {"storage": {"value": "<p>placeholder</p>", "representation": "storage"}},
    }
    data = json.dumps(payload).encode()
    headers = c.auth_header(user, token)
    req = urllib.request.Request(f"{url}/rest/api/content", data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req) as resp:
            result = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode()}")
    return result["id"], result["title"]


def build_page_body(macros, intro_note):
    intro = (
        "<p>This page tracks reg-&gt;reg synthesis timing (WNS/TNS) and area trends for the "
        "<strong>umcdat</strong> and <strong>umccmd</strong> tiles of the Godavari UMC IP, mined from "
        f"the monthly status pages. {intro_note} All WNS/TNS figures are reg-&gt;reg (per project "
        "convention, matching the numbers reported in report_global_timing on the monthly status pages), "
        "not DESIGN-level totals. The 0.65v scenario entries only began appearing partway through the "
        "timeline, so the two 0.65v charts start from the first CL where 0.65v data exists rather than "
        "showing an empty leading span. Charts below are native Confluence Chart macros rendered live from "
        "the backing data tables (visible via each chart's own source-data view), not static images.</p>"
    )
    parts = [intro]
    for title, macro_html, _n in macros:
        parts.append(f"<h2>{title}</h2>")
        parts.append(macro_html)
    return "\n".join(parts)


def push_page_body(url, user, token, page_id, html_body):
    page = c.get_page(url, user, token, page_id, with_body=False)
    result = c.put_page(url, user, token, page_id, page["title"], html_body, page["version"])
    return result["version"]["number"]


# ── main ─────────────────────────────────────────────────────────────────────

def parse_pages_arg(s):
    pages = {}
    for item in s.split(","):
        item = item.strip()
        if not item:
            continue
        month, pid = item.split("=", 1)
        pages[month.strip()] = pid.strip()
    return pages


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pages", help="override MONTH_PAGES, format 'sep=123,oct=456,...'")
    ap.add_argument("--trend-page-id", default=TREND_PAGE_ID, help="Confluence page id to update")
    ap.add_argument("--validate-only", action="store_true",
                     help="mine + build macro HTML + validate via sandbox render, but don't touch the live page")
    ap.add_argument("--create-page", action="store_true",
                     help="create a brand-new trend page (prints its id) instead of updating --trend-page-id")
    ap.add_argument("--title", default="Godavari WNS/TNS and Area Trend",
                     help="title for --create-page")
    ap.add_argument("--push-body", action="store_true",
                     help="validate all 6 macros, then overwrite the trend page body with them")
    args = ap.parse_args()

    pages = parse_pages_arg(args.pages) if args.pages else MONTH_PAGES
    url, user, token = c.load_credentials()

    print(f"Mining {len(pages)} page(s): {pages}")
    timing, area = mine_all_pages(pages, url, user, token)
    print(f"  -> {len(timing)} timing rows, {len(area)} area rows")

    macros = build_all_chart_macros(timing, area)

    print("Validating chart macros via sandbox render (contentbody/convert/view)...")
    all_ok = True
    for title, macro_html, n_rows in macros:
        ok, detail = validate_macro(url, user, token, title, macro_html)
        all_ok = all_ok and ok
        print(f"  {title}: rows={n_rows} ok={ok} ({detail})")

    if not all_ok:
        sys.exit("One or more chart macros failed sandbox validation — not pushing. See detail above.")

    if args.validate_only:
        print("Validation only (--validate-only); not touching any live page.")
        return

    if args.create_page:
        page_id, title = create_trend_page(url, user, token, args.title)
        print(f"Created new trend page: id={page_id} title='{title}'")
        body = build_page_body(macros, "Date range: see each chart's CL-numbered data points.")
        push_page_body(url, user, token, page_id, body)
        print(f"Page body pushed. New trend page id: {page_id}")
        return

    if args.push_body:
        page_id = args.trend_page_id
        body = build_page_body(macros, "Date range: see each chart's CL-numbered data points.")
        new_ver = push_page_body(url, user, token, page_id, body)
        print(f"Page body pushed to {page_id}, new version {new_ver}")
        return

    print("Nothing pushed (pass --push-body to update the live trend page, "
          "or --create-page to make a new one). Macros validated OK above.")


if __name__ == "__main__":
    main()
