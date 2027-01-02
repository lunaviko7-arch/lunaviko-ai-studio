#!/usr/bin/env python3
"""Shared, backend-neutral production contract for LUNAVIKO.

Adapters translate existing story/character/shot-plan data into this stable
contract. Rendering backends should consume the contract rather than invent
private character, scene, or timing identifiers.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
ANIMATION_PRESETS = {"walk", "run", "point", "react", "wave", "celebrate", "gentle_idle", "idle"}
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string.")
    return value.strip()


def _items(value: Any, field: str) -> list:
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list.")
    return value


def _id_set(items: list, field: str) -> set[str]:
    found: set[str] = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"{field}[{index}] must be an object.")
        identifier = _text(item.get("id"), f"{field}[{index}].id")
        if not _ID.fullmatch(identifier):
            raise ValueError(f"{field}[{index}].id has unsupported characters.")
        if identifier in found:
            raise ValueError(f"Duplicate {field} id: {identifier}")
        found.add(identifier)
    return found


def validate_production_project(project: dict) -> dict:
    """Validate shared IDs, references, durations and timeline ordering."""
    if not isinstance(project, dict) or project.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"Project schema_version must be {SCHEMA_VERSION}.")
    metadata = project.get("project")
    if not isinstance(metadata, dict):
        raise ValueError("project must be an object.")
    _text(metadata.get("id"), "project.id")
    _text(metadata.get("title"), "project.title")
    video_format = metadata.get("format", "shorts")
    if video_format not in {"shorts", "landscape"}:
        raise ValueError("project.format must be shorts or landscape.")

    characters = _items(project.get("characters", []), "characters")
    environments = _items(project.get("environments", []), "environments")
    assets = _items(project.get("assets", []), "assets")
    scenes = _items(project.get("scenes", []), "scenes")
    character_ids = _id_set(characters, "characters")
    environment_ids = _id_set(environments, "environments")
    asset_ids = _id_set(assets, "assets")
    scene_ids = _id_set(scenes, "scenes")

    for index, character in enumerate(characters):
        _text(character.get("name"), f"characters[{index}].name")
        voice = character.get("voice_profile_id")
        if voice is not None:
            _text(voice, f"characters[{index}].voice_profile_id")
    for index, environment in enumerate(environments):
        _text(environment.get("name"), f"environments[{index}].name")
    for index, asset in enumerate(assets):
        _text(asset.get("kind"), f"assets[{index}].kind")
        _text(asset.get("path"), f"assets[{index}].path")

    previous_start = -1.0
    shot_count = 0
    for index, scene in enumerate(scenes):
        _text(scene.get("summary"), f"scenes[{index}].summary")
        duration = scene.get("duration_seconds")
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
            raise ValueError(f"scenes[{index}].duration_seconds must be positive and finite.")
        environment_id = scene.get("environment_id")
        if environment_id is not None and environment_id not in environment_ids:
            raise ValueError(f"Scene references unknown environment: {environment_id}")
        for character_id in _items(scene.get("character_ids", []), f"scenes[{index}].character_ids"):
            if character_id not in character_ids:
                raise ValueError(f"Scene references unknown character: {character_id}")
        for asset_id in _items(scene.get("asset_ids", []), f"scenes[{index}].asset_ids"):
            if asset_id not in asset_ids:
                raise ValueError(f"Scene references unknown asset: {asset_id}")
        start = scene.get("start_seconds", 0.0)
        if isinstance(start, bool) or not isinstance(start, (int, float)) or not math.isfinite(start) or start < 0:
            raise ValueError(f"scenes[{index}].start_seconds must be finite and non-negative.")
        if start < previous_start:
            raise ValueError("Scenes must be ordered by start_seconds.")
        previous_start = float(start)
        action = scene.get("action", {})
        if not isinstance(action, dict):
            raise ValueError(f"scenes[{index}].action must be an object.")
        preset = action.get("preset", "gentle_idle")
        if not isinstance(preset, str) or preset not in ANIMATION_PRESETS:
            raise ValueError(f"scenes[{index}].action.preset is unsupported: {preset}")
        dialogue = _items(scene.get("dialogue", []), f"scenes[{index}].dialogue")
        for d_index, line in enumerate(dialogue):
            if not isinstance(line, dict):
                raise ValueError(f"scenes[{index}].dialogue[{d_index}] must be an object.")
            _text(line.get("text"), f"scenes[{index}].dialogue[{d_index}].text")
            speaker = line.get("speaker_id")
            if speaker is not None and speaker not in character_ids:
                raise ValueError(f"Dialogue references unknown speaker: {speaker}")
            offset = line.get("start_offset_seconds", 0.0)
            line_duration = line.get("duration_seconds")
            if isinstance(offset, bool) or not isinstance(offset, (int, float)) or not math.isfinite(offset) or offset < 0 or offset >= duration:
                raise ValueError(f"scenes[{index}].dialogue[{d_index}].start_offset_seconds must be within the scene.")
            if line_duration is not None and (isinstance(line_duration, bool) or not isinstance(line_duration, (int, float)) or not math.isfinite(line_duration) or line_duration <= 0 or offset + line_duration > duration + 1e-6):
                raise ValueError(f"scenes[{index}].dialogue[{d_index}].duration_seconds must fit inside the scene.")
            emotion = line.get("emotion", "neutral")
            if not isinstance(emotion, str) or emotion not in {"neutral", "happy", "excited", "surprised", "worried", "sad", "curious", "angry"}:
                raise ValueError(f"scenes[{index}].dialogue[{d_index}].emotion is unsupported: {emotion}")
        shot_count += 1

    return {
        "schema_version": SCHEMA_VERSION,
        "project_id": metadata["id"],
        "characters": len(character_ids),
        "environments": len(environment_ids),
        "assets": len(asset_ids),
        "scenes": len(scene_ids),
        "shots": shot_count,
        "duration_seconds": round(sum(float(scene["duration_seconds"]) for scene in scenes), 3),
    }


def adapt_existing_pipeline(
    story: dict,
    character_profiles: dict,
    shot_plan: dict,
    *,
    project_id: str = "lunaviko_project",
    assets: list[dict] | None = None,
    environments: list[dict] | None = None,
) -> dict:
    """Adapt current story.json, characters.json and shot-plan structures."""
    if not isinstance(story, dict) or not isinstance(character_profiles, dict) or not isinstance(shot_plan, dict):
        raise ValueError("Story, character profiles and shot plan must be JSON objects.")
    profile_items = [character_profiles[key] for key in ("hero", "friend") if isinstance(character_profiles.get(key), dict)]
    characters = []
    profile_id_map: dict[str, str] = {}
    target_aliases: dict[str, str] = {}
    speaker_aliases: dict[str, str] = {}
    for key in ("hero", "friend"):
        profile = character_profiles.get(key)
        if not isinstance(profile, dict):
            continue
        character_id = _text(profile.get("id"), f"{key}.id")
        display_name = _text(profile.get("display_name"), f"{key}.display_name")
        profile_id_map[character_id] = character_id
        speaker_aliases[character_id.lower()] = character_id
        speaker_aliases[display_name.lower()] = character_id
        speaker_aliases[key] = character_id
        if key == "hero":
            speaker_aliases.update({
                "character_1": character_id, "character1": character_id,
                "speaker_1": character_id,
            })
        elif key == "friend":
            speaker_aliases.update({
                "character_2": character_id, "character2": character_id,
                "speaker_2": character_id,
            })
        target_aliases[character_id.lower()] = character_id
        target_aliases[display_name.lower()] = character_id
        target_aliases[key] = character_id
        if key == "hero":
            target_aliases.update({
                "character_1": character_id, "character1": character_id,
                "speaker_1": character_id,
            })
        elif key == "friend":
            target_aliases.update({
                "character_2": character_id, "character2": character_id,
                "speaker_2": character_id,
            })
    for profile in profile_items:
        character_id = _text(profile.get("id"), "character.id")
        display_name = _text(profile.get("display_name"), "character.display_name")
        characters.append({
            "id": character_id,
            "name": display_name,
            "profile": dict(profile),
            "voice_profile_id": profile.get("voice_profile_id"),
        })
    if not characters:
        raise ValueError("Character profiles must include at least one hero or friend.")

    environment_list = environments if environments is not None else [
        {"id": "default_environment", "name": "Default procedural environment"}
    ]
    environment_id = environment_list[0]["id"] if environment_list else None
    shots = _items(shot_plan.get("shots"), "shot_plan.shots")
    scenes = []
    for index, shot in enumerate(shots):
        if not isinstance(shot, dict):
            raise ValueError(f"shot_plan.shots[{index}] must be an object.")
        start = shot.get("start_seconds", 0.0)
        duration = shot.get("duration_seconds")
        target = str(shot.get("motion_target") or "both").strip()
        normalized_target = target_aliases.get(target.lower(), target)
        if normalized_target in profile_id_map:
            cast = [normalized_target]
        else:
            cast = [item["id"] for item in characters]
        dialogue = []
        raw_lines = shot.get("dialogue_lines")
        if raw_lines:
            if not isinstance(raw_lines, list):
                raise ValueError(f"shot_plan.shots[{index}].dialogue_lines must be a list.")
            for line_index, line in enumerate(raw_lines):
                if not isinstance(line, dict):
                    raise ValueError(f"shot_plan.shots[{index}].dialogue_lines[{line_index}] must be an object.")
                raw_speaker = line.get("speaker_id")
                mapped_speaker = speaker_aliases.get(str(raw_speaker).strip().lower()) if raw_speaker is not None else None
                dialogue.append({
                    "text": _text(line.get("text"), f"shot_plan.shots[{index}].dialogue_lines[{line_index}].text"),
                    "speaker_id": mapped_speaker,
                    "start_offset_seconds": line.get("start_offset_seconds", float(line.get("start_seconds", start)) - float(start) if line.get("start_seconds") is not None else float(duration) * line_index / max(1, len(raw_lines))),
                    "duration_seconds": line.get("duration_seconds", float(line.get("end_seconds")) - float(line.get("start_seconds")) if line.get("end_seconds") is not None and line.get("start_seconds") is not None else float(duration) / max(1, len(raw_lines))),
                    "emotion": line.get("emotion", "neutral"),
                })
        else:
            narration = str(shot.get("dialogue_text") or shot.get("narration") or shot.get("caption") or "").strip()
            speaker_id = shot.get("speaker_id")
            if narration:
                mapped_speaker = speaker_aliases.get(str(speaker_id).strip().lower()) if speaker_id is not None else None
                dialogue.append({"text": narration, "speaker_id": mapped_speaker})
        scenes.append({
            "id": str(shot.get("shot_id") or f"scene_{index + 1:03d}"),
            "summary": str(shot.get("caption") or shot.get("visual_prompt") or f"Shot {index + 1}").strip(),
            "start_seconds": float(start),
            "duration_seconds": float(duration),
            "environment_id": environment_id,
            "character_ids": cast,
            "asset_ids": [],
            "dialogue": dialogue,
            "camera": shot.get("camera", {}),
            "action": {
                "description": shot.get("character_motion", ""),
                "preset": shot.get("motion_preset", "gentle_idle"),
                "target": normalized_target,
            },
            "visual_prompt": str(shot.get("visual_prompt") or ""),
            "action_beat": shot.get("action_beat") is True,
        })

    project = {
        "schema_version": SCHEMA_VERSION,
        "project": {
            "id": project_id,
            "title": str(shot_plan.get("title") or story.get("title") or "LUNAVIKO Project"),
            "format": str(shot_plan.get("video_format") or story.get("video_format") or "shorts"),
            "fps": int(shot_plan.get("fps") or story.get("fps") or 24),
        },
        "series": {"title": str(story.get("series_title") or story.get("title") or "LUNAVIKO Series")},
        "characters": characters,
        "environments": environment_list,
        "assets": list(assets or []),
        "scenes": scenes,
        "outputs": {},
    }
    validate_production_project(project)
    return project



def production_project_to_shot_plan(project: dict) -> dict:
    """Build the Blender renderer's established shot-plan shape from canonical data."""
    summary = validate_production_project(project)
    shots = []
    for index, scene in enumerate(project["scenes"], start=1):
        dialogue = scene.get("dialogue", [])
        primary_line = dialogue[0] if dialogue else {}
        scene_start = float(scene.get("start_seconds", 0.0))
        scene_duration = float(scene["duration_seconds"])
        timeline_lines = []
        for line_index, line in enumerate(dialogue):
            offset = float(line.get("start_offset_seconds", 0.0))
            remaining = max(0.05, scene_duration - offset)
            line_duration = float(line.get("duration_seconds") or remaining)
            timeline_lines.append({
                "text": line["text"],
                "speaker_id": line.get("speaker_id"),
                "start_seconds": round(scene_start + offset, 3),
                "end_seconds": round(scene_start + min(scene_duration, offset + line_duration), 3),
                "emotion": line.get("emotion", "neutral"),
            })
        action = scene.get("action", {})
        start = float(scene.get("start_seconds", 0.0))
        duration = float(scene["duration_seconds"])
        shots.append({
            "shot_id": scene["id"],
            "scene_index": index,
            "start_seconds": start,
            "end_seconds": round(start + duration, 3),
            "duration_seconds": duration,
            "caption": scene["summary"],
            "narration": str(primary_line.get("text", "")),
            "speaker_id": primary_line.get("speaker_id"),
            "dialogue_text": str(primary_line.get("text", "")),
            "dialogue_lines": timeline_lines,
            "camera": dict(scene.get("camera") or {}),
            "character_motion": str(action.get("description", "")),
            "motion_preset": str(action.get("preset", "gentle_idle")),
            "motion_target": str(action.get("target", "both")),
            "visual_prompt": str(scene.get("visual_prompt", "")),
            "action_beat": bool(scene.get("action_beat", False)),
        })
    return {
        "schema_version": 1,
        "title": project["project"]["title"],
        "idea": project.get("series", {}).get("title", project["project"]["title"]),
        "video_format": project["project"].get("format", "shorts"),
        "fps": project["project"].get("fps", 24),
        "total_duration_seconds": summary["duration_seconds"],
        "shot_count": len(shots),
        "shots": shots,
    }

def write_production_project(project: dict, destination: str | Path) -> Path:
    """Atomically write a validated canonical project JSON."""
    validate_production_project(project)
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(project, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)
    return path
