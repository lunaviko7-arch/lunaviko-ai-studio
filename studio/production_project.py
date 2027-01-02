#!/usr/bin/env python3
"""Validate a portable, backend-neutral LUNAVIKO anime production project."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

PROJECT_SCHEMA_VERSION = 1
ID_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}$")


def _require_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string.")
    return value.strip()


def _unique_ids(items: list[dict], field: str) -> set[str]:
    found: set[str] = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"{field}[{index}] must be an object.")
        identifier = _require_text(item.get("id"), f"{field}[{index}].id")
        if not ID_PATTERN.fullmatch(identifier):
            raise ValueError(f"{field}[{index}].id contains unsupported characters.")
        if identifier in found:
            raise ValueError(f"Duplicate {field} id: {identifier}")
        found.add(identifier)
    return found


def validate_project(project: dict) -> dict:
    """Validate core series/episode/shot/asset relationships; return a summary."""
    if not isinstance(project, dict):
        raise ValueError("Project root must be an object.")
    if project.get("schema_version") != PROJECT_SCHEMA_VERSION:
        raise ValueError(f"schema_version must be {PROJECT_SCHEMA_VERSION}.")
    series = project.get("series")
    if not isinstance(series, dict):
        raise ValueError("series must be an object.")
    _require_text(series.get("title"), "series.title")
    _require_text(series.get("logline"), "series.logline")

    characters = project.get("characters", [])
    episodes = project.get("episodes", [])
    assets = project.get("assets", [])
    for field, values in (("characters", characters), ("episodes", episodes), ("assets", assets)):
        if not isinstance(values, list):
            raise ValueError(f"{field} must be a list.")
    character_ids = _unique_ids(characters, "characters")
    episode_ids = _unique_ids(episodes, "episodes")
    asset_ids = _unique_ids(assets, "assets")

    for index, character in enumerate(characters):
        _require_text(character.get("name"), f"characters[{index}].name")
        _require_text(character.get("visual_bible"), f"characters[{index}].visual_bible")
        voice = character.get("voice", {})
        if not isinstance(voice, dict):
            raise ValueError(f"characters[{index}].voice must be an object.")
        if voice:
            _require_text(voice.get("speaker_id"), f"characters[{index}].voice.speaker_id")

    shot_count = 0
    for e_index, episode in enumerate(episodes):
        _require_text(episode.get("title"), f"episodes[{e_index}].title")
        scenes = episode.get("scenes", [])
        if not isinstance(scenes, list):
            raise ValueError(f"episodes[{e_index}].scenes must be a list.")
        _unique_ids(scenes, f"episodes[{e_index}].scenes")
        for s_index, scene in enumerate(scenes):
            _require_text(scene.get("summary"), f"episodes[{e_index}].scenes[{s_index}].summary")
            shots = scene.get("shots", [])
            if not isinstance(shots, list):
                raise ValueError("scene.shots must be a list.")
            _unique_ids(shots, f"episodes[{e_index}].scenes[{s_index}].shots")
            for h_index, shot in enumerate(shots):
                shot_count += 1
                character_refs = shot.get("character_ids", [])
                asset_refs = shot.get("asset_ids", [])
                if not isinstance(character_refs, list) or not all(x in character_ids for x in character_refs):
                    raise ValueError(f"Shot references unknown character: episode {e_index}, scene {s_index}, shot {h_index}.")
                if not isinstance(asset_refs, list) or not all(x in asset_ids for x in asset_refs):
                    raise ValueError(f"Shot references unknown asset: episode {e_index}, scene {s_index}, shot {h_index}.")
                duration = shot.get("duration_seconds", 0)
                if isinstance(duration, bool) or not isinstance(duration, (int, float)) or duration <= 0:
                    raise ValueError("Every shot duration_seconds must be a positive number.")
                _require_text(shot.get("description"), "shot.description")

    return {
        "schema_version": PROJECT_SCHEMA_VERSION,
        "series_title": series["title"].strip(),
        "characters": len(character_ids),
        "episodes": len(episode_ids),
        "assets": len(asset_ids),
        "shots": shot_count,
    }


def load_project(path: str | Path) -> tuple[dict, dict]:
    source = Path(path)
    try:
        project = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot load production project {source}: {exc}") from exc
    return project, validate_project(project)


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="Validate a LUNAVIKO anime production project.")
    parser.add_argument("project", help="Path to production_project.json")
    args = parser.parse_args()
    _, summary = load_project(args.project)
    print(json.dumps({"valid": True, **summary}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
