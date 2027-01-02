"""Read-only capability registry for optional creative tool integrations.

This module deliberately does not install packages, download repositories, or
launch third-party processes. It lets the studio report integration readiness
without changing the default Blender/FFmpeg pipeline.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "creative_integrations.json"


def load_integrations(path: Path = MANIFEST) -> dict:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Cannot load creative integration manifest: {exc}") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("integrations"), dict):
        raise RuntimeError("Creative integration manifest must contain an integrations object.")
    for name, item in payload["integrations"].items():
        if not isinstance(name, str) or not isinstance(item, dict):
            raise RuntimeError("Every creative integration must have a name and object configuration.")
        for required in ("repository", "role", "enabled_by_default", "status", "execution"):
            if required not in item:
                raise RuntimeError(f"Creative integration {name!r} is missing {required!r}.")
        if item["enabled_by_default"] is not False:
            raise RuntimeError(f"Optional integration {name!r} must remain disabled by default.")
    return payload


def integration_status() -> dict:
    """Return declared integration stages; never imply scaffold means installed."""
    payload = load_integrations()
    return {
        "default_pipeline": payload.get("default_pipeline", "blender_3d"),
        "integrations": {
            name: {
                "status": item["status"],
                "enabled_by_default": item["enabled_by_default"],
                "role": item["role"],
                "repository": item["repository"],
            }
            for name, item in payload["integrations"].items()
        },
    }


if __name__ == "__main__":
    print(json.dumps(integration_status(), indent=2, ensure_ascii=False))
