"""Creator business extensions: import, reporting, readiness, catalogue and dashboard.

All features are local and draft-only. No OAuth credentials, publishing, outreach,
payments, contracts or live earnings estimates are handled here.
"""
from __future__ import annotations

import csv
import html
import json
import math
import re
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any, Iterable

from creator_business import summarize_transactions

METRIC_HEADERS = {
    "content_id": {"video id", "content id", "video_id", "content_id"},
    "platform": {"platform"},
    "views": {"views", "view count"},
    "watch_time_minutes": {"watch time (hours)", "watch time hours", "watch_time_hours",
                           "watch time (minutes)", "watch time minutes", "watch_time_minutes"},
    "subscribers_gained": {"subscribers", "subscribers gained", "subscribers_gained"},
    "measured_on": {"date", "day", "date published", "measured_on"},
}


def _normalise_header(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower().replace("_", " "))


def import_analytics_csv(path: str | Path, *, platform: str = "YouTube") -> list[dict[str, Any]]:
    """Import a user-exported CSV snapshot; never signs in or fetches account data."""
    imported = []
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("Analytics CSV needs a header row")
        lookup = {_normalise_header(name): name for name in reader.fieldnames}
        columns = {}
        for field, aliases in METRIC_HEADERS.items():
            for alias in aliases:
                if _normalise_header(alias) in lookup:
                    columns[field] = lookup[_normalise_header(alias)]
                    break
        required = {"views", "watch_time_minutes"}
        if not required.issubset(columns):
            raise ValueError("CSV must include Views and Watch time (hours or minutes)")
        for index, row in enumerate(reader, start=1):
            raw_watch = float((row.get(columns["watch_time_minutes"], "") or "0").replace(",", ""))
            if "hour" in _normalise_header(columns["watch_time_minutes"]):
                raw_watch *= 60
            raw_views = int(float((row.get(columns["views"], "") or "0").replace(",", "")))
            raw_subs = int(float((row.get(columns.get("subscribers_gained", ""), "") or "0").replace(",", "")))
            if raw_views < 0 or raw_subs < 0 or not math.isfinite(raw_watch) or raw_watch < 0:
                raise ValueError(f"CSV row {index} contains negative metrics")
            content_id = (row.get(columns.get("content_id", ""), "") or "").strip() or f"csv-row-{index}"
            measured = (row.get(columns.get("measured_on", ""), "") or "").strip() or date.today().isoformat()
            date.fromisoformat(measured)
            imported.append({
                "content_id": content_id, "platform": platform, "views": raw_views,
                "watch_time_minutes": round(raw_watch, 2), "subscribers_gained": raw_subs,
                "measured_on": measured,
            })
    return imported


def growth_insights(metrics: Iterable[dict[str, Any]]) -> list[str]:
    rows = list(metrics)
    if not rows:
        return ["Import or enter a performance snapshot to begin tracking channel trends."]
    views = sum(int(x.get("views", 0)) for x in rows)
    watch = sum(float(x.get("watch_time_minutes", 0)) for x in rows)
    subs = sum(int(x.get("subscribers_gained", 0)) for x in rows)
    insights = [f"Recorded snapshots: {len(rows)}; total recorded views: {views:,}; watch time: {watch:,.1f} minutes; subscribers gained: {subs:,}."]
    if len(rows) >= 2:
        ordered = sorted(rows, key=lambda x: x.get("measured_on", ""))
        first, last = ordered[0], ordered[-1]
        insights.append(
            f"First-to-latest snapshot comparison: views {int(first.get('views', 0)):,} → {int(last.get('views', 0)):,}; "
            "snapshots may cover different periods, so this is not a controlled growth rate."
        )
    if watch == 0:
        insights.append("Watch-time data is missing or zero; check the export column mapping.")
    else:
        insights.append(f"Average recorded watch time per view: {watch / max(views, 1):.3f} minutes. Compare only like-for-like formats.")
    if subs == 0:
        insights.append("No subscriber gains are recorded in these snapshots; test clearer series identity and calls to action.")
    return insights


