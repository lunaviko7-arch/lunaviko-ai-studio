#!/usr/bin/env python3
"""Bundle the finished video and review assets into one ZIP file."""
from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description="Package the LUNAVIKO video for review.")
    parser.add_argument("--output-dir", default=str(ROOT / "output"))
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
        ROOT / "story.json",
        ROOT / "REVIEW_CHECKLIST.md",
    ]
    package = output_dir / "lunaviko_review_package.zip"
    with zipfile.ZipFile(package, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for item in candidates:
            if item.is_file():
                archive.write(item, arcname=item.name)
                print(f"Added: {item.name}")
    print(f"Review package ready: {package}")
    print("This package is for manual review; nothing is uploaded or published.")


if __name__ == "__main__":
    main()
