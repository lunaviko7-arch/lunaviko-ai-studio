#!/usr/bin/env python3
"""Launch the experimental Blender-based LUNAVIKO 3D Shorts renderer."""
from __future__ import annotations
import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCENE = ROOT / "roblox_3d" / "blender_scene.py"

def build_command(blender: str, idea: str, output: Path, duration: int, characters_json: Path) -> list[str]:
    return [blender, "--background", "--python", str(SCENE), "--",
            "--idea", idea, "--output", str(output.resolve()),
            "--duration", str(duration), "--characters-json", str(characters_json.resolve())]

def validate_video(ffprobe: str, output: Path, expected_duration: int) -> tuple[bool, str]:
    """Check that the rendered file is a readable vertical H.264 video."""
    command = [
        ffprobe, "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,codec_name,width,height",
        "-of", "json", str(output),
    ]
    try:
        probe = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError as exc:
        return False, f"Could not execute ffprobe: {exc}"
    if probe.returncode:
        return False, probe.stderr.strip() or "ffprobe could not read the rendered file."
    try:
        metadata = json.loads(probe.stdout)
        video = next(s for s in metadata.get("streams", []) if s.get("codec_type") == "video")
        duration = float(metadata["format"]["duration"])
    except (ValueError, KeyError, StopIteration, TypeError, json.JSONDecodeError):
        return False, "ffprobe returned incomplete or invalid video metadata."
    if not math.isfinite(duration) or duration <= 0:
        return False, "ffprobe returned a non-finite or non-positive video duration."
    if video.get("codec_name") != "h264":
        return False, f"Expected H.264 video, got {video.get('codec_name')!r}."
    dimensions = (video.get("width"), video.get("height"))
    if dimensions != (720, 1280):
        return False, f"Expected 720x1280 vertical video, got {dimensions[0]}x{dimensions[1]}."
    if abs(duration - expected_duration) > 1.0:
        return False, f"Expected about {expected_duration}s, got {duration:.2f}s."
    return True, f"Validated H.264 720x1280 video, {duration:.2f}s."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render an original vertical 3D story Short.")
    parser.add_argument("--idea", required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "output" / "lunaviko_3d_short.mp4")
    parser.add_argument("--duration", type=int, default=12)
    parser.add_argument("--blender", default="blender")
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--characters-json", type=Path, default=SCENE.parent / "characters.json")
    args = parser.parse_args(argv)
    if not args.idea.strip():
        parser.error("--idea cannot be empty")
    if not 5 <= args.duration <= 30:
        parser.error("--duration must be between 5 and 30 seconds")
    if not SCENE.is_file():
        parser.error(f"Blender scene script missing: {SCENE}")
    if not args.characters_json.is_file():
        parser.error(f"Character profile file missing: {args.characters_json}")
    blender = shutil.which(args.blender)
    if not blender:
        parser.error("Blender was not found. Install Blender and put it on PATH.")
    ffprobe = shutil.which(args.ffprobe)
    if not ffprobe:
        parser.error("ffprobe was not found. Install FFmpeg (including ffprobe) and put it on PATH.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    print("[LUNAVIKO 3D] Starting Blender render...", flush=True)
    result = subprocess.run(build_command(blender, args.idea.strip(), args.output, args.duration, args.characters_json), check=False)
    if result.returncode:
        print(f"Blender failed with exit code {result.returncode}.", file=sys.stderr)
        return result.returncode
    if not args.output.is_file() or args.output.stat().st_size == 0:
        print("Blender exited without creating the MP4.", file=sys.stderr)
        return 2
    valid, message = validate_video(ffprobe, args.output, args.duration)
    if not valid:
        print(f"Rendered file failed validation: {message}", file=sys.stderr)
        return 3
    print(f"[LUNAVIKO 3D] Draft rendered: {args.output}")
    print(f"[LUNAVIKO 3D] {message}")
    print("Watch the complete video before using or publishing it.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