def monetization_readiness(policy: dict[str, Any], *, subscribers: int,
                           public_watch_hours_365d: float, shorts_views_90d: int,
                           public_uploads_90d: int, country: str) -> dict[str, Any]:
    """Evaluate user-entered criteria from a dated policy snapshot, not live policy."""
    for name, value in (("subscribers", subscribers), ("shorts_views_90d", shorts_views_90d),
                        ("public_uploads_90d", public_uploads_90d)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{name} must be a non-negative integer")
    if isinstance(public_watch_hours_365d, bool) or not isinstance(public_watch_hours_365d, (int, float)) or not math.isfinite(float(public_watch_hours_365d)) or public_watch_hours_365d < 0:
        raise ValueError("public_watch_hours_365d must be non-negative")
    thresholds = policy.get("thresholds", {})
    required = ("subscribers", "public_uploads_90d", "watch_hours_365d", "shorts_views_90d")
    if not all(isinstance(thresholds.get(key), (int, float)) and not isinstance(thresholds[key], bool) and math.isfinite(float(thresholds[key])) and thresholds[key] >= 0 for key in required):
        raise ValueError("Policy snapshot needs non-negative numeric thresholds")
    early = subscribers >= thresholds["subscribers"] and public_uploads_90d >= thresholds["public_uploads_90d"] and (
        public_watch_hours_365d >= thresholds["watch_hours_365d"] or shorts_views_90d >= thresholds["shorts_views_90d"]
    )
    full_thresholds = policy.get("full_monetization_thresholds", {})
    full = False
    if all(isinstance(full_thresholds.get(k), (int, float)) and not isinstance(full_thresholds[k], bool) and math.isfinite(float(full_thresholds[k])) and full_thresholds[k] >= 0
           for k in ("subscribers", "watch_hours_365d", "shorts_views_90d")):
        full = subscribers >= full_thresholds["subscribers"] and (
            public_watch_hours_365d >= full_thresholds["watch_hours_365d"] or
            shorts_views_90d >= full_thresholds["shorts_views_90d"]
        )
    return {
        "policy_name": str(policy.get("name", "User supplied policy snapshot")),
        "source_url": str(policy.get("source_url", "")),
        "checked_on": str(policy.get("checked_on", "")),
        "country": country,
        "early_access_thresholds_met": early,
        "full_ads_thresholds_met": full,
        "notice": "Thresholds are only a checklist based on the supplied snapshot. Verify current country, age, account and policy requirements on the official platform; meeting thresholds does not guarantee approval.",
    }


def sponsorship_draft(*, channel_name: str, content_focus: str, audience_summary: str,
                      proposed_deliverable: str, disclosure_plan: str) -> dict[str, str]:
    """Create a proposal outline only; it is not sent and includes no invented metrics."""
    fields = {
        "channel_name": channel_name, "content_focus": content_focus,
        "audience_summary": audience_summary, "proposed_deliverable": proposed_deliverable,
        "disclosure_plan": disclosure_plan,
    }
    if any(not str(v).strip() for v in fields.values()):
        raise ValueError("All sponsorship draft fields are required")
    return {key: str(value).strip() for key, value in fields.items()} | {
        "status": "draft_only",
        "adult_review": "Required before any business contact, agreement or payment arrangement.",
    }

def save_sponsorship_draft(data: dict[str, Any], **fields: str) -> dict[str, str]:
    draft = sponsorship_draft(**fields)
    data.setdefault("sponsorship_drafts", []).append(draft)
    return draft


def disclosure_check(*, sponsored: bool, affiliate: bool, free_product: bool,
                     platform_disclosure_enabled: bool, clear_audience_disclosure: bool) -> dict[str, Any]:
    needs_disclosure = sponsored or affiliate or free_product
    complete = (not needs_disclosure) or (platform_disclosure_enabled and clear_audience_disclosure)
    return {
        "disclosure_required": needs_disclosure,
        "platform_disclosure_enabled": bool(platform_disclosure_enabled),
        "clear_audience_disclosure": bool(clear_audience_disclosure),
        "ready_for_human_review": complete,
        "warning": "Check current platform rules and local advertising requirements; this checklist is not legal advice.",
    }


def verify_opportunity_checklist(*, official_source_checked: bool, eligibility_checked: bool,
                                 fees_checked: bool, password_or_code_requested: bool,
                                 guaranteed_income_claim: bool, urgency_pressure: bool) -> dict[str, Any]:
    red_flags = []
    if password_or_code_requested:
        red_flags.append("Requests a password or one-time code")
    if guaranteed_income_claim:
        red_flags.append("Promises guaranteed income")
    if urgency_pressure:
        red_flags.append("Uses pressure to act immediately")
    if not fees_checked:
        red_flags.append("Fees have not been checked")
    if not official_source_checked:
        red_flags.append("Official source has not been verified")
    if not eligibility_checked:
        red_flags.append("Eligibility has not been verified")
    return {
        "status": "do_not_proceed" if red_flags and any(
            (password_or_code_requested, guaranteed_income_claim, urgency_pressure)
        ) else ("needs_review" if red_flags else "checks_completed"),
        "red_flags": red_flags,
        "note": "A clean checklist cannot prove an offer is legitimate. Confirm independently using the organisation's official website and involve a trusted adult.",
    }


def add_digital_asset(data: dict[str, Any], *, title: str, asset_type: str,
                      version: str, description: str, file_reference: str,
                      license_name: str, original_work_confirmed: bool) -> dict[str, Any]:
    if not original_work_confirmed:
        raise ValueError("Only assets you own or have permission to distribute can be catalogued for sale.")
    fields = (title, asset_type, version, description, file_reference, license_name)
    if any(not str(v).strip() for v in fields):
        raise ValueError("Digital asset fields cannot be blank")
    record = {
        "title": title.strip(), "asset_type": asset_type.strip(), "version": version.strip(),
        "description": description.strip(), "file_reference": file_reference.strip(),
        "license": license_name.strip(), "distribution_status": "catalogued_not_published",
    }
    data.setdefault("digital_assets", []).append(record)
    return record


def add_client_project(data: dict[str, Any], *, project_name: str, scope_summary: str,
                       milestones: list[str], adult_review_required: bool = True) -> dict[str, Any]:
    if not project_name.strip() or not scope_summary.strip() or not milestones:
        raise ValueError("Project name, scope and at least one milestone are required")
    if adult_review_required is not True:
        raise ValueError("Adult review must remain enabled for creator business projects.")
    record = {
        "project_name": project_name.strip(), "scope_summary": scope_summary.strip(),
        "milestones": [{"name": item.strip(), "status": "not_started"} for item in milestones if item.strip()],
        "status": "planning_only", "adult_review_required": bool(adult_review_required),
        "no_contract_or_payment_handling": True,
    }
    if not record["milestones"]:
        raise ValueError("At least one non-empty milestone is required")
    data.setdefault("client_projects", []).append(record)
    return record


def monthly_report(data: dict[str, Any], year: int, month: int) -> str:
    if not 1 <= month <= 12:
        raise ValueError("month must be between 1 and 12")
    prefix = f"{year:04d}-{month:02d}"
    tx = [x for x in data.get("transactions", []) if str(x.get("date", "")).startswith(prefix)]
    metrics = [x for x in data.get("content_metrics", []) if str(x.get("measured_on", "")).startswith(prefix)]
    lines = [f"# Creator report — {prefix}", "", f"- Metric snapshots: {len(metrics)}",
             f"- Recorded views across snapshots: {sum(int(x.get('views', 0)) for x in metrics):,}",
             f"- Watch time across snapshots: {sum(float(x.get('watch_time_minutes', 0)) for x in metrics):,.1f} minutes",
             f"- Subscribers gained across snapshots: {sum(int(x.get('subscribers_gained', 0)) for x in metrics):,}", "",
             "## Financial records (grouped by currency)"]
    monthly_data = {"transactions": tx}
    summary = summarize_transactions(monthly_data)
    if not summary:
        lines.append("- No transactions recorded.")
    for currency, values in sorted(summary.items()):
        lines.append(f"- **{currency}** — estimated income {values['estimated_income']:.2f}; received income {values['received_income']:.2f}; planned expenses {values['planned_expenses']:.2f}; paid expenses {values['paid_expenses']:.2f}")
    lines.extend(["", "These are records and snapshots, not audited accounts or guaranteed revenue. Views from repeated snapshots may overlap.", ""])
    return "\n".join(lines)


def render_dashboard(data: dict[str, Any], output_path: str | Path) -> Path:
    """Write a self-contained, read-only HTML dashboard with escaped user content."""
    metrics = data.get("content_metrics", [])
    totals = {
        "snapshots": len(metrics),
        "views": sum(int(x.get("views", 0)) for x in metrics),
        "watch": sum(float(x.get("watch_time_minutes", 0)) for x in metrics),
        "subs": sum(int(x.get("subscribers_gained", 0)) for x in metrics),
    }
    finance = summarize_transactions(data)
    insight_items = "".join(f"<li>{html.escape(item)}</li>" for item in growth_insights(metrics))
    rows = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in (
            x.get("measured_on", ""), x.get("platform", ""), x.get("content_id", ""),
            f"{int(x.get('views', 0)):,}", f"{float(x.get('watch_time_minutes', 0)):.1f}",
            int(x.get("subscribers_gained", 0)),
        )) + "</tr>" for x in metrics
    ) or '<tr><td colspan="6">No metrics imported yet.</td></tr>'
    finance_rows = "".join(
        f"<tr><th>{html.escape(currency)}</th><td>{v['estimated_income']:.2f}</td><td>{v['received_income']:.2f}</td><td>{v['planned_expenses']:.2f}</td><td>{v['paid_expenses']:.2f}</td></tr>"
        for currency, v in sorted(finance.items())
    ) or '<tr><td colspan="5">No financial records yet.</td></tr>'
    opportunity_rows = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in (
            x.get("name", ""), x.get("category", ""), x.get("status", "unverified"), x.get("checked_on", ""),
        )) + "</tr>" for x in data.get("opportunities", [])
    ) or '<tr><td colspan="4">No opportunity leads recorded.</td></tr>'
    asset_rows = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in (
            x.get("title", ""), x.get("asset_type", ""), x.get("version", ""),
            x.get("distribution_status", "catalogued_not_published"),
        )) + "</tr>" for x in data.get("digital_assets", [])
    ) or '<tr><td colspan="4">No digital assets catalogued.</td></tr>'
    project_rows = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in (
            x.get("project_name", ""), x.get("status", "planning_only"),
            len(x.get("milestones", [])),
            "Adult review required" if x.get("adult_review_required", True) else "Review not flagged",
        )) + "</tr>" for x in data.get("client_projects", [])
    ) or '<tr><td colspan="4">No projects recorded.</td></tr>'
    sponsorship_rows = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in (
            x.get("channel_name", ""), x.get("content_focus", ""),
            x.get("status", "draft_only"), x.get("adult_review", ""),
        )) + "</tr>" for x in data.get("sponsorship_drafts", [])
    ) or '<tr><td colspan="4">No sponsorship drafts recorded.</td></tr>'
    document = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>LUNAVIKO Creator Dashboard</title><style>
