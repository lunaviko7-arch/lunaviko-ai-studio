#!/usr/bin/env python3
"""Export scene captions as a standard SubRip (.srt) subtitle file."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def timestamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{whole_seconds:02d},{millis:03d}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Export captions to SRT subtitles.")
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    parser.add_argument("--out-dir", default=str(ROOT / "output"))
    args = parser.parse_args()

    story = json.loads(Path(args.story).read_text(encoding="utf-8"))
    scenes = story.get("scenes", [])
    if not scenes:
        raise SystemExit("No scenes found in story.json.")

    output_dir = Path(args.out_dir)
    timing_path = output_dir / "narration_timing.json"
    durations = None
    if timing_path.is_file():
        try:
            durations = json.loads(timing_path.read_text(encoding="utf-8")).get("scene_durations")
            if not isinstance(durations, list) or len(durations) != len(scenes):
                durations = None
        except (OSError, ValueError, TypeError):
            durations = None

    default_duration = float(story.get("scene_duration_seconds", 4))
    elapsed = 0.0
    entries = []
    for index, scene in enumerate(scenes, start=1):
        duration = float(durations[index - 1]) if durations else default_duration
        caption = str(scene.get("caption", "")).strip()
        if caption:
            entries.append(
                f"{index}\n{timestamp(elapsed)} --> {timestamp(elapsed + duration)}\n{caption}"
            )
        elapsed += duration

    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / "subtitles.srt"
    output.write_text("\n\n".join(entries) + "\n", encoding="utf-8")
    print(f"Subtitles saved: {output}")


if __name__ == "__main__":
    main()
