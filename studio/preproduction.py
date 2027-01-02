#!/usr/bin/env python3
"""Deterministic pre-production exports for LUNAVIKO anime projects.

Creates shot lists, storyboard panel metadata and an animatic timing manifest.
This module prepares production data; it does not draw storyboard images or render video.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from production_project import load_project, validate_project


def build_preproduction(project: dict[str, Any]) -> dict[str, Any]:
    """Build ordered shot, storyboard and cumulative animatic manifests."""
    validate_project(project)
    characters = {item["id"]: item for item in project.get("characters", [])}
    assets = {item["id"]: item for item in project.get("assets", [])}
    shot_rows: list[dict[str, Any]] = []
    panels: list[dict[str, Any]] = []
    timeline: list[dict[str, Any]] = []
    cursor = 0.0
    panel_number = 0

    for episode in project.get("episodes", []):
        episode_cursor = 0.0
        for scene_index, scene in enumerate(episode.get("scenes", []), start=1):
            for shot_index, shot in enumerate(scene.get("shots", []), start=1):
                duration = float(shot["duration_seconds"])
                character_ids = list(shot.get("character_ids", []))
                asset_ids = list(shot.get("asset_ids", []))
                speaker_ids = [
                    characters[cid].get("voice", {}).get("speaker_id")
                    for cid in character_ids
                    if characters[cid].get("voice", {}).get("speaker_id")
                ]
                audio_cues = list(shot.get("audio_cues", []))
                start = round(episode_cursor, 3)
                end = round(start + duration, 3)
                panel_number += 1
                row = {
                    "episode_id": episode["id"],
                    "episode_title": episode["title"],
                    "scene_id": scene["id"],
                    "scene_number": scene_index,
                    "shot_id": shot["id"],
                    "shot_number": shot_index,
                    "description": shot["description"],
                    "duration_seconds": duration,
                    "start_seconds": start,
                    "end_seconds": end,
                    "character_ids": character_ids,
                    "speaker_ids": speaker_ids,
                    "asset_ids": asset_ids,
                    "camera": shot.get("camera", ""),
                    "audio_cues": audio_cues,
                }
                shot_rows.append(row)
                panels.append({
                    "panel_number": panel_number,
                    "episode_id": episode["id"],
                    "scene_id": scene["id"],
                    "shot_id": shot["id"],
                    "description": shot["description"],
                    "camera": shot.get("camera", ""),
                    "character_ids": character_ids,
                    "asset_ids": asset_ids,
                    "duration_seconds": duration,
                    "image_status": "not_created",
                })
                timeline.append({
                    "episode_id": episode["id"],
                    "scene_id": scene["id"],
                    "shot_id": shot["id"],
                    "start_seconds": start,
                    "end_seconds": end,
                    "duration_seconds": duration,
                    "dialogue_speakers": speaker_ids,
                    "audio_cues": audio_cues,
                    "transition_out": shot.get("transition_out", "cut"),
                })
                episode_cursor = end
                cursor += duration

    return {
        "schema_version": 1,
        "series_title": project["series"]["title"],
        "shot_list": shot_rows,
        "storyboard": {"panel_count": len(panels), "panels": panels},
        "animatic": {
            "duration_seconds": round(cursor, 3),
            "timing_basis": "shot durations; no rendered frames or audio",
            "shots": timeline,
        },
    }


def export_preproduction(data: dict[str, Any], output_dir: str | Path) -> list[Path]:
    """Write JSON manifests and a spreadsheet-friendly shot-list CSV."""
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name, payload in (
        ("shot_list.json", data["shot_list"]),
        ("storyboard_panels.json", data["storyboard"]),
        ("animatic_timeline.json", data["animatic"]),
    ):
        path = destination / name
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        temporary.replace(path)
        written.append(path)

    csv_path = destination / "shot_list.csv"
    columns = [
        "episode_id", "episode_title", "scene_id", "scene_number", "shot_id",
        "shot_number", "description", "duration_seconds", "start_seconds",
        "end_seconds", "character_ids", "speaker_ids", "asset_ids", "camera", "audio_cues",
    ]
    temporary_csv = csv_path.with_suffix(".csv.tmp")
    with temporary_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in data["shot_list"]:
            writer.writerow({
                **row,
                "character_ids": ";".join(row["character_ids"]),
                "speaker_ids": ";".join(row["speaker_ids"]),
                "asset_ids": ";".join(row["asset_ids"]),
                "audio_cues": ";".join(row["audio_cues"]),
            })
    temporary_csv.replace(csv_path)
    written.append(csv_path)
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description="Export LUNAVIKO anime pre-production manifests.")
    parser.add_argument("project", help="Path to anime_production_project.json")
    parser.add_argument("--output-dir", default="preproduction", help="Directory for generated manifests")
    args = parser.parse_args()
    project, _ = load_project(args.project)
    data = build_preproduction(project)
    paths = export_preproduction(data, args.output_dir)
    print(json.dumps({
        "valid": True,
        "shots": len(data["shot_list"]),
        "storyboard_panels": data["storyboard"]["panel_count"],
        "animatic_duration_seconds": data["animatic"]["duration_seconds"],
        "files": [str(path) for path in paths],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
