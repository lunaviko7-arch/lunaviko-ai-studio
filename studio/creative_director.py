"""Deterministic Creative Director foundations for LUNAVIKO Shorts.

Offline-first helpers for motion curves, scene-aware media ranking, frame-accurate
audio cues, procedural original SFX, creative review, and editable timeline export.
External media discovery is opt-in and never downloads assets automatically.
"""
from __future__ import annotations

import json
import math
import struct
import urllib.parse
import urllib.request
import wave
from pathlib import Path
from typing import Any, Iterable

OTIO_SCHEMA = "https://raw.githubusercontent.com/AcademySoftwareFoundation/OpenTimelineIO/main/src/py-opentimelineio/schemadef/schema/otio_json_schema.json"


def ease_value(progress: float, curve: str = "smoothstep") -> float:
    """Return a bounded deterministic easing value for normalized progress."""
    if isinstance(progress, bool) or not isinstance(progress, (int, float)) or not math.isfinite(progress):
        raise ValueError("progress must be a finite number")
    t = min(1.0, max(0.0, float(progress)))
    if curve == "linear":
        return t
    if curve == "smoothstep":
        return t * t * (3.0 - 2.0 * t)
    if curve == "ease_in_out_cubic":
        return 4.0 * t**3 if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0
    if curve == "ease_out_cubic":
        return 1.0 - (1.0 - t) ** 3
    raise ValueError(f"Unsupported easing curve: {curve}")


def motion_profile(action: str, duration_frames: int, fps: int = 24) -> dict[str, Any]:
    """Describe a stylized, deterministic motion arc; not a physics simulation."""
    if action not in {"idle", "walk", "run", "react", "point", "celebrate", "wave"}:
        raise ValueError(f"Unsupported motion action: {action}")
    if isinstance(duration_frames, bool) or duration_frames < 2:
        raise ValueError("duration_frames must be at least 2")
    if isinstance(fps, bool) or fps <= 0:
        raise ValueError("fps must be positive")
    anticipation = {"idle": 0.0, "walk": 0.08, "run": 0.12, "react": 0.18,
                    "point": 0.1, "celebrate": 0.16, "wave": 0.08}[action]
    follow_through = {"idle": 0.0, "walk": 0.12, "run": 0.18, "react": 0.2,
                      "point": 0.1, "celebrate": 0.22, "wave": 0.12}[action]
    return {
        "action": action, "duration_frames": int(duration_frames), "fps": int(fps),
        "duration_seconds": round(duration_frames / fps, 6),
        "anticipation_fraction": anticipation, "follow_through_fraction": follow_through,
        "interpolation": "smoothstep", "deterministic": True,
    }


