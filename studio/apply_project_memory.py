#!/usr/bin/env python3
"""Apply local series canon to a generated story and persist its episode record."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from production_services import (
    apply_continuity_to_story, load_project_state, save_project_state,
    update_state_from_story,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--story", type=Path, default=ROOT / "story.json")
    parser.add_argument("--state", type=Path, default=ROOT / "output" / "project_memory.json")
    parser.add_argument("--episode-id", required=True)
    parser.add_argument("--episode-title", default=None)
    args = parser.parse_args()
    story = json.loads(args.story.read_text(encoding="utf-8"))
    state = load_project_state(args.state)
    character_registry = ROOT / "roblox_3d" / "characters.json"
    if character_registry.is_file():
        registry = json.loads(character_registry.read_text(encoding="utf-8"))
        for role in ("hero", "friend"):
            profile = registry.get(role, {})
            if not isinstance(profile, dict) or not profile.get("id"):
                continue
            colors = {
                key: profile.get(key) for key in ("body_color", "accent_color", "skin_color")
            }
            appearance = "Original reusable block-style character; color profile " + json.dumps(colors)
            state.setdefault("characters", {}).setdefault(profile["id"], {
                "name": str(profile.get("display_name") or profile["id"]),
                "appearance": appearance,
                "outfit": "",
                "voice_profile": "",
                "notes": "Stable character registry ID; horizontal staging x=" + str(profile.get("x", 0)),
            })
    apply_continuity_to_story(story, state)
    temporary = args.story.with_suffix(args.story.suffix + ".tmp")
    temporary.write_text(json.dumps(story, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                         encoding="utf-8")
    temporary.replace(args.story)
    update_state_from_story(state, story, episode_id=args.episode_id,
                            episode_title=args.episode_title)
    save_project_state(args.state, state)
    print(f"Applied series continuity and saved episode {args.episode_id} to {args.state}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
