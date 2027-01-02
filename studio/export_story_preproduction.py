#!/usr/bin/env python3
"""Export pre-production planning files from the generated studio/story.json."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from preproduction import build_story_preproduction, export_preproduction


def main() -> None:
    parser = argparse.ArgumentParser(description="Export LUNAVIKO story shot list, storyboard and animatic timing.")
    parser.add_argument("--story", default=str(Path(__file__).resolve().parent / "story.json"))
    parser.add_argument("--output-dir", default=str(Path(__file__).resolve().parent / "output" / "preproduction"))
    args = parser.parse_args()
    story_path = Path(args.story)
    try:
        story = json.loads(story_path.read_text(encoding="utf-8"))
        data = build_story_preproduction(story)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise SystemExit(f"Could not export pre-production files: {exc}") from exc
    paths = export_preproduction(data, args.output_dir)
    print(json.dumps({
        "shot_count": len(data["shot_list"]),
        "storyboard_panels": data["storyboard"]["panel_count"],
        "animatic_duration_seconds": data["animatic"]["duration_seconds"],
        "files": [str(path) for path in paths],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
