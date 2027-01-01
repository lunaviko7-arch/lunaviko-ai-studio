#!/usr/bin/env python3
"""Run the complete LUNAVIKO draft pipeline from one story idea.

This uses the free offline story/art/audio components already in this project.
It does not publish or upload anything. Artwork is procedural 2D, not AI art.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"


def run(*command: str, optional: bool = False) -> bool:
    try:
        subprocess.run([sys.executable, *command], cwd=ROOT.parent, check=True)
        return True
    except (OSError, subprocess.CalledProcessError) as exc:
        if optional:
            print(f"Optional step skipped: {' '.join(command)} ({exc})")
            return False
        raise


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a complete review-ready LUNAVIKO video from one prompt."
    )
    parser.add_argument("--idea", required=True, help="One-sentence original story idea")
    parser.add_argument("--format", choices=("shorts", "landscape"), default="shorts")
    parser.add_argument("--length", choices=("short", "long"), default="short")
    parser.add_argument("--voice", default="en-us")
    parser.add_argument("--ai", action="store_true", help="Use real local AI models for story and scene images (requires CUDA GPU).")
    parser.add_argument("--story-model", default="Qwen/Qwen2.5-1.5B-Instruct")
    parser.add_argument("--image-model", default="stable-diffusion-v1-5/stable-diffusion-v1-5")
    args = parser.parse_args()

    if args.ai:
        try:
            import torch
        except ImportError as exc:
            raise SystemExit("AI dependencies missing. Install studio/requirements-ai.txt first.") from exc
        if not torch.cuda.is_available():
            raise SystemExit("AI mode needs a CUDA GPU. In Colab select Runtime > Change runtime type > GPU, then rerun.")

    OUTPUT.mkdir(parents=True, exist_ok=True)
    # Remove previous run assets so optional failures cannot silently reuse stale files.
    for name in (
        "narration.wav", "narration_timing.json", "background_music.wav",
        "subtitles.srt", "lunaviko_short.mp4", "lunaviko_short_audio.mp4",
        "thumbnail_draft.jpg", "youtube_metadata_draft.json",
        "lunaviko_review_package.zip",
    ):
        path = OUTPUT / name
        if path.is_file():
            path.unlink()

    if args.ai:
        run("studio/generate_ai_story.py", "--idea", args.idea,
            "--format", args.format, "--length", args.length,
            "--model", args.story_model)
        run("studio/generate_ai_art.py", "--model", args.image_model)
    else:
        run("studio/generate_story.py", "--idea", args.idea,
            "--format", args.format, "--length", args.length)
        run("studio/generate_art.py")
    run("studio/check_story.py")
    run("studio/generate_narration.py", "--voice", args.voice, optional=True)
    run("studio/generate_music.py")
    run("studio/generate_subtitles.py")
    run("studio/create_video.py")
    run("studio/prepare_publish.py")
    run("studio/package_output.py")

    video = OUTPUT / "lunaviko_short.mp4"
    package = OUTPUT / "lunaviko_review_package.zip"
    if not video.is_file() or not package.is_file():
        raise SystemExit("Pipeline did not produce the required video and review ZIP.")
    print("\nLUNAVIKO draft pipeline finished.")
    print(f"Video: {video}")
    print(f"Review package: {package}")
    print("Review the video and metadata manually. Nothing has been uploaded or published.")


if __name__ == "__main__":
    main()
