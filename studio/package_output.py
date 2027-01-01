#!/usr/bin/env python3
"""Bundle the finished video and all referenced review assets into one ZIP file."""
from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description="Package the LUNAVIKO video for review.")
    parser.add_argument("--output-dir", default=str(ROOT / "output"))
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    video = output_dir / "lunaviko_short.mp4"
    if not video.is_file() or video.stat().st_size == 0:
        raise SystemExit("Finished MP4 not found. Run studio/create_video.py first.")

    candidates = [
        video,
        output_dir / "subtitles.srt",
        output_dir / "thumbnail_draft.jpg",
        output_dir / "youtube_metadata_draft.json",
        output_dir / "narration.wav",
        output_dir / "narration_timing.json",
        output_dir / "background_music.wav",
        output_dir / "pipeline_status.json",
        output_dir / "animation_status.json",
        output_dir / "trend_brief.json",
        Path(args.story),
        ROOT / "REVIEW_CHECKLIST.md",
    ]

    # Include the exact scene images referenced by the final story, not every
    # stale file in assets/. Resolve paths and reject references outside studio/.
    story_path = Path(args.story).resolve()
    if story_path.is_file():
        try:
            story = json.loads(story_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SystemExit(f"Cannot read story JSON for review packaging: {exc}") from exc
        if not isinstance(story, dict):
            raise SystemExit("Story JSON must contain an object.")
        scenes = story.get("scenes", [])
        if not isinstance(scenes, list):
            raise SystemExit("Story scenes must be a list.")
        for scene in scenes:
            if not isinstance(scene, dict):
                continue
            for asset_key in ("image", "animation"):
                asset_name = scene.get(asset_key)
                if not isinstance(asset_name, str) or not asset_name.strip():
                    continue
                asset_path = (ROOT / asset_name).resolve()
                # Resolve symlinks before checking containment to prevent ZIP
                # entries from escaping the studio assets directory.
                if asset_path.is_relative_to(ROOT) and asset_path.is_file():
                    candidates.append(asset_path)

    package = output_dir / "lunaviko_review_package.zip"
    added = set()
    with zipfile.ZipFile(package, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for item in candidates:
            if item.is_file():
                # Keep scene paths grouped in the ZIP while preserving the
                # familiar top-level names for the video and review documents.
                arcname = item.relative_to(ROOT).as_posix() if item.is_relative_to(ROOT) and item.parent != output_dir else item.name
                if arcname in added:
                    continue
                archive.write(item, arcname=arcname)
                added.add(arcname)
                print(f"Added: {arcname}")
    print(f"Review package ready: {package}")
    print("This package is for manual review; nothing is uploaded or published.")


if __name__ == "__main__":
    main()
