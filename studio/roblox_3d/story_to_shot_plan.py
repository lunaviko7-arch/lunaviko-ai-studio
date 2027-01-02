#!/usr/bin/env python3
"""Convert a generated LUNAVIKO story JSON into a timed 3D shot plan.

This is a deterministic bridge: it preserves each scene's creative directions
and assigns a readable camera setup that the Blender renderer can consume.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

CAMERA_PRESETS = (
    {"id": "wide", "framing": "wide two-shot", "angle": "eye-level", "movement": "gentle push-in", "focus": "both"},
    {"id": "hero_close", "framing": "hero close-up", "angle": "slightly low", "movement": "slow push-in", "focus": "hero"},
    {"id": "friend_close", "framing": "friend close-up", "angle": "eye-level", "movement": "subtle drift", "focus": "friend"},
    {"id": "over_shoulder", "framing": "over-the-shoulder medium shot", "angle": "eye-level", "movement": "short lateral slide", "focus": "both"},
    {"id": "detail", "framing": "expressive detail close-up", "angle": "slightly high", "movement": "gentle push-in", "focus": "hero"},
    {"id": "tracking", "framing": "moving medium shot", "angle": "eye-level", "movement": "tracking follow", "focus": "action"},
)

EMOTION_LABELS = {"neutral", "happy", "excited", "surprised", "worried", "sad", "curious", "angry"}


def infer_scene_emotion(scene: dict[str, Any]) -> str:
    """Use an explicit supported emotion first, otherwise infer a conservative story cue."""
    explicit = str(scene.get("emotion") or "").strip().lower()
    if explicit in EMOTION_LABELS:
        return explicit
    text = " ".join(str(scene.get(key) or "") for key in
                    ("caption", "narration", "description", "character_motion", "action_beat")).lower()
    cues = (
        ("surprised", ("surprise", "shocked", "astonished", "suddenly")),
        ("excited", ("excited", "thrilled", "can't wait", "cannot wait")),
        ("worried", ("worried", "nervous", "anxious", "afraid", "scared")),
        ("sad", ("sad", "lonely", "disappointed", "misses")),
        ("angry", ("angry", "furious", "annoyed", "argues")),
        ("curious", ("curious", "wonders", "mystery", "what is", "investigates")),
        ("happy", ("happy", "joyful", "smiles", "laughs", "celebrates")),
    )
    for emotion, words in cues:
        if any(word in text for word in words):
            return emotion
    return "neutral"


def _normalise_emotion(value: Any, fallback: str = "neutral") -> str:
    label = str(value or "").strip().lower()
    return label if label in EMOTION_LABELS else fallback


def _select_camera_preset(scene: dict[str, Any], index: int, previous_id: str | None) -> dict[str, Any]:
    """Choose framing from story intent while avoiding needless adjacent repetition."""
    direction = str(scene.get("camera_direction") or "").strip().lower()
    emotion = infer_scene_emotion(scene)
    motion = str(scene.get("motion_action") or scene.get("motion_preset") or
                 scene.get("character_motion") or "").lower()
    if "track" in direction or "follow" in direction or "run" in motion:
        preferred = CAMERA_PRESETS[5]
    elif "wide" in direction or "establish" in direction:
        preferred = CAMERA_PRESETS[0]
    elif "over-the-shoulder" in direction or "over the shoulder" in direction:
        preferred = CAMERA_PRESETS[3]
    elif "friend" in direction:
        preferred = CAMERA_PRESETS[2]
    elif "low-angle" in direction or "low angle" in direction:
        preferred = {**CAMERA_PRESETS[1], "angle": "low-angle"}
    elif "close" in direction:
        preferred = CAMERA_PRESETS[4 if scene.get("action_beat") else 1]
    elif scene.get("action_beat") or any(word in motion for word in ("run", "walk", "chase")):
        preferred = CAMERA_PRESETS[5]
    elif emotion == "surprised":
        preferred = CAMERA_PRESETS[4]
    elif emotion in {"worried", "sad"}:
        preferred = CAMERA_PRESETS[2]
    elif scene.get("dialogue_lines"):
        preferred = CAMERA_PRESETS[3]
    elif index % 2:
        preferred = CAMERA_PRESETS[1]
    else:
        preferred = CAMERA_PRESETS[0]
    if preferred["id"] == previous_id and not direction:
        alternatives = [preset for preset in CAMERA_PRESETS if preset["id"] != previous_id]
        preferred = alternatives[(index - 1) % len(alternatives)]
    return {**preferred, "source_direction": str(scene.get("camera_direction") or "").strip() or None}


def _positive_number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        raise ValueError(f"{label} must be a positive number.")
    return float(value)

def build_shot_plan(story: dict[str, Any], narration_timing: dict[str, Any] | None = None) -> dict[str, Any]:
    """Create ordered timed shots, optionally aligned to generated narration segments."""
    if not isinstance(story, dict):
        raise ValueError("Story root must be an object.")
    scenes = story.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Story must contain a non-empty scenes list.")
    default_duration = _positive_number(story.get("scene_duration_seconds", 4), "scene_duration_seconds")
    timed_durations = None
    if narration_timing is not None:
        if not isinstance(narration_timing, dict):
            raise ValueError("Narration timing root must be an object.")
        timed_durations = narration_timing.get("scene_durations")
        if not isinstance(timed_durations, list) or len(timed_durations) != len(scenes):
            raise ValueError("Narration timing scene_durations must match the story scene count.")
        for index, value in enumerate(timed_durations):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 < value <= 60:
                raise ValueError(f"narration scene_durations[{index}] must be finite and between 0 and 60 seconds.")
    shots = []
    cursor = 0.0
    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            raise ValueError(f"scenes[{index - 1}] must be an object.")
        duration = _positive_number(timed_durations[index - 1], f"narration scene_durations[{index - 1}]") if timed_durations is not None else _positive_number(scene.get("duration_seconds", default_duration), f"scenes[{index - 1}].duration_seconds")
        caption = scene.get("caption") or scene.get("narration") or scene.get("description")
        if not isinstance(caption, str) or not caption.strip():
            raise ValueError(f"scenes[{index - 1}] needs a caption or narration.")
        camera_preset = _select_camera_preset(scene, index, shots[-1]["camera"]["id"] if shots else None)
        scene_emotion = infer_scene_emotion(scene)
        start = round(cursor, 3)
        end = round(start + duration, 3)
        valid_motion = {"walk", "run", "point", "react", "wave", "celebrate", "gentle_idle", "idle"}
        motion_preset = str(scene.get("motion_action") or scene.get("motion_preset") or "").strip().lower()
        if motion_preset not in valid_motion:
            motion_preset = ""
        if not motion_preset:
            motion_text = str(scene.get("character_motion") or "").lower()
            if "run" in motion_text: motion_preset = "run"
            elif "walk" in motion_text: motion_preset = "walk"
            elif "point" in motion_text: motion_preset = "point"
            elif "celebrat" in motion_text: motion_preset = "celebrate"
            elif "react" in motion_text or "surprise" in motion_text: motion_preset = "react"
            else: motion_preset = "gentle_idle"
        dialogue_lines = []
        raw_dialogue = scene.get("dialogue_lines")
        if raw_dialogue is not None:
            if not isinstance(raw_dialogue, list):
                raise ValueError(f"scenes[{index - 1}].dialogue_lines must be a list.")
            for line_index, line in enumerate(raw_dialogue):
                if not isinstance(line, dict) or not isinstance(line.get("text"), str) or not line["text"].strip():
                    raise ValueError(f"scenes[{index - 1}].dialogue_lines[{line_index}] needs non-empty text.")
                line_start = line.get("start_offset_seconds", duration * line_index / max(1, len(raw_dialogue)))
                line_duration = line.get("duration_seconds", duration / max(1, len(raw_dialogue)))
                if (isinstance(line_start, bool) or not isinstance(line_start, (int, float))
                    or not math.isfinite(line_start) or line_start < 0 or line_start >= duration):
                    raise ValueError(f"scenes[{index - 1}].dialogue_lines[{line_index}].start_offset_seconds is outside the scene.")
                if (isinstance(line_duration, bool) or not isinstance(line_duration, (int, float))
                    or not math.isfinite(line_duration) or line_duration <= 0 or line_start + line_duration > duration + 1e-6):
                    raise ValueError(f"scenes[{index - 1}].dialogue_lines[{line_index}].duration_seconds must fit inside the scene.")
                dialogue_lines.append({
                    "text": line["text"].strip(),
                    "speaker_id": str(line.get("speaker_id") or "").strip() or None,
                    "start_seconds": round(start + line_start, 3),
                    "end_seconds": round(start + line_start + line_duration, 3),
                    "emotion": _normalise_emotion(line.get("emotion"), scene_emotion),
                })
        shots.append({
            "shot_id": f"shot_{index:03d}",
            "scene_index": index,
            "start_seconds": start,
            "end_seconds": end,
            "duration_seconds": duration,
            "caption": caption.strip(),
            "narration": str(scene.get("narration") or caption).strip(),
            "speaker_id": str(scene.get("speaker_id") or "").strip() or None,
            "dialogue_text": str(scene.get("narration") or caption).strip(),
            "dialogue_lines": dialogue_lines,
            "camera": camera_preset,
            "character_motion": str(scene.get("character_motion") or "characters react naturally to the story beat").strip(),
            "visual_prompt": str(scene.get("visual_prompt") or "").strip(),
            "action_beat": scene.get("action_beat") is True,
            "emotion": scene_emotion,
            "motion_preset": motion_preset,
            "motion_profile": {
                "interpolation": "smoothstep",
                "anticipation": motion_preset in {"run", "react", "celebrate"},
                "follow_through": motion_preset in {"walk", "run", "wave", "celebrate"},
                "deterministic": True,
            },
            "motion_target": str(
                scene.get("motion_target") or scene.get("character_id")
                or scene.get("speaker_id") or "both"
            ).strip(),
        })
        cursor = end
    return {
        "schema_version": 1,
        "title": str(story.get("title") or "LUNAVIKO Story"),
        "idea": str(story.get("idea") or ""),
        "video_format": str(story.get("video_format") or "shorts"),
        "fps": int(story.get("fps") or 24),
        "total_duration_seconds": round(cursor, 3),
        "shot_count": len(shots),
        "shots": shots,
    }

def main() -> None:
    parser = argparse.ArgumentParser(description="Convert story.json to a Blender-friendly shot plan.")
    parser.add_argument("--story", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--narration-timing", type=Path, help="Optional narration_timing.json from generate_narration.py.")
    args = parser.parse_args()
    try:
        story = json.loads(args.story.read_text(encoding="utf-8"))
        timing = json.loads(args.narration_timing.read_text(encoding="utf-8")) if args.narration_timing else None
        plan = build_shot_plan(story, timing)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        raise SystemExit(f"Could not build shot plan: {exc}") from exc
    if plan["total_duration_seconds"] > 30:
        raise SystemExit("The Blender Shorts prototype supports shot plans up to 30 seconds.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + ".tmp")
    temporary.write_text(json.dumps(plan, ensure_ascii=False, indent=2, allow_nan=False) + chr(10), encoding="utf-8")
    temporary.replace(args.output)
    print(f"Shot plan saved: {args.output} ({plan['shot_count']} shots, {plan['total_duration_seconds']:.2f}s)")

if __name__ == "__main__":
    main()
