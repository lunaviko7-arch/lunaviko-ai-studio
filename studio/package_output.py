#!/usr/bin/env python3
"""Bundle the finished video and all referenced review assets into one ZIP file."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import zipfile

import imageio_ffmpeg
from pathlib import Path
from production_services import audit_asset_rights
from creative_director import build_editable_timeline
from advanced_media import inspect_media

ROOT = Path(__file__).resolve().parent


def build_media_report(video: Path, output_dir: Path, story_path: Path | None = None,
                       check_story_resolution: bool = True) -> dict:
    """Record objective media checks, including expected format and timeline."""
    report = {
        "video": {"path": video.name, "exists": video.is_file(),
                  "size_bytes": video.stat().st_size if video.is_file() else 0},
        "probe": {"status": "not_run"},
        "decode": {"status": "not_run"},
        "assets": {},
        "expectations": {"status": "not_checked"},
        "warnings": [],
    }
    expected_resolution = None
    expected_duration = None
    referenced_assets: list[str] = []
    if story_path is not None and not story_path.is_file():
        referenced_assets.append("story.json (missing or unreadable)")
    if story_path is not None and story_path.is_file():
        try:
            story_data = json.loads(story_path.read_text(encoding="utf-8"))
            if isinstance(story_data, dict) and isinstance(story_data.get("scenes"), list):
                for scene in story_data["scenes"]:
                    if isinstance(scene, dict):
                        for key in ("image", "animation"):
                            value = scene.get(key)
                            if isinstance(value, str) and value.strip():
                                referenced_assets.append(value.strip())
            resolution = story_data.get("resolution") if isinstance(story_data, dict) else None
            if (check_story_resolution and isinstance(resolution, list) and len(resolution) == 2
                    and all(isinstance(value, int) and not isinstance(value, bool) and value > 0
                            for value in resolution)):
                expected_resolution = resolution
            timing_path = output_dir / "narration_timing.json"
            if timing_path.is_file():
                timing_data = json.loads(timing_path.read_text(encoding="utf-8"))
                durations = timing_data.get("scene_durations") if isinstance(timing_data, dict) else None
                if isinstance(durations, list) and durations and all(
                    isinstance(value, (int, float)) and not isinstance(value, bool)
                    and value > 0 for value in durations
                ):
                    expected_duration = round(sum(durations), 3)
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            report["warnings"].append("Could not read story or narration timing expectations.")

    if not video.is_file() or video.stat().st_size == 0:
        report["probe"]["status"] = "failed"
        report["warnings"].append("Finished video is missing or empty.")
    else:
        try:
            result = subprocess.run(
                [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-i", str(video)],
                capture_output=True, text=True, timeout=30, check=False,
            )
            details = result.stderr or result.stdout
            duration_match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", details)
            video_match = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", details)
            has_audio = re.search(r"Audio:", details) is not None
            if duration_match and video_match:
                hours, minutes, seconds = duration_match.groups()
                report["probe"] = {
                    "status": "passed",
                    "duration_seconds": round(int(hours) * 3600 + int(minutes) * 60 + float(seconds), 3),
                    "width": int(video_match.group(1)),
                    "height": int(video_match.group(2)),
                    "has_audio": has_audio,
                }
                # Metadata alone does not prove that the entire file decodes.
                decode_result = subprocess.run(
                    [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", str(video), "-f", "null", "-"],
                    capture_output=True, text=True, timeout=120, check=False,
                )
                if getattr(decode_result, "returncode", 0) == 0:
                    report["decode"] = {"status": "passed"}
                else:
                    report["decode"] = {"status": "failed"}
                    report["warnings"].append("FFmpeg reported decode errors while reading the full video.")

                if not has_audio:
                    report["warnings"].append(
                        "No audio stream detected; confirm that silent output is intentional."
                    )
            else:
                report["probe"] = {"status": "needs_review", "has_audio": has_audio}
                report["warnings"].append("FFmpeg could not read complete duration and video dimensions.")
        except (OSError, subprocess.SubprocessError) as exc:
            report["probe"] = {"status": "failed"}
            report["warnings"].append(f"Media probe unavailable: {type(exc).__name__}.")

    if report["probe"].get("status") == "passed":
        actual = report["probe"]
        checks = {}
        if expected_resolution is not None:
            matches = [actual["width"], actual["height"]] == expected_resolution
            checks["resolution"] = {
                "status": "passed" if matches else "failed",
                "expected": expected_resolution,
                "actual": [actual["width"], actual["height"]],
            }
            if not matches:
                report["warnings"].append("Rendered dimensions do not match the story's requested resolution.")
        if expected_duration is not None:
            delta = abs(actual["duration_seconds"] - expected_duration)
            matches = delta <= 1.0
            checks["duration"] = {
                "status": "passed" if matches else "failed",
                "expected_seconds": expected_duration,
                "actual_seconds": actual["duration_seconds"],
                "difference_seconds": round(delta, 3),
            }
            if not matches:
                report["warnings"].append("Rendered duration differs from the narration timing by more than one second.")
        report["expectations"] = {
            "status": "passed" if all(item["status"] == "passed" for item in checks.values()) else "failed",
            "checks": checks,
        } if checks else {"status": "not_checked", "checks": {}}

    for name in ("subtitles.srt", "thumbnail_draft.jpg", "youtube_metadata_draft.json",
                 "narration.wav", "background_music.wav", "whisper_validation.json",
                 "creative_review.json", "project_memory.json", "run_config.json",
                 "lunaviko_hyperframes.mp4", "lunaviko_3d_short.mp4",
                 "lunaviko_3d_short.production_project.json", "lunaviko_3d_short.shot_plan.json"):
        path = output_dir / name
        report["assets"][name] = {"present": path.is_file(),
                                  "size_bytes": path.stat().st_size if path.is_file() else 0}
    project = output_dir / "hyperframes_project"
    project_files = []
    if project.is_dir():
        for item in project.rglob("*"):
            if item.is_file():
                try:
                    resolved = item.resolve()
                    if resolved.is_relative_to(project.resolve()):
                        project_files.append(item)
                except OSError:
                    continue
    report["assets"]["hyperframes_project"] = {
        "present": bool(project_files),
        "file_count": len(project_files),
        "size_bytes": sum(item.stat().st_size for item in project_files),
    }
    rights_manifest_path = output_dir / "asset_rights_manifest.json"
    rights_entries = []
    if not rights_manifest_path.is_file():
        rights_entries = [{"name": "asset_rights_manifest.json (missing)"}]
        report["warnings"].append("Asset-rights manifest is missing; publication remains blocked.")
    else:
        try:
            manifest_data = json.loads(rights_manifest_path.read_text(encoding="utf-8"))
            rights_entries = manifest_data.get("assets", []) if isinstance(manifest_data, dict) else []
            if not isinstance(rights_entries, list):
                rights_entries = [{"name": "asset_rights_manifest.json (malformed)"}]
                report["warnings"].append("Asset-rights manifest assets must be a list.")
        except (OSError, json.JSONDecodeError):
            rights_entries = [{"name": "asset_rights_manifest.json (unreadable)"}]
            report["warnings"].append("Asset-rights manifest could not be read.")
    known_names = {entry.get("name") for entry in rights_entries
                   if isinstance(entry, dict) and isinstance(entry.get("name"), str)}
    # Generated audio, the reusable character registry, and the 3D render
    # are project assets too and must have explicit rights evidence.
    for name in ("narration.wav", "background_music.wav", "lunaviko_3d_short.mp4"):
        if (output_dir / name).is_file():
            referenced_assets.append(name)
    character_registry = ROOT / "roblox_3d" / "characters.json"
    if character_registry.is_file():
        referenced_assets.append("roblox_3d/characters.json")
    for asset_name in referenced_assets:
        if asset_name not in known_names:
            rights_entries.append({"name": asset_name})
    rights_report = audit_asset_rights(rights_entries)
    report["asset_rights"] = rights_report
    report["assets"]["asset_rights_manifest.json"] = {
        "present": rights_manifest_path.is_file(),
        "size_bytes": rights_manifest_path.stat().st_size if rights_manifest_path.is_file() else 0,
    }
    if not rights_report["publish_allowed"]:
        report["warnings"].append(
            f"Asset rights review blocked publication for {len(rights_report['issues'])} item(s); "
            "complete asset_rights_manifest.json and verify licence terms."
        )
    if report["probe"]["status"] != "passed":
        report["warnings"].append("Review the MP4 manually before using it.")
    report["review_status"] = (
        "checks_passed"
        if report["probe"]["status"] == "passed"
        and report["decode"]["status"] == "passed"
        and report["probe"].get("has_audio")
        and report["expectations"]["status"] in ("passed", "not_checked")
        and report.get("asset_rights", {}).get("publish_allowed", False)
        else "needs_manual_review"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Package the LUNAVIKO video for review.")
    parser.add_argument("--output-dir", default=str(ROOT / "output"))
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    parser.add_argument("--video", default=None, help="Primary video to validate and package; defaults to lunaviko_short.mp4.")
    parser.add_argument("--skip-resolution-check", action="store_true", help="Skip story resolution comparison when validating the independent Blender quality preset.")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    video = Path(args.video) if args.video else output_dir / "lunaviko_short.mp4"
    if not video.is_file() or video.stat().st_size == 0:
        raise SystemExit("Finished MP4 not found. Run studio/create_video.py first.")

    media_report_path = output_dir / "media_validation.json"
    media_report = build_media_report(video, output_dir, Path(args.story),
                                      check_story_resolution=not args.skip_resolution_check)
    media_report_path.write_text(json.dumps(media_report, indent=2) + "\n", encoding="utf-8")
    rights_report_path = output_dir / "asset_rights_review.json"
    rights_report_path.write_text(json.dumps(media_report.get("asset_rights", {}), indent=2) + "\n", encoding="utf-8")

    try:
        quality_report = inspect_media(
            video, subtitles=(output_dir / "subtitles.srt") if (output_dir / "subtitles.srt").is_file() else None
        )
    except (OSError, subprocess.SubprocessError, ValueError, json.JSONDecodeError) as exc:
        quality_report = {"status": "needs_review", "automated_publish_approval": False,
                          "warnings": [f"Objective media inspection could not complete: {type(exc).__name__}."]}
    quality_report_path = output_dir / "creative_quality_report.json"
    quality_report_path.write_text(json.dumps(quality_report, indent=2) + "\n", encoding="utf-8")

    # Build a portable editable timeline with separate referenced media tracks.
    probe_meta = media_report.get("probe", {})
    project_duration = float(probe_meta.get("duration_seconds") or 12.0)
    editable_project = {
        "name": "LUNAVIKO Editable Short",
        "fps": 24,
        "duration_seconds": project_duration,
        "picture": [{"path": video.name, "name": video.name,
                     "start_seconds": 0, "duration_seconds": project_duration}],
        "dialogue": ([{"path": "narration.wav", "start_seconds": 0,
                       "duration_seconds": project_duration}] if (output_dir / "narration.wav").is_file() else []),
        "music": ([{"path": "background_music.wav", "start_seconds": 0,
                    "duration_seconds": project_duration}] if (output_dir / "background_music.wav").is_file() else []),
        "captions": ([{"path": "subtitles.srt", "start_seconds": 0,
                       "duration_seconds": project_duration}] if (output_dir / "subtitles.srt").is_file() else []),
        "metadata": {"rights_manifest": "asset_rights_manifest.json",
                     "shot_plan": "lunaviko_3d_short.shot_plan.json",
                     "native_scene": "lunaviko_3d_short.blend" if (output_dir / "lunaviko_3d_short.blend").is_file() else None,
                     "note": "Video is a flattened picture track; separate audio/caption tracks are editable references; optional native Blender scene is included when present."},
    }
    editable_project_path = output_dir / "editable_project.json"
    editable_project_path.write_text(json.dumps(editable_project, indent=2) + "\n", encoding="utf-8")
    editable_timeline_path = output_dir / "lunaviko_editable_project.otio"
    build_editable_timeline(editable_project, editable_timeline_path)

    candidates = [
        video,
        media_report_path,
        rights_report_path,
        output_dir / "asset_rights_manifest.json",
        output_dir / "subtitles.srt",
        output_dir / "thumbnail_draft.jpg",
        output_dir / "youtube_metadata_draft.json",
        output_dir / "narration.wav",
        output_dir / "narration_timing.json",
        output_dir / "background_music.wav",
        output_dir / "pipeline_status.json",
        output_dir / "project_memory.json",
        output_dir / "run_config.json",
        output_dir / "animation_status.json",
        ROOT / "roblox_3d" / "characters.json",
        output_dir / "trend_brief.json",
        Path(args.story),
        ROOT / "REVIEW_CHECKLIST.md",
        output_dir / "whisper_validation.json",
        output_dir / "creative_review.json",
        output_dir / "lunaviko_hyperframes.mp4",
        output_dir / "lunaviko_3d_short.mp4",
        output_dir / "lunaviko_3d_short.production_project.json",
        output_dir / "lunaviko_3d_short.shot_plan.json",
        output_dir / "lunaviko_3d_short.blend",
        editable_project_path,
        editable_timeline_path,
        output_dir / "creative_review.json",
        output_dir / "creative_quality_report.json",
    ]

    # Include the exact scene images referenced by the final story, not every
    # stale file in assets/. Resolve paths and reject references outside studio/.
    story_path = Path(args.story).resolve()
    if story_path.is_file():
        try:
            story = json.loads(story_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SystemExit(f"Cannot read story JSON for review packaging: {exc}") from exc
        if not isinstance(story, dict):
            raise SystemExit("Story JSON must contain an object.")
        scenes = story.get("scenes", [])
        if not isinstance(scenes, list):
            raise SystemExit("Story scenes must be a list.")
        for scene in scenes:
            if not isinstance(scene, dict):
                continue
            for asset_key in ("image", "animation"):
                asset_name = scene.get(asset_key)
                if not isinstance(asset_name, str) or not asset_name.strip():
                    continue
                asset_path = (ROOT / asset_name).resolve()
                # Resolve symlinks before checking containment to prevent ZIP
                # entries from escaping the studio assets directory.
                if asset_path.is_relative_to(ROOT) and asset_path.is_file():
                    candidates.append(asset_path)

    preproduction = output_dir / "preproduction"
    if preproduction.is_dir():
        for item in sorted(preproduction.iterdir()):
            if item.is_file() and item.suffix.lower() in {".json", ".csv"}:
                candidates.append(item)

    hyperframes_project = output_dir / "hyperframes_project"
    if hyperframes_project.is_dir():
        root = hyperframes_project.resolve()
        for item in sorted(hyperframes_project.rglob("*")):
            if not item.is_file():
                continue
            try:
                resolved = item.resolve()
                if resolved.is_relative_to(root):
                    candidates.append(item)
            except OSError:
                continue

    package = output_dir / "lunaviko_review_package.zip"
    temporary_package = package.with_name(package.name + ".tmp")
    added = set()
    try:
        with zipfile.ZipFile(temporary_package, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for item in candidates:
                if item.is_file():
                    # Keep scene paths grouped in the ZIP while preserving the
                    # familiar top-level names for the video and review documents.
                    if item.is_relative_to(hyperframes_project):
                        arcname = (Path("hyperframes_project") / item.relative_to(hyperframes_project)).as_posix()
                    elif item.is_relative_to(ROOT) and item.parent != output_dir:
                        arcname = item.relative_to(ROOT).as_posix()
                    else:
                        arcname = item.name
                    if arcname in added:
                        continue
                    archive.write(item, arcname=arcname)
                    added.add(arcname)
                    print(f"Added: {arcname}")
        # Replace the previous package only after the new ZIP is fully written.
        temporary_package.replace(package)
    except Exception:
        temporary_package.unlink(missing_ok=True)
        raise
    print(f"Review package ready: {package}")
    print("This package is for manual review; nothing is uploaded or published.")


if __name__ == "__main__":
    main()
