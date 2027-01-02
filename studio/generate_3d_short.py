#!/usr/bin/env python3
"""Launch the experimental Blender-based LUNAVIKO 3D Shorts renderer."""
from __future__ import annotations
import argparse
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

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render an original vertical 3D story Short.")
    parser.add_argument("--idea", required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "output" / "lunaviko_3d_short.mp4")
    parser.add_argument("--duration", type=int, default=12)
    parser.add_argument("--blender", default="blender")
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
    args.output.parent.mkdir(parents=True, exist_ok=True)
    print("[LUNAVIKO 3D] Starting Blender render...", flush=True)
    result = subprocess.run(build_command(blender, args.idea.strip(), args.output, args.duration, args.characters_json), check=False)
    if result.returncode:
        print(f"Blender failed with exit code {result.returncode}.", file=sys.stderr)
        return result.returncode
    if not args.output.is_file() or args.output.stat().st_size == 0:
        print("Blender exited without creating the MP4.", file=sys.stderr)
        return 2
    print(f"[LUNAVIKO 3D] Draft rendered: {args.output}")
    print("Watch the complete video before using or publishing it.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
