#!/usr/bin/env python3
"""Local-first LUNAVIKO creator business CLI. No login, publishing or payments."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from creator_business import add_opportunity, load_business_data, save_business_data
from creator_business_plus import (
    import_analytics_csv, monthly_report, monetization_readiness, render_dashboard,
)

HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE / "output" / "creator_business.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage local LUNAVIKO creator records.")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="Create an empty local business record file.")
    imp = commands.add_parser("import-csv", help="Import a CSV exported by the platform.")
    imp.add_argument("csv_path", type=Path)
    imp.add_argument("--platform", default="YouTube")
    dash = commands.add_parser("dashboard", help="Generate a read-only HTML dashboard.")
    dash.add_argument("--out", type=Path, default=HERE / "output" / "creator_dashboard.html")
    report = commands.add_parser("monthly-report", help="Write a monthly Markdown report.")
    report.add_argument("--year", type=int, required=True)
    report.add_argument("--month", type=int, required=True)
    report.add_argument("--out", type=Path, default=HERE / "output" / "creator_monthly_report.md")
    sponsor = commands.add_parser("sponsorship-draft", help="Save a proposal draft; does not send it.")
    sponsor.add_argument("--channel", required=True)
    sponsor.add_argument("--focus", required=True)
    sponsor.add_argument("--audience-summary", required=True)
    sponsor.add_argument("--deliverable", required=True)
    sponsor.add_argument("--disclosure-plan", required=True)
    asset = commands.add_parser("asset-add", help="Catalogue an original asset; does not publish it.")
    asset.add_argument("--title", required=True)
    asset.add_argument("--type", required=True)
    asset.add_argument("--version", required=True)
    asset.add_argument("--description", required=True)
    asset.add_argument("--file-reference", required=True)
    asset.add_argument("--license", required=True)
    asset.add_argument("--confirm-rights", action="store_true", help="Confirm you own or have distribution permission.")
    project = commands.add_parser("project-add", help="Create a planning-only client project.")
    project.add_argument("--name", required=True)
    project.add_argument("--scope", required=True)
    project.add_argument("--milestone", action="append", required=True)
    opportunity = commands.add_parser("opportunity-add", help="Record an opportunity lead as unverified by default.")
    opportunity.add_argument("--name", required=True)
    opportunity.add_argument("--category", required=True)
    opportunity.add_argument("--source-url", required=True)
    opportunity.add_argument("--checked-on", required=True)
    opportunity.add_argument("--status", choices=("unverified", "verified", "applied", "declined", "closed"), default="unverified")
    opportunity.add_argument("--notes", default="")
    ready = commands.add_parser("readiness", help="Evaluate a user-maintained policy snapshot.")
    ready.add_argument("--policy", type=Path, required=True)
    ready.add_argument("--subscribers", type=int, required=True)
    ready.add_argument("--watch-hours", type=float, required=True)
    ready.add_argument("--shorts-views", type=int, required=True)
    ready.add_argument("--uploads", type=int, required=True)
    ready.add_argument("--country", required=True)
    args = parser.parse_args()

    data = load_business_data(args.data)
    if args.command == "init":
        save_business_data(args.data, data)
        print(f"Initialised local records: {args.data}")
    elif args.command == "import-csv":
        imported = import_analytics_csv(args.csv_path, platform=args.platform)
        data.setdefault("content_metrics", []).extend(imported)
        save_business_data(args.data, data)
        print(f"Imported {len(imported)} metric rows into {args.data}")
    elif args.command == "dashboard":
        render_dashboard(data, args.out)
        print(f"Dashboard created: {args.out}")
    elif args.command == "monthly-report":
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(monthly_report(data, args.year, args.month), encoding="utf-8")
        print(f"Monthly report created: {args.out}")
    elif args.command == "sponsorship-draft":
        save_sponsorship_draft(data, channel_name=args.channel, content_focus=args.focus,
            audience_summary=args.audience_summary, proposed_deliverable=args.deliverable,
            disclosure_plan=args.disclosure_plan)
        save_business_data(args.data, data)
        print("Sponsorship proposal saved as a local draft; nothing was sent.")
    elif args.command == "asset-add":
        add_digital_asset(data, title=args.title, asset_type=args.type, version=args.version,
            description=args.description, file_reference=args.file_reference,
            license_name=args.license, original_work_confirmed=args.confirm_rights)
        save_business_data(args.data, data)
        print("Digital asset catalogued locally; it has not been published.")
    elif args.command == "project-add":
        add_client_project(data, project_name=args.name, scope_summary=args.scope,
                           milestones=args.milestone, adult_review_required=True)
        save_business_data(args.data, data)
        print("Planning-only project saved. Adult review is required before any business agreement.")
    elif args.command == "opportunity-add":
        add_opportunity(data, name=args.name, category=args.category,
            source_url=args.source_url, checked_on=args.checked_on,
            status=args.status, notes=args.notes)
        save_business_data(args.data, data)
        print("Opportunity lead saved. Verify it independently before taking action.")
    elif args.command == "readiness":
        policy = json.loads(args.policy.read_text(encoding="utf-8"))
        result = monetization_readiness(
            policy, subscribers=args.subscribers,
            public_watch_hours_365d=args.watch_hours,
            shorts_views_90d=args.shorts_views,
            public_uploads_90d=args.uploads, country=args.country,
        )
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
