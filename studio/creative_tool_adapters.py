#!/usr/bin/env python3
"""Optional adapters for LUNAVIKO's five creative-tool integrations.

These adapters never install dependencies or invoke a shell. Each external
runtime is called only through an explicit CLI action; the default Blender
pipeline remains independent from all optional tools.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any


class CreativeToolError(RuntimeError):
    """An optional creative tool is missing or returned an invalid result."""


def _command(name: str) -> str:
    executable = shutil.which(name)
    if not executable:
        raise CreativeToolError(
            f"{name!r} is not installed or is not available on PATH. "
            "Install it separately; LUNAVIKO does not auto-install optional tools."
        )
    return executable


def _run(command: list[str], *, timeout: int) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            command, check=True, capture_output=True, text=True,
            timeout=timeout, shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise CreativeToolError(
            f"Optional tool timed out after {timeout} seconds: {command[0]}"
        ) from exc
    except subprocess.CalledProcessError as exc:
        details = (exc.stderr or exc.stdout or "").strip()
        raise CreativeToolError(
            f"Optional tool failed ({exc.returncode}): {details[-2000:]}"
        ) from exc
    except OSError as exc:
        raise CreativeToolError(f"Could not launch {command[0]}: {exc}") from exc


def detect_toolchain() -> dict[str, Any]:
    """Report availability without installing packages or contacting the network."""
    commands = ("rea-video", "earshot", "node", "npx", "ffmpeg", "ffprobe")
    found = {name: shutil.which(name) is not None for name in commands}
    node_version = None
    node = shutil.which("node")
    if node:
        try:
            result = subprocess.run(
                [node, "--version"], capture_output=True, text=True,
                timeout=5, check=True, shell=False,
            )
            node_version = result.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            node_version = "unknown"
    gsap_runtime = "available through HyperFrames" if found["npx"] else "requires HyperFrames runtime"
    return {
        "default_pipeline": "blender_3d",
        "tools": {
            "rea_video": {"available": found["rea-video"], "command": "rea-video"},
            "video_shotcraft": {
                "available": False,
                "mode": "local recipe-library bridge",
                "note": "Pass the path to a Video Shotcraft checkout when searching recipes.",
            },
            "hyperframes": {
                "available": found["node"] and found["npx"] and found["ffmpeg"] and found["ffprobe"],
                "node_version": node_version,
                "command": "npx hyperframes (pinned by render_hyperframes.py)",
            },
            "gsap": {"available": found["npx"], "mode": gsap_runtime},
            "earshot": {"available": found["earshot"], "command": "earshot"},
        },
        "auto_install": False,
        "enabled_by_default": False,
    }


def decompose_reference_video(
    video: Path, output_dir: Path, *, timeout: int = 1800
) -> Path:
    """Run REA Video's deterministic breakdown; never enables a paid VLM."""
    source = Path(video).expanduser().resolve()
    if not source.is_file() or source.stat().st_size == 0:
        raise FileNotFoundError(f"Reference video is missing or empty: {source}")
    destination = Path(output_dir).expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)
    if any(destination.iterdir()):
        raise CreativeToolError(
            f"Output directory is not empty; choose a fresh folder: {destination}"
        )
    command = [
        _command("rea-video"), "decompose", str(source), "-o", str(destination),
        "--lang", "en", "--no-asr", "--no-moments", "--no-packaging",
    ]
    _run(command, timeout=timeout)
    report = destination / "breakdown.json"
    if not report.is_file() or report.stat().st_size == 0:
        raise CreativeToolError(
            "REA Video finished without breakdown.json; inspect its output directory."
        )
    return report


def generate_earshot_sfx(
    prompt: str, output_file: Path, *, duration_seconds: float | None = None,
    timeout: int = 300,
) -> Path:
    """Generate one procedural SFX file with Earshot's model-free make command."""
    prompt = str(prompt).strip()
    if not prompt:
        raise ValueError("SFX prompt cannot be empty.")
    if duration_seconds is not None:
        if isinstance(duration_seconds, bool) or not isinstance(duration_seconds, (int, float)):
            raise ValueError("duration_seconds must be a number.")
        if not 0.1 <= float(duration_seconds) <= 30:
            raise ValueError("duration_seconds must be between 0.1 and 30 seconds.")
    target = Path(output_file).expanduser().resolve()
    if target.suffix.lower() not in {".wav", ".flac", ".ogg", ".mp3", ".m4a", ".webm"}:
        raise ValueError("Earshot output must use wav, flac, ogg, mp3, m4a or webm.")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise CreativeToolError(f"Refusing to overwrite an existing sound file: {target}")
    temporary = target.with_name(f"{target.stem}.lunaviko-tmp{target.suffix}")
    command = [_command("earshot"), "make", prompt, "-o", str(temporary)]
    if duration_seconds is not None:
        command.extend(["--dur", f"{float(duration_seconds):g}"])
    try:
        _run(command, timeout=timeout)
        generated = temporary
        if not generated.is_file():
            # Earshot uses numbered filenames for multi-variation requests.
            numbered = temporary.with_name(f"{temporary.stem}_1{temporary.suffix}")
            if numbered.is_file():
                generated = numbered
            else:
                raise CreativeToolError("Earshot returned without creating the requested audio file.")
        generated.replace(target)
        return target
    finally:
        temporary.unlink(missing_ok=True)
        temporary.with_name(f"{temporary.stem}_1{temporary.suffix}").unlink(missing_ok=True)


