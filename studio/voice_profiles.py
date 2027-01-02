"""Character-aware synthetic voice selection and delivery controls.

Profiles describe fictional character performance, not real people's health.
No voice cloning or real-person impersonation is performed.
"""
from __future__ import annotations

from typing import Any

EDGE_VOICES = {
    ("child", "female"): "en-US-AnaNeural",
    ("child", "male"): "en-US-ChristopherNeural",
    ("child", "neutral"): "en-US-AnaNeural",
    ("teen", "female"): "en-US-JennyNeural",
    ("teen", "male"): "en-US-DavisNeural",
    ("teen", "neutral"): "en-US-JennyNeural",
    ("adult", "female"): "en-US-AriaNeural",
    ("adult", "male"): "en-US-GuyNeural",
    ("adult", "neutral"): "en-US-JennyNeural",
    ("older_adult", "female"): "en-US-MichelleNeural",
    ("older_adult", "male"): "en-US-RogerNeural",
    ("older_adult", "neutral"): "en-US-MichelleNeural",
}
AGE_GROUPS = {"child", "teen", "adult", "older_adult"}
GENDERS = {"female", "male", "neutral"}
CONDITIONS = {"natural", "tired", "hoarse", "breathy", "whispering", "strained"}
QUALITIES = {"warm", "bright", "soft", "deep", "raspy", "clear", "airy", "neutral"}


def _clean(value: Any, allowed: set[str], default: str) -> str:
    candidate = str(value or default).strip().lower().replace("-", "_")
    return candidate if candidate in allowed else default


def index_voice_profiles(story: dict) -> dict[str, dict]:
    """Return validated character voice profiles keyed by speaker_id."""
    raw = story.get("character_voice_profiles", [])
    if not isinstance(raw, list):
        return {}
    profiles = {}
    for item in raw:
        if not isinstance(item, dict):
            continue
        speaker_id = str(item.get("speaker_id") or "").strip()[:80]
        if not speaker_id:
            continue
        profile = {
            "speaker_id": speaker_id,
            "age_group": _clean(item.get("age_group"), AGE_GROUPS, "adult"),
            "voice_gender": _clean(item.get("voice_gender"), GENDERS, "neutral"),
            "vocal_quality": _clean(item.get("vocal_quality"), QUALITIES, "neutral"),
            "vocal_condition": _clean(item.get("vocal_condition"), CONDITIONS, "natural"),
            "energy": _clean(item.get("energy"), {"low", "medium", "high"}, "medium"),
            "edge_voice": str(item.get("edge_voice") or "").strip()[:80],
        }
        profiles[speaker_id] = profile
    return profiles


def profile_for_scene(scene: dict, profiles: dict[str, dict]) -> dict | None:
    speaker_id = str(scene.get("speaker_id") or "").strip()
    return profiles.get(speaker_id)


def edge_voice_for_profile(profile: dict | None, fallback: str) -> str:
    if not profile:
        return fallback
    explicit = profile.get("edge_voice")
    if explicit in set(EDGE_VOICES.values()):
        return explicit
    key = (profile.get("age_group", "adult"), profile.get("voice_gender", "neutral"))
    return EDGE_VOICES.get(key, fallback)


def delivery_for_profile(profile: dict | None) -> tuple[int, int]:
    """Return bounded eSpeak pitch and words-per-minute controls."""
    if not profile:
        return 50, 155
    pitch = {"child": 66, "teen": 58, "adult": 50, "older_adult": 45}.get(
        profile.get("age_group"), 50
    )
    if profile.get("vocal_quality") in {"deep", "raspy"}:
        pitch -= 5
    elif profile.get("vocal_quality") in {"bright", "airy"}:
        pitch += 4
    speed = {"low": 138, "medium": 155, "high": 172}.get(profile.get("energy"), 155)
    if profile.get("vocal_condition") in {"tired", "breathy", "strained"}:
        speed -= 12
    elif profile.get("vocal_condition") == "whispering":
        speed -= 18
    elif profile.get("vocal_condition") == "hoarse":
        speed -= 8
    return max(25, min(80, pitch)), max(90, min(220, speed))


def edge_delivery_for_profile(profile: dict | None) -> tuple[str, str]:
    """Return Edge TTS rate and pitch strings for a fictional performance."""
    if not profile:
        return "+0%", "+0Hz"
    rate = {"low": "-10%", "medium": "+0%", "high": "+8%"}.get(profile.get("energy"), "+0%")
    condition = profile.get("vocal_condition")
    if condition in {"tired", "breathy", "strained"}:
        rate = "-8%"
    elif condition == "whispering":
        rate = "-12%"
    elif condition == "hoarse":
        rate = "-6%"
    pitch = {"child": "+18Hz", "teen": "+8Hz", "adult": "+0Hz", "older_adult": "-8Hz"}.get(
        profile.get("age_group"), "+0Hz"
    )
    if profile.get("vocal_quality") in {"deep", "raspy"}:
        pitch = "-8Hz"
    elif profile.get("vocal_quality") in {"bright", "airy"}:
        pitch = "+8Hz"
    return rate, pitch
