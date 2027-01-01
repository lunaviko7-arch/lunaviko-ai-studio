#!/usr/bin/env python3
"""Validate a LUNAVIKO story file and report missing scene artwork."""
from __future__ import annotations
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def main() -> int:
    story_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "story.json"
    if not story_path.is_file():
        print(f"ERROR: story file not found: {story_path}")
        return 1
    try:
        data = json.loads(story_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read valid JSON: {exc}")
        return 1
    errors = []
    if not isinstance(data.get("title"), str) or not data["title"].strip():
        errors.append("title must be a non-empty string")
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        errors.append("scenes must be a non-empty list")
        scenes = []
    for number, scene in enumerate(scenes, 1):
        if not isinstance(scene, dict):
            errors.append(f"scene {number} must be an object")
            continue
        for field in ("caption", "visual_prompt", "image"):
            if not isinstance(scene.get(field), str) or not scene[field].strip():
                errors.append(f"scene {number}: {field} must be a non-empty string")
    if errors:
        print("STORY CHECK FAILED")
        for error in errors:
            print(f"- {error}")
        return 1
    missing = []
    for scene in scenes:
        image_path = ROOT / scene["image"]
        if not image_path.is_file():
            missing.append(scene["image"])
    print(f"Story check passed: {len(scenes)} scenes.")
    if missing:
        print(f"Artwork not supplied for {len(missing)} scene(s); video builder will use placeholders:")
        for item in missing:
            print(f"- {item}")
    else:
        print("All scene artwork files are present.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