body{{font:16px system-ui,sans-serif;background:#0b1020;color:#f5f6fa;margin:0;padding:2rem}}
main{{max-width:1100px;margin:auto}}h1{{color:#ffd34a}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:1rem}}
article,section{{background:#171f34;border:1px solid #34405a;border-radius:12px;padding:1rem;margin:1rem 0}}
big{{font-size:1.8rem;font-weight:700}}table{{width:100%;border-collapse:collapse;display:block;overflow-x:auto}}td,th{{padding:.65rem;border-bottom:1px solid #34405a;text-align:left}}
small{{color:#b8c3d9}}a{{color:#ffd34a}}</style><main><h1>LUNAVIKO Creator Dashboard</h1>
<p>Local read-only snapshot. No account connection, live analytics or payment processing.</p>
<div class="grid"><article><small>Metric snapshots</small><br><big>{totals['snapshots']}</big></article>
<article><small>Recorded views*</small><br><big>{totals['views']:,}</big></article>
<article><small>Watch time*</small><br><big>{totals['watch']:.1f} min</big></article>
<article><small>Subscribers gained*</small><br><big>{totals['subs']:,}</big></article></div>
<section><h2>Growth observations</h2><ul>{insight_items}</ul></section>\n<section><h2>Content performance</h2><table><tr><th>Date</th><th>Platform</th><th>Content ID</th><th>Views</th><th>Watch min</th><th>Subs gained</th></tr>{rows}</table></section>
<section><h2>Financial records</h2><table><tr><th>Currency</th><th>Estimated income</th><th>Received income</th><th>Planned expenses</th><th>Paid expenses</th></tr>{finance_rows}</table></section>
<section><h2>Opportunity leads</h2><table><tr><th>Name</th><th>Category</th><th>Status</th><th>Checked</th></tr>{opportunity_rows}</table></section>\n<section><h2>Digital asset catalogue</h2><table><tr><th>Asset</th><th>Type</th><th>Version</th><th>Status</th></tr>{asset_rows}</table></section>\n<section><h2>Project planning</h2><table><tr><th>Project</th><th>Status</th><th>Milestones</th><th>Review</th></tr>{project_rows}</table></section>\n<section><h2>Sponsorship drafts</h2><table><tr><th>Channel</th><th>Focus</th><th>Status</th><th>Review note</th></tr>{sponsorship_rows}</table></section>\n<p><small>*Snapshot totals may double-count views if multiple exports overlap. Estimates are not received payments. This dashboard is not financial or legal advice.</small></p></main></html>"""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(document, encoding="utf-8")
    return target
