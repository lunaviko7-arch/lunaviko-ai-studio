#!/usr/bin/env python3
"""Persistent continuity, resumable jobs, hardware profiles and rights gates.

All records are local JSON. This module makes no network requests and never
silently upgrades a local workflow to a paid or hosted service.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
DEFAULT_STATE = {
    "schema_version": SCHEMA_VERSION,
    "series": {"series_id": "", "title": ""},
    "characters": {},
    "episodes": [],
    "continuity": {"events": [], "relationships": [], "open_threads": [], "locations": []},
}


def _atomic_json(path: str | Path, data: dict[str, Any]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        with open(temp_name, "r", encoding="utf-8") as handle:
            json.load(handle)
        os.replace(temp_name, target)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def load_project_state(path: str | Path) -> dict[str, Any]:
    target = Path(path)
    if not target.exists():
        return json.loads(json.dumps(DEFAULT_STATE))
    data = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Unsupported project-state schema.")
    for key, default in DEFAULT_STATE.items():
        data.setdefault(key, json.loads(json.dumps(default)))
    if not all(isinstance(data[k], dict) for k in ("series", "characters", "continuity")):
        raise ValueError("Project series, characters and continuity must be objects.")
    if not isinstance(data["episodes"], list):
        raise ValueError("episodes must be a list.")
    for key in ("events", "relationships", "open_threads", "locations"):
        if not isinstance(data["continuity"].get(key), list):
            raise ValueError(f"continuity.{key} must be a list.")
    return data


def save_project_state(path: str | Path, state: dict[str, Any]) -> None:
    if not isinstance(state, dict) or state.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Invalid project-state schema.")
    load_check = json.loads(json.dumps(state))
    for key in ("series", "characters", "continuity"):
        if not isinstance(load_check.get(key), dict):
            raise ValueError(f"{key} must be an object.")
    if not isinstance(load_check.get("episodes"), list):
        raise ValueError("episodes must be a list.")
    _atomic_json(path, load_check)


def remember_character(state: dict[str, Any], character_id: str, *,
                       name: str, appearance: str, outfit: str = "",
                       voice_profile: str = "", notes: str = "") -> dict[str, str]:
    if not isinstance(character_id, str) or not character_id.strip():
        raise ValueError("character_id is required.")
    fields = {"name": name, "appearance": appearance, "outfit": outfit,
              "voice_profile": voice_profile, "notes": notes}
    if any(not isinstance(v, str) for v in fields.values()) or not name.strip() or not appearance.strip():
        raise ValueError("Character name and appearance are required text.")
    record = {key: value.strip() for key, value in fields.items()}
    state.setdefault("characters", {})[character_id.strip()] = record
    return record


def record_episode(state: dict[str, Any], *, episode_id: str, title: str,
                   summary: str, canon_updates: dict[str, Any] | None = None) -> dict[str, Any]:
    if not all(isinstance(v, str) and v.strip() for v in (episode_id, title, summary)):
        raise ValueError("episode_id, title and summary are required.")
    episodes = state.setdefault("episodes", [])
    if any(item.get("episode_id") == episode_id for item in episodes):
        raise ValueError(f"Episode already exists: {episode_id}")
    record = {"episode_id": episode_id, "title": title.strip(),
              "summary": summary.strip(), "canon_updates": canon_updates or {}}
    episodes.append(record)
    return record


def continuity_brief(state: dict[str, Any], max_episodes: int = 5) -> dict[str, Any]:
    if isinstance(max_episodes, bool) or not isinstance(max_episodes, int) or max_episodes < 1:
        raise ValueError("max_episodes must be a positive integer.")
    continuity = state.get("continuity", {})
    return {
        "series": state.get("series", {}),
        "characters": state.get("characters", {}),
        "recent_episodes": state.get("episodes", [])[-max_episodes:],
        "events": continuity.get("events", []),
        "relationships": continuity.get("relationships", []),
        "open_threads": continuity.get("open_threads", []),
        "locations": continuity.get("locations", []),
    }


def update_job_checkpoint(path: str | Path, job_id: str, stage: str,
                          status: str, detail: str = "") -> dict[str, Any]:
    if not all(isinstance(v, str) and v.strip() for v in (job_id, stage)):
        raise ValueError("job_id and stage are required.")
    if status not in {"pending", "running", "completed", "failed", "skipped"}:
        raise ValueError("Unsupported stage status.")
    target = Path(path)
    data = {"schema_version": 1, "jobs": {}}
    if target.exists():
        data = json.loads(target.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not isinstance(data.get("jobs"), dict):
        raise ValueError("Invalid render checkpoint file.")
    job = data["jobs"].setdefault(job_id, {"stages": {}})
    job.setdefault("stages", {})[stage] = {"status": status, "detail": str(detail)[:500]}
    _atomic_json(target, data)
    return job


def resumable_stages(path: str | Path, job_id: str, stages: list[str]) -> list[str]:
    target = Path(path)
    if not target.exists():
        return list(stages)
    data = json.loads(target.read_text(encoding="utf-8"))
    job = data.get("jobs", {}).get(job_id, {})
    recorded = job.get("stages", {})
    return [stage for stage in stages if recorded.get(stage, {}).get("status") != "completed"]


def detect_hardware() -> dict[str, Any]:
    """Return conservative resource facts; optional psutil/nvidia-smi only."""
    profile: dict[str, Any] = {"cpu_count": os.cpu_count() or 1, "ram_gb": None,
                               "gpu": "unknown", "vram_gb": None, "recommended_quality": "preview"}
    try:
        import psutil
        profile["ram_gb"] = round(psutil.virtual_memory().total / (1024 ** 3), 1)
    except ImportError:
        # Linux/Colab fallback keeps auto quality from degrading solely because
        # the optional psutil package is not installed.
        try:
            meminfo = Path("/proc/meminfo").read_text(encoding="utf-8")
            match = re.search(r"^MemTotal:\\s+(\\d+)\\s+kB$", meminfo, re.MULTILINE)
            if match:
                profile["ram_gb"] = round(int(match.group(1)) / (1024 ** 2), 1)
        except (OSError, ValueError):
            pass
    nvidia = shutil.which("nvidia-smi")
    if nvidia:
        try:
            result = subprocess.run([nvidia, "--query-gpu=name,memory.total",
                                     "--format=csv,noheader,nounits"],
                                    capture_output=True, text=True, timeout=5, check=False)
            if result.returncode == 0 and result.stdout.strip():
                name, memory = result.stdout.strip().splitlines()[0].split(",", 1)
                profile["gpu"] = name.strip()
                profile["vram_gb"] = round(float(memory.strip()) / 1024, 1)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
    if profile["vram_gb"] is not None and profile["vram_gb"] >= 8 and (profile["ram_gb"] or 0) >= 12:
        profile["recommended_quality"] = "premium"
    return profile


def hardware_quality(profile: dict[str, Any], requested: str = "auto") -> str:
    if requested not in {"auto", "preview", "premium"}:
        raise ValueError("quality must be auto, preview or premium.")
    if requested != "auto":
        return requested
    return "premium" if profile.get("recommended_quality") == "premium" else "preview"


def audit_asset_rights(assets: list[dict[str, Any]]) -> dict[str, Any]:
    """Block unknown rights; this is a record completeness check, not legal advice."""
    issues = []
    attribution = []
    for index, asset in enumerate(assets):
        if not isinstance(asset, dict):
            issues.append({"index": index, "reason": "Asset entry must be an object."})
            continue
        required = ("name", "source", "license", "permitted_use")
        missing = [key for key in required if not isinstance(asset.get(key), str) or not asset[key].strip()]
        if missing:
            issues.append({"index": index, "name": asset.get("name", ""),
                           "reason": "Missing rights fields: " + ", ".join(missing)})
            continue
        if asset.get("commercial_use") is not True:
            issues.append({"index": index, "name": asset["name"],
                           "reason": "Commercial-use permission is not explicitly confirmed."})
        attribution_required = asset.get("attribution_required")
        if not isinstance(attribution_required, bool):
            issues.append({"index": index, "name": asset["name"],
                           "reason": "Attribution requirement must be explicitly true or false."})
        elif attribution_required:
            credit = asset.get("attribution_text")
            if not isinstance(credit, str) or not credit.strip():
                issues.append({"index": index, "name": asset["name"],
                               "reason": "Required attribution text is missing."})
            else:
                attribution.append(credit.strip())
    return {"status": "blocked" if issues else "review_ready",
            "publish_allowed": not issues, "issues": issues,
            "attributions": list(dict.fromkeys(attribution)),
            "notice": "Completeness check only; verify the original licence terms and permissions."}


def apply_continuity_to_story(story: dict[str, Any], state: dict[str, Any],
                              max_episodes: int = 5) -> dict[str, Any]:
    """Attach canon and prior-episode context to a story before art/render stages."""
    if not isinstance(story, dict) or not isinstance(story.get("scenes"), list):
        raise ValueError("story must contain a scenes list.")
    brief = continuity_brief(state, max_episodes=max_episodes)
    story["continuity_context"] = brief
    characters = brief.get("characters", {})
    character_notes = []
    for character_id, profile in characters.items():
        if isinstance(profile, dict):
            detail = ", ".join(str(profile.get(key, "")).strip()
                               for key in ("name", "appearance", "outfit", "voice_profile")
                               if str(profile.get(key, "")).strip())
            if detail:
                character_notes.append(f"{character_id}: {detail}")
    canon = []
    if character_notes:
        canon.append("Keep these established characters consistent: " + "; ".join(character_notes))
    if brief.get("open_threads"):
        canon.append("Respect these unresolved story threads: " + "; ".join(map(str, brief["open_threads"])))
    if brief.get("events"):
        canon.append("Previously established events: " + "; ".join(map(str, brief["events"])))
    if brief.get("relationships"):
        canon.append("Established relationships: " + "; ".join(map(str, brief["relationships"])))
    if brief.get("locations"):
        canon.append("Established locations: " + "; ".join(map(str, brief["locations"])))
    if brief.get("recent_episodes"):
        canon.append("Recent episode summaries: " + "; ".join(
            str(item.get("summary", "")) for item in brief["recent_episodes"] if isinstance(item, dict)
        ))
    # Keep continuity as structured metadata. Appending the full canon to every
    # image prompt crowds out scene composition in short-context image encoders.
    story["continuity_context"] = brief
    return story


def update_state_from_story(state: dict[str, Any], story: dict[str, Any], *,
                             episode_id: str, episode_title: str | None = None) -> dict[str, Any]:
    """Persist stable generated character and episode records without overwriting canon."""
    if not isinstance(story, dict):
        raise ValueError("story must be an object.")
    bible = story.get("character_bible", [])
    voices = story.get("character_voice_profiles", [])
    if isinstance(bible, str):
        bible = [bible]
    if not isinstance(bible, list):
        bible = []
    if not isinstance(voices, list):
        voices = []
    for index, appearance in enumerate(bible, start=1):
        if not isinstance(appearance, str) or not appearance.strip():
            continue
        voice = next((item for item in voices if isinstance(item, dict)
                      and item.get("speaker_id") in {f"character_{index}", f"character{index}"}), {})
        character_id = str(voice.get("speaker_id") or f"character_{index}")
        existing = state.setdefault("characters", {}).get(character_id)
        if isinstance(existing, dict):
            # Generated episode metadata must not erase established series canon.
            if not str(existing.get("appearance") or "").strip():
                existing["appearance"] = appearance.strip()
            if not str(existing.get("name") or "").strip():
                existing["name"] = str(voice.get("name") or character_id).strip()
            if voice and not str(existing.get("voice_profile") or "").strip():
                existing["voice_profile"] = json.dumps(voice, ensure_ascii=False)
        else:
            remember_character(
                state, character_id, name=str(voice.get("name") or character_id),
                appearance=appearance, outfit="",
                voice_profile=json.dumps(voice, ensure_ascii=False) if voice else "",
            )

    title = str(episode_title or story.get("title") or "Untitled episode").strip()
    summary = str(story.get("idea") or story.get("title") or "Story draft").strip()
    if not any(item.get("episode_id") == episode_id for item in state.get("episodes", [])):
        record_episode(state, episode_id=episode_id, title=title, summary=summary,
                       canon_updates={"character_ids": list(state.get("characters", {}).keys())})
    return state


def local_first_config(config: dict[str, Any]) -> dict[str, Any]:
    """Reject hosted providers unless the user explicitly opts in."""
    provider = config.get("provider", "local")
    allow_external = config.get("allow_external_services", False)
    if not isinstance(allow_external, bool):
        raise ValueError("allow_external_services must be boolean.")
    if provider != "local" and not allow_external:
        raise ValueError("External provider requires explicit allow_external_services=true.")
    return {"provider": provider, "network_required": provider != "local",
            "external_services_enabled": allow_external,
            "default_mode": "local" if provider == "local" else "external_opt_in"}