def rank_media_candidates(scene: dict[str, Any], candidates: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rank supplied candidate metadata; does not fetch or download media."""
    terms = [set(str(scene.get(k, "")).lower().replace("-", " ").split())
              for k in ("caption", "visual_prompt", "description")]
    scene_terms = set().union(*terms)
    ranked = []
    for candidate in candidates:
        if not isinstance(candidate, dict) or not isinstance(candidate.get("id"), str):
            continue
        tags = set(str(x).lower() for x in candidate.get("tags", []))
        title_words = set(str(candidate.get("title", "")).lower().replace("-", " ").split())
        relevance = len(scene_terms & (tags | title_words))
        quality = max(0.0, min(1.0, float(candidate.get("quality", 0.5))))
        resolution = max(0.0, min(1.0, float(candidate.get("resolution_score", 0.5))))
        licensed = bool(candidate.get("license") and candidate.get("source_url"))
        score = relevance * 2.0 + quality + resolution + (1.5 if licensed else -3.0)
        ranked.append({**candidate, "score": round(score, 4),
                       "rights_review_required": not bool(candidate.get("rights_verified")),
                       "approved_for_use": bool(candidate.get("rights_verified") and licensed)})
    return sorted(ranked, key=lambda item: (-item["score"], item["id"]))


def search_openverse(query: str, *, page_size: int = 10, timeout: int = 10) -> list[dict[str, Any]]:
    """Search Openverse metadata only. Results remain unapproved candidates."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must not be empty")
    if isinstance(page_size, bool) or not 1 <= page_size <= 20:
        raise ValueError("page_size must be between 1 and 20")
    params = urllib.parse.urlencode({"q": query.strip(), "page_size": page_size,
                                     "license_type": "all"})
    request = urllib.request.Request(
        "https://api.openverse.org/v1/audio/?" + params,
        headers={"User-Agent": "LUNAVIKO-AI-Studio/1.0"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    results = []
    for item in payload.get("results", []):
        results.append({
            "id": str(item.get("id", "")), "title": str(item.get("title", "")),
            "creator": str(item.get("creator", "")), "source_url": str(item.get("foreign_landing_url", "")),
            "media_url": str(item.get("url", "")), "license": str(item.get("license", "")),
            "license_version": str(item.get("license_version", "")),
            "attribution": str(item.get("attribution", "")),
            "rights_verified": False, "approved_for_use": False,
        })
    return results


def frame_to_seconds(frame: int, fps: int) -> float:
    if isinstance(frame, bool) or not isinstance(frame, int) or frame < 0:
        raise ValueError("frame must be a non-negative integer")
    if isinstance(fps, bool) or not isinstance(fps, int) or fps <= 0:
        raise ValueError("fps must be a positive integer")
    return round(frame / fps, 9)


def build_audio_timeline(events: list[dict[str, Any]], fps: int) -> dict[str, Any]:
    """Convert animation frame cues to a stable, editable seconds-based event list."""
    if not isinstance(events, list):
        raise ValueError("events must be a list")
    frame_to_seconds(0, fps)  # Validate the frame rate even when there are no cues.
    mapped = []
    for index, event in enumerate(events):
        if not isinstance(event, dict):
            raise ValueError(f"events[{index}] must be an object")
        frame = event.get("frame")
        duration_frames = event.get("duration_frames", 1)
        if isinstance(duration_frames, bool) or not isinstance(duration_frames, int) or duration_frames <= 0:
            raise ValueError(f"events[{index}].duration_frames must be a positive integer")
        if not isinstance(event.get("asset"), str) or not event["asset"].strip():
            raise ValueError(f"events[{index}].asset is required")
        gain_db = event.get("gain_db", 0.0)
        if isinstance(gain_db, bool) or not isinstance(gain_db, (int, float)) or not math.isfinite(gain_db):
            raise ValueError(f"events[{index}].gain_db must be a finite number")
        mapped.append({
            "id": str(event.get("id") or f"cue_{index + 1:03d}"),
            "frame": frame, "start_seconds": frame_to_seconds(frame, fps),
            "duration_frames": duration_frames,
            "duration_seconds": frame_to_seconds(duration_frames, fps),
            "asset": event["asset"], "kind": str(event.get("kind") or "foley"),
            "gain_db": float(gain_db),
            "source": str(event.get("source") or "creator"),
            "license": event.get("license"),
            "attribution": event.get("attribution"),
        })
    mapped.sort(key=lambda item: (item["frame"], item["id"]))
    return {"schema_version": 1, "fps": fps, "events": mapped}


def generate_tone_sfx(path: str | Path, *, kind: str = "ui_tone", duration: float = 0.25,
                      sample_rate: int = 44100) -> Path:
    """Create a simple original WAV effect; deliberately not a sample imitation."""
    presets = {"ui_tone": (660.0, 880.0), "soft_whoosh": (180.0, 420.0),
               "footstep": (95.0, 65.0), "stylized_impact": (120.0, 45.0),
               "magic_chime": (880.0, 1320.0)}
    if kind not in presets:
        raise ValueError(f"Unsupported procedural SFX kind: {kind}")
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or not 0.03 <= duration <= 3.0:
        raise ValueError("duration must be finite and between 0.03 and 3 seconds")
    if isinstance(sample_rate, bool) or not isinstance(sample_rate, int) or not 8000 <= sample_rate <= 96000:
        raise ValueError("sample_rate must be an integer between 8000 and 96000")
    start, end = presets[kind]
    count = int(duration * sample_rate)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(target), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        frames = bytearray()
        for i in range(count):
            t = i / max(1, count - 1)
            envelope = min(1.0, t * 18.0) * max(0.0, 1.0 - t) ** 1.7
            frequency = start + (end - start) * t
            sample = int(32767 * 0.28 * envelope * math.sin(2 * math.pi * frequency * i / sample_rate))
            frames.extend(struct.pack("<h", sample))
        wav.writeframes(frames)
    return target


def build_editable_timeline(project: dict[str, Any], output: str | Path) -> Path:
    """Write an OTIO-shaped JSON timeline with separate editable media tracks."""
    fps = project.get("fps", 24)
    if isinstance(fps, bool) or not isinstance(fps, int) or fps <= 0:
        raise ValueError("project fps must be a positive integer")
    duration = project.get("duration_seconds")
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
        raise ValueError("project duration_seconds must be positive")
    tracks = []
    for name, kind in (("picture", "Video"), ("dialogue", "Audio"), ("music", "Audio"),
                       ("ambience", "Audio"), ("foley", "Audio"), ("captions", "Text"),
                       ("effects", "Video")):
        clips = []
        for index, item in enumerate(project.get(name, [])):
            if not isinstance(item, dict) or not isinstance(item.get("path"), str):
                raise ValueError(f"{name}[{index}] requires a media path")
            start = float(item.get("start_seconds", 0))
            length = float(item.get("duration_seconds", duration))
            if not math.isfinite(start) or not math.isfinite(length) or start < 0 or length <= 0:
                raise ValueError(f"{name}[{index}] has invalid timing")
            clips.append({
                "OTIO_SCHEMA": "Clip.2", "name": str(item.get("name") or Path(item["path"]).name),
                "source_range": {"OTIO_SCHEMA": "TimeRange.1",
                                 "start_time": {"OTIO_SCHEMA": "RationalTime.1", "value": start * fps, "rate": fps},
                                 "duration": {"OTIO_SCHEMA": "RationalTime.1", "value": length * fps, "rate": fps}},
                "media_reference": {"OTIO_SCHEMA": "ExternalReference.1",
                                    "target_url": item["path"],
                                    "available_range": None, "metadata": {"LUNAVIKO": item.get("metadata", {})}},
                "effects": [], "markers": [], "metadata": {},
            })
        tracks.append({"OTIO_SCHEMA": "Track.1", "name": name, "kind": kind,
                       "children": clips, "metadata": {}})
    timeline = {
        "OTIO_SCHEMA": "Timeline.1", "name": str(project.get("name") or "LUNAVIKO Editable Project"),
        "global_start_time": {"OTIO_SCHEMA": "RationalTime.1", "value": 0, "rate": fps},
        "tracks": {"OTIO_SCHEMA": "Stack.1", "name": "Tracks", "children": tracks, "metadata": {}},
        "metadata": {"LUNAVIKO": {"fps": fps, "duration_seconds": duration,
                                    "note": "Media paths are references; verify them in the target editor."}},
    }
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(timeline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target


def creative_review(shot_plan: dict[str, Any], *, audio_events: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Provide explainable structural and editorial recommendations, not an AI taste verdict."""
    shots = shot_plan.get("shots", []) if isinstance(shot_plan, dict) else []
    issues = []
    if not shots:
        issues.append({"severity": "error", "check": "shots", "message": "No shots are available for review."})
    else:
        cameras = [str(shot.get("camera", {}).get("id", "unknown")) for shot in shots]
        repeated = sum(1 for a, b in zip(cameras, cameras[1:]) if a == b)
        if len(cameras) > 1 and repeated:
            issues.append({"severity": "suggestion", "check": "shot_variety",
                           "message": f"{repeated} adjacent shot transition(s) repeat the same camera preset."})
        for index, shot in enumerate(shots):
            if not shot.get("caption"):
                issues.append({"severity": "warning", "check": "caption", "shot": index,
                               "message": "Shot has no caption or narration text."})
            if shot.get("motion_preset") in (None, "", "idle") and shot.get("action_beat"):
                issues.append({"severity": "suggestion", "check": "motion",
                               "shot": index, "message": "Action beat uses a low-energy motion preset."})
    if audio_events is not None and not audio_events:
        issues.append({"severity": "warning", "check": "audio_coverage",
                       "message": "No audio cues are mapped; confirm silence is intentional."})
    errors = sum(issue["severity"] == "error" for issue in issues)
    return {"schema_version": 1, "status": "needs_review" if issues else "passed",
            "automated_publish_approval": False, "shot_count": len(shots),
            "issues": issues, "summary": {"errors": errors, "recommendations": len(issues)}}
