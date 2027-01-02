#!/usr/bin/env python3
"""Run the LUNAVIKO creative assistant locally from the repository root."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from assistant.assistant_core import (
    LocalOllamaProvider,
    ProjectMemory,
    create_plan,
    render_approved_plan,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create a structured LUNAVIKO video plan; rendering is opt-in."
    )
    parser.add_argument("--idea", required=True, help="An original story/video idea.")
    parser.add_argument("--format", choices=("shorts", "landscape"), default="shorts")
    parser.add_argument("--length", choices=("short", "long"), default="short")
    parser.add_argument(
        "--visual-style",
        choices=(
            "cinematic_3d", "anime_inspired", "anime_action", "manhwa_panel",
            "comic_ink", "watercolor", "stop_motion", "claymation", "pixel_art",
            "paper_cutout", "storybook_2d", "realistic_cinematic",
        ),
        default="cinematic_3d",
    )
    parser.add_argument("--provider", choices=("offline", "ollama"), default="offline")
    parser.add_argument("--ollama-model", default=None)
    parser.add_argument(
        "--memory-db",
        default=str(Path("studio/output/assistant_memory.sqlite3")),
        help="Local SQLite file for project settings and plan history.",
    )
    parser.add_argument("--render", action="store_true", help="Run the existing video pipeline.")
    parser.add_argument(
        "--approve-render", action="store_true",
        help="Explicitly approve rendering this exact plan; required with --render.",
    )
    args = parser.parse_args()

    if args.approve_render and not args.render:
        parser.error("--approve-render is only valid together with --render.")

    memory = ProjectMemory(args.memory_db)
    provider = LocalOllamaProvider(model=args.ollama_model) if args.provider == "ollama" else None
    plan = create_plan(
        args.idea, args.format, args.length, args.visual_style,
        provider=provider, memory=memory,
    )
    print(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2))

    if args.render:
        try:
            command = render_approved_plan(plan, approved=args.approve_render)
        except PermissionError as exc:
            print(f"\nRENDER NOT STARTED: {exc}", file=sys.stderr)
            return 2
        print("\nApproved pipeline command:")
        print(json.dumps(command, ensure_ascii=False))
    else:
        print("\nPlan only. Review it before rendering.")
        print("To render, rerun with both --render and --approve-render.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
