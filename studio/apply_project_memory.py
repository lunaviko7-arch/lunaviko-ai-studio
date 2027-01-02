#!/usr/bin/env python3
"""Seed character canon, apply continuity to a story, and persist episode memory."""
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
from roblox_3d.character_identity import enforce_character_identity, validate_character_registry


def seed_character_registry(state: dict, registry_path: Path | None = None, *, approve_identity_changes: bool = False) -> dict:
    """Add stable reusable Blender character profiles without replacing existing canon."""
    character_registry = registry_path or ROOT / "roblox_3d" / "characters.json"
    if not character_registry.is_file():
        return state
    registry = json.loads(character_registry.read_text(encoding="utf-8"))
    validate_character_registry(registry)
    canonical_roles = {}
    for character_id, record in state.setdefault("characters", {}).items():
        if not isinstance(record, dict) or record.get("registry_status") == "retired":
            continue
        saved = record.get("registry_profile")
        slot = record.get("registry_slot")
        if isinstance(saved, dict) and isinstance(slot, str):
            canonical_roles[slot] = saved
    for role in ("hero", "friend"):
        profile = registry.get(role, {})
        if isinstance(profile, dict) and profile.get("id") and role not in canonical_roles:
            record = state["characters"].get(str(profile["id"]), {})
            saved = record.get("registry_profile") if isinstance(record, dict) else None
            if isinstance(saved, dict):
                canonical_roles[role] = saved
    canonical = {"version": 1, **canonical_roles}
    if canonical_roles:
        enforce_character_identity(canonical, registry, approve_identity_changes=approve_identity_changes)
    active_profiles = {role: registry[role] for role in ("hero", "friend")
                       if isinstance(registry.get(role), dict)}
    active_slots = set(active_profiles)
    active_ids = {str(profile.get("id")) for profile in active_profiles.values()}
    for character_id, record in state["characters"].items():
        if isinstance(record, dict) and record.get("registry_slot") and (
            record["registry_slot"] not in active_slots or character_id not in active_ids
        ):
            record["registry_status"] = "retired"
    for role in ("hero", "friend"):
        profile = registry.get(role, {})
        if not isinstance(profile, dict) or not profile.get("id"):
            continue
        colors = {
            key: profile.get(key) for key in ("body_color", "accent_color", "skin_color")
        }
        appearance = "Original reusable block-style character; color profile " + json.dumps(colors)
        character_id = str(profile["id"])
        existing = state.setdefault("characters", {}).get(character_id)
        if isinstance(existing, dict):
            existing.setdefault("name", str(profile.get("display_name") or character_id))
            if not str(existing.get("appearance") or "").strip():
                existing["appearance"] = appearance
            existing.setdefault("outfit", "")
            existing.setdefault("voice_profile", "")
            existing.setdefault("notes", "Stable character registry ID")
            existing["registry_slot"] = role
            existing["registry_status"] = "active"
            existing["registry_profile"] = {field: profile[field] for field in
                                            ("id", "display_name", "body_color", "accent_color", "skin_color")}
        else:
            state["characters"][character_id] = {
                "name": str(profile.get("display_name") or character_id),
                "appearance": appearance,
                "outfit": "",
                "voice_profile": "",
                "notes": "Stable character registry ID; horizontal staging x=" + str(profile.get("x", 0)),
                "registry_slot": role,
                "registry_status": "active",
                "registry_profile": {field: profile[field] for field in
                                     ("id", "display_name", "body_color", "accent_color", "skin_color")},
            }
    return state


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--story", type=Path, default=ROOT / "story.json")
    parser.add_argument("--state", type=Path, default=ROOT / "output" / "project_memory.json")
    parser.add_argument("--episode-id", required=False)
    parser.add_argument("--episode-title", default=None)
    parser.add_argument("--approve-character-changes", action="store_true", help="Approve detected permanent character identity changes.")
    parser.add_argument("--seed-only", action="store_true",
                        help="Seed stable character profiles before generating the next story.")
    args = parser.parse_args()
    state = load_project_state(args.state)
    try:
        seed_character_registry(state, approve_identity_changes=args.approve_character_changes)
    except ValueError as exc:
        parser.error(str(exc))
    if args.seed_only:
        save_project_state(args.state, state)
        print(f"Seeded stable character canon in {args.state}")
        return 0
    if not args.episode_id:
        parser.error("--episode-id is required unless --seed-only is used")
    story = json.loads(args.story.read_text(encoding="utf-8"))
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