def list_video_shotcraft_recipes(
    repository_root: Path, *, query: str = "", limit: int = 20
) -> list[dict[str, str]]:
    """Search Shotcraft's local Markdown recipe cards without executing its code."""
    root = Path(repository_root).expanduser().resolve()
    shots_dir = root / "references" / "shots"
    if not shots_dir.is_dir():
        raise FileNotFoundError(
            f"Video Shotcraft recipe folder not found: {shots_dir}. "
            "Pass the root of a local video-shotcraft checkout."
        )
    if not 1 <= limit <= 100:
        raise ValueError("limit must be from 1 to 100.")
    terms = [part.casefold() for part in re.findall(r"[\w-]+", query) if part]
    results: list[dict[str, str]] = []
    for card in sorted(shots_dir.rglob("*.md")):
        try:
            content = card.read_text(encoding="utf-8")
        except OSError:
            continue
        lines = [line.strip() for line in content.splitlines() if line.strip()]
        title = next((line.lstrip("# ").strip() for line in lines if line.startswith("#")), card.stem)
        excerpt = next(
            (line for line in lines if not line.startswith("#") and not line.startswith("---")),
            "",
        )
        relative = card.relative_to(shots_dir).as_posix()
        haystack = f"{relative} {title} {excerpt}".casefold()
        score = sum(term in haystack for term in terms)
        if terms and score == 0:
            continue
        results.append({
            "id": str(Path(relative).with_suffix("")).replace("\\", "/"),
            "category": card.parent.name,
            "title": title[:120],
            "summary": excerpt[:240],
            "source_file": str(card),
            "match_score": str(score),
        })
    results.sort(key=lambda item: (-int(item["match_score"]), item["category"], item["title"]))
    return results[:limit]


def export_shotcraft_handoff(
    story: dict[str, Any], repository_root: Path, output_file: Path
) -> Path:
    """Write scene context and recipe references for a human/agent to adapt."""
    if not isinstance(story, dict) or not isinstance(story.get("scenes"), list):
        raise ValueError("Story must be an object with a scenes list.")
    recipes = list_video_shotcraft_recipes(repository_root, limit=100)
    if not recipes:
        raise CreativeToolError("The Video Shotcraft checkout contains no recipe cards.")
    handoff = {
        "schema_version": 1,
        "purpose": "Adapt motion-design ideas to original Roblox-inspired story scenes.",
        "source_repository": "https://github.com/Vincentwei1021/video-shotcraft",
        "source_recipes": recipes,
        "story_title": str(story.get("title") or "LUNAVIKO Story"),
        "scenes": [
            {
                "scene_index": index,
                "caption": str(scene.get("caption") or scene.get("narration") or ""),
                "visual_prompt": str(scene.get("visual_prompt") or ""),
                "camera_direction": str(scene.get("camera_direction") or ""),
                "adaptation_note": (
                    "Use as visual inspiration only; preserve the story's original "
                    "characters, staging and Blender camera path."
                ),
            }
            for index, scene in enumerate(story["scenes"], start=1)
            if isinstance(scene, dict)
        ],
        "execution_policy": "Recipe Markdown is read-only; third-party demo code is never executed.",
    }
    destination = Path(output_file).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    temporary.write_text(
        json.dumps(handoff, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(destination)
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description="Optional LUNAVIKO creative-tool adapters.")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("status", help="Check optional tool availability without installing anything.")
    rea = sub.add_parser("rea-video", help="Analyse a permitted reference video.")
    rea.add_argument("--video", required=True, type=Path)
    rea.add_argument("--out", required=True, type=Path)
    sfx = sub.add_parser("earshot", help="Generate a procedural sound effect.")
    sfx.add_argument("--prompt", required=True)
    sfx.add_argument("--out", required=True, type=Path)
    sfx.add_argument("--duration", type=float)
    shotcraft = sub.add_parser("shotcraft-search", help="Search a local Video Shotcraft recipe checkout.")
    shotcraft.add_argument("--repo", required=True, type=Path)
    shotcraft.add_argument("--query", default="")
    shotcraft.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    try:
        if args.action == "status":
            print(json.dumps(detect_toolchain(), indent=2))
        elif args.action == "rea-video":
            print(f"REA Video breakdown: {decompose_reference_video(args.video, args.out)}")
        elif args.action == "earshot":
            print(f"Earshot sound effect: {generate_earshot_sfx(args.prompt, args.out, duration_seconds=args.duration)}")
        elif args.action == "shotcraft-search":
            print(json.dumps(list_video_shotcraft_recipes(args.repo, query=args.query, limit=args.limit), indent=2))
    except (CreativeToolError, FileNotFoundError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
