#!/usr/bin/env python3
"""Export scene captions as a standard SubRip (.srt) subtitle file."""
from __future__ import annotations

import argparse
import json
import math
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
    if not isinstance(story, dict):
        raise SystemExit("Story file must contain a JSON object.")
    scenes = story.get("scenes", [])
    if not isinstance(scenes, list) or not scenes:
        raise SystemExit("No scenes found in story.json.")
    if any(not isinstance(scene, dict) for scene in scenes):
        raise SystemExit("Every scene must be a JSON object.")
    try:
        default_duration = float(story.get("scene_duration_seconds", 4))
    except (TypeError, ValueError, OverflowError):
        raise SystemExit("Default scene duration must be a positive number.") from None
    if not math.isfinite(default_duration) or default_duration <= 0:
        raise SystemExit("Default scene duration must be a positive finite number.")

    output_dir = Path(args.out_dir)
    timing_path = output_dir / "narration_timing.json"
    durations = None
    if timing_path.is_file():
        try:
            timing_data = json.loads(timing_path.read_text(encoding="utf-8"))
            candidate = timing_data.get("scene_durations") if isinstance(timing_data, dict) else None
            if isinstance(candidate, list) and len(candidate) == len(scenes) and all(not isinstance(value, bool) for value in candidate):
                parsed = [float(value) for value in candidate]
                if all(math.isfinite(value) and value > 0 for value in parsed):
                    durations = parsed
        except (OSError, ValueError, TypeError, OverflowError):
            durations = None
    elapsed = 0.0
    entries = []
    for index, scene in enumerate(scenes, start=1):
        duration = durations[index - 1] if durations else default_duration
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
