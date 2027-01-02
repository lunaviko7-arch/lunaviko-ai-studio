"""Validation helpers for stable character identity across story episodes.

Character identity is deliberately separated from scene placement: coordinates may
change per shot, while IDs, display names, and appearance palette remain canonical.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

IDENTITY_FIELDS = ("id", "display_name", "body_color", "accent_color", "skin_color")
COLOR_FIELDS = ("body_color", "accent_color", "skin_color")


def _validate_color(value: Any, label: str) -> None:
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError(f"{label} must be an RGB list with exactly 3 channels.")
    for index, channel in enumerate(value):
        if isinstance(channel, bool) or not isinstance(channel, (int, float)):
            raise ValueError(f"{label}[{index}] must be a number.")
        if not math.isfinite(channel) or not 0 <= channel <= 1:
            raise ValueError(f"{label}[{index}] must be finite and between 0 and 1.")


def validate_character_registry(registry: Any) -> dict[str, dict[str, Any]]:
    """Validate registry structure and return profiles keyed by stable character ID."""
    if not isinstance(registry, dict):
        raise ValueError("Character registry root must be an object.")
    characters = {key: value for key, value in registry.items() if key != "version"}
    if not characters:
        raise ValueError("Character registry must contain at least one character.")
    seen_ids: set[str] = set()
    validated: dict[str, dict[str, Any]] = {}
    for slot, profile in characters.items():
        if not isinstance(profile, dict):
            raise ValueError(f"Character '{slot}' must be an object.")
        for field in IDENTITY_FIELDS:
            if field not in profile:
                raise ValueError(f"Character '{slot}' is missing identity field '{field}'.")
        character_id = profile["id"]
        display_name = profile["display_name"]
        if not isinstance(character_id, str) or not character_id.strip():
            raise ValueError(f"Character '{slot}' has an empty or invalid id.")
        if not isinstance(display_name, str) or not display_name.strip():
            raise ValueError(f"Character '{slot}' has an empty or invalid display_name.")
        if character_id in seen_ids:
            raise ValueError(f"Duplicate character id: {character_id}.")
        seen_ids.add(character_id)
        for field in COLOR_FIELDS:
            _validate_color(profile[field], f"Character '{slot}'.{field}")
        if "x" in profile:
            x = profile["x"]
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
                raise ValueError(f"Character '{slot}'.x must be a finite number.")
        validated[character_id] = profile
    return validated


def load_character_registry(path: str | Path) -> dict[str, dict[str, Any]]:
    """Load and validate a UTF-8 character registry JSON file."""
    try:
        registry = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not load character registry: {exc}") from exc
    return validate_character_registry(registry)


def identity_changes(
    canonical: dict[str, dict[str, Any]],
    candidate: dict[str, dict[str, Any]],
) -> list[str]:
    """Describe identity changes; placement-only fields such as x are ignored."""
    before = validate_character_registry(canonical)
    after = validate_character_registry(candidate)
    changes: list[str] = []
    for character_id in sorted(set(before) | set(after)):
        if character_id not in before:
            changes.append(f"New character identity: {character_id}")
            continue
        if character_id not in after:
            changes.append(f"Missing canonical character identity: {character_id}")
            continue
        for field in IDENTITY_FIELDS:
            if before[character_id][field] != after[character_id][field]:
                changes.append(f"{character_id}.{field} changed")
    return changes


def enforce_character_identity(
    canonical: dict[str, dict[str, Any]],
    candidate: dict[str, dict[str, Any]],
    *,
    approve_identity_changes: bool = False,
) -> list[str]:
    """Reject unapproved canon edits; return the reviewed change list when approved."""
    changes = identity_changes(canonical, candidate)
    if changes and not approve_identity_changes:
        raise ValueError("Unapproved character identity change(s): " + "; ".join(changes))
    return changes
