#!/usr/bin/env python3
"""Local-first LUNAVIKO creator business CLI. No login, publishing or payments."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from creator_business import load_business_data, save_business_data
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
