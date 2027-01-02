#!/usr/bin/env python3
"""Launch the experimental Blender-based LUNAVIKO 3D Shorts renderer."""
from __future__ import annotations
import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCENE = ROOT / "roblox_3d" / "blender_scene.py"
sys.path.insert(0, str(ROOT))
from roblox_3d.story_to_shot_plan import build_shot_plan
from roblox_3d.character_identity import load_character_registry
from production_services import detect_hardware, hardware_quality
from production_contract import (
    adapt_existing_pipeline,
    production_project_to_shot_plan,
    write_production_project,
)

QUALITY_PRESETS = {"preview": (720, 1280), "premium": (1080, 1920)}


def build_command(blender: str, idea: str, output: Path, duration: int,
                  characters_json: Path, shot_plan: Path | None = None,
                  quality: str = "premium", viseme_json: Path | None = None,
                  environment_json: Path | None = None, project_file: Path | None = None) -> list[str]:
    command = [blender, "--background", "--python", str(SCENE), "--",
               "--idea", idea, "--output", str(output.resolve()),
               "--duration", str(duration), "--characters-json", str(characters_json.resolve()),
               "--quality", quality]
    if shot_plan is not None:
        command.extend(["--shot-plan", str(shot_plan.resolve())])
    if viseme_json is not None:
        command.extend(["--viseme-json", str(viseme_json.resolve())])
    if environment_json is not None:
        command.extend(["--environment-json", str(environment_json.resolve())])
    if project_file is not None:
        command.extend(["--project-file", str(project_file.resolve())])
    return command


def validate_video(ffprobe: str, output: Path, expected_duration: int,
                   expected_dimensions: tuple[int, int] = (1080, 1920),
                   require_audio: bool = False) -> tuple[bool, str]:
    """Check that the rendered file is a readable vertical H.264 video."""
    command = [ffprobe, "-v", "error", "-show_entries",
               "format=duration:stream=codec_type,codec_name,width,height",
               "-of", "json", str(output)]
    try:
        probe = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError as exc:
        return False, f"Could not execute ffprobe: {exc}"
    if probe.returncode:
        return False, probe.stderr.strip() or "ffprobe could not read the rendered file."
    try:
        metadata = json.loads(probe.stdout)
        video = next(s for s in metadata.get("streams", []) if s.get("codec_type") == "video")
        duration = float(metadata["format"]["duration"])
    except (ValueError, KeyError, StopIteration, TypeError, json.JSONDecodeError):
        return False, "ffprobe returned incomplete or invalid video metadata."
    if not math.isfinite(duration) or duration <= 0:
        return False, "ffprobe returned a non-finite or non-positive video duration."
    if video.get("codec_name") != "h264":
        return False, f"Expected H.264 video, got {video.get('codec_name')!r}."
    dimensions = (video.get("width"), video.get("height"))
    if dimensions != expected_dimensions:
        return False, f"Expected {expected_dimensions[0]}x{expected_dimensions[1]} vertical video, got {dimensions[0]}x{dimensions[1]}."
    if abs(duration - expected_duration) > 1.0:
        return False, f"Expected about {expected_duration}s, got {duration:.2f}s."
    has_audio = any(s.get("codec_type") == "audio" for s in metadata.get("streams", []))
    if require_audio and not has_audio:
        return False, "Expected an audio stream, but ffprobe found none."
    audio_note = " with audio" if has_audio else " without audio"
    return True, f"Validated H.264 {dimensions[0]}x{dimensions[1]} video, {duration:.2f}s{audio_note}."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render an original vertical 3D story Short.")
    parser.add_argument("--idea", required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "output" / "lunaviko_3d_short.mp4")
    parser.add_argument("--duration", type=int, default=12)
    parser.add_argument("--blender", default="blender")
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--narration-audio", type=Path, help="Optional narration WAV to mux into the rendered MP4.")
    parser.add_argument("--music-audio", type=Path, help="Optional background music WAV to mix under narration.")
    parser.add_argument("--subtitles", type=Path, help="Optional SRT subtitles to mux as a selectable MP4 text track.")
    parser.add_argument("--characters-json", type=Path, default=SCENE.parent / "characters.json")
    parser.add_argument("--story-json", type=Path, help="Optional generated story.json to drive shot timing and camera cuts.")
    parser.add_argument("--narration-timing", type=Path, help="Optional narration_timing.json to align shot durations with generated voice segments; requires --story-json.")
    parser.add_argument("--viseme-json", type=Path, help="Optional timestamped viseme events generated by creative_director_cli.py visemes.")
    parser.add_argument("--environment-json", type=Path, help="Optional bounded environment keyframes JSON.")
    parser.add_argument("--save-blend", action="store_true", help="Save the editable Blender scene alongside the MP4.")
    parser.add_argument("--quality", choices=("auto", *QUALITY_PRESETS), default="auto",
                        help="Automatically choose conservative quality, or force preview/premium.")
    args = parser.parse_args(argv)
    hardware = detect_hardware()
    args.quality = hardware_quality(hardware, args.quality)
    print(f"[LUNAVIKO 3D] Hardware: {hardware}; selected: {args.quality}", flush=True)
    if not args.idea.strip():
        parser.error("--idea cannot be empty")
    if not 5 <= args.duration <= 30:
        parser.error("--duration must be between 5 and 30 seconds")
    if not SCENE.is_file():
        parser.error(f"Blender scene script missing: {SCENE}")
    if not args.characters_json.is_file():
        parser.error(f"Character profile file missing: {args.characters_json}")
    try:
        character_profiles = load_character_registry(args.characters_json)
    except ValueError as exc:
        parser.error(f"Character identity validation failed: {exc}")
    print(f"[LUNAVIKO 3D] Character identity registry validated: {len(character_profiles)} profiles.", flush=True)
    shot_plan_path = None
    if args.narration_timing and not args.story_json:
        parser.error("--narration-timing requires --story-json")
    if args.music_audio and not args.narration_audio:
        parser.error("--music-audio requires --narration-audio")
    for audio_path in (args.narration_audio, args.music_audio, args.subtitles, args.viseme_json, args.environment_json):
        if audio_path is not None and (not audio_path.is_file() or audio_path.stat().st_size == 0):
            parser.error(f"Media file is missing or empty: {audio_path}")
    if args.story_json:
        try:
            story = json.loads(args.story_json.read_text(encoding="utf-8"))
            characters = json.loads(args.characters_json.read_text(encoding="utf-8"))
            timing = json.loads(args.narration_timing.read_text(encoding="utf-8")) if args.narration_timing else None
            legacy_shot_plan = build_shot_plan(story, timing)
            canonical_project = adapt_existing_pipeline(story, characters, legacy_shot_plan)
            shot_plan = production_project_to_shot_plan(canonical_project)
        except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
            parser.error(f"Could not build the shared production project: {exc}")
        if not 5 <= shot_plan["total_duration_seconds"] <= 30:
            parser.error("Story shot-plan duration must be between 5 and 30 seconds for this prototype.")
        args.duration = math.ceil(shot_plan["total_duration_seconds"])
        args.output.parent.mkdir(parents=True, exist_ok=True)
        project_path = args.output.with_suffix(".production_project.json")
        shot_plan_path = args.output.with_suffix(".shot_plan.json")
        try:
            write_production_project(canonical_project, project_path)
            temporary_plan = shot_plan_path.with_suffix(shot_plan_path.suffix + ".tmp")
            temporary_plan.write_text(
                json.dumps(shot_plan, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                encoding="utf-8",
            )
            temporary_plan.replace(shot_plan_path)
        except (OSError, ValueError, TypeError) as exc:
            parser.error(f"Could not save validated production project and shot plan: {exc}")
        print(
            f"[LUNAVIKO 3D] Shared project validated: {len(canonical_project['characters'])} characters, "
            f"{shot_plan['shot_count']} timed shots; project saved to {project_path}.",
            flush=True,
        )
    blender = shutil.which(args.blender)
    if not blender:
        parser.error("Blender was not found. Install Blender and put it on PATH.")
    ffprobe = shutil.which(args.ffprobe)
    if not ffprobe:
        parser.error("ffprobe was not found. Install FFmpeg (including ffprobe) and put it on PATH.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    project_file = args.output.with_suffix(".blend") if args.save_blend else None
    print(f"[LUNAVIKO 3D] Starting {args.quality} render...", flush=True)
    result = subprocess.run(build_command(blender, args.idea.strip(), args.output, args.duration,
                                          args.characters_json, shot_plan_path, args.quality,
                                          args.viseme_json, args.environment_json, project_file), check=False)
    if result.returncode:
        print(f"Blender failed with exit code {result.returncode}.", file=sys.stderr)
        return result.returncode
    if not args.output.is_file() or args.output.stat().st_size == 0:
        print("Blender exited without creating the MP4.", file=sys.stderr)
        return 2
    if project_file is not None and (not project_file.is_file() or project_file.stat().st_size == 0):
        print("Blender render completed without creating the requested editable .blend project.", file=sys.stderr)
        return 6
    if args.narration_audio or args.subtitles:
        ffmpeg = shutil.which(args.ffmpeg)
        if not ffmpeg:
            parser.error("ffmpeg was not found; install FFmpeg to mux audio/subtitles.")
        muxed = args.output.with_name(args.output.stem + "_audio_mux.mp4")
        command = [ffmpeg, "-y", "-i", str(args.output)]
        input_index = 1
        narration_index = None
        music_index = None
        subtitles_index = None
        if args.narration_audio:
            command.extend(["-i", str(args.narration_audio)])
            narration_index = input_index
            input_index += 1
        if args.music_audio:
            command.extend(["-stream_loop", "-1", "-i", str(args.music_audio)])
            music_index = input_index
            input_index += 1
        if args.subtitles:
            command.extend(["-i", str(args.subtitles)])
            subtitles_index = input_index
        command.extend(["-map", "0:v:0"])
        if narration_index is not None:
            if music_index is not None:
                command.extend([
                    "-filter_complex",
                    (
                        f"[{narration_index}:a:0]volume=1.0,apad=pad_dur={args.duration}[narr];"
                        f"[{music_index}:a:0]volume=0.18[music];"
                        "[narr][music]amix=inputs=2:duration=longest:"
                        "dropout_transition=2:normalize=0[aout]"
                    ),
                    "-map", "[aout]",
                ])
            else:
                command.extend([
                    "-map", f"{narration_index}:a:0",
                    "-af", f"apad=pad_dur={args.duration}",
                ])
        if subtitles_index is not None:
            command.extend(["-map", f"{subtitles_index}:0"])
        command.extend(["-c:v", "copy"])
        if narration_index is not None:
            command.extend(["-c:a", "aac", "-b:a", "192k"])
        if subtitles_index is not None:
            command.extend(["-c:s", "mov_text"])
        # Keep the full video duration even when narration or subtitle cues end early.
        # Audio is padded to the target duration; -shortest would truncate the video.
        command.extend(["-t", str(args.duration), "-movflags", "+faststart", str(muxed)])
        try:
            mux_result = subprocess.run(command, capture_output=True, text=True, check=False)
        except OSError as exc:
            mux_result = None
            print(f"Media mux could not start: {exc}", file=sys.stderr)
        if mux_result is None or mux_result.returncode or not muxed.is_file() or muxed.stat().st_size == 0:
            if muxed.exists():
                muxed.unlink()
            print("Media mux failed; keeping the Blender render for diagnosis.", file=sys.stderr)
            return 4
        muxed_valid, muxed_message = validate_video(
            ffprobe, muxed, args.duration, QUALITY_PRESETS[args.quality],
            require_audio=bool(args.narration_audio),
        )
        if not muxed_valid:
            muxed.unlink(missing_ok=True)
            print(f"Audio/subtitle mux failed validation; original Blender render preserved: {muxed_message}", file=sys.stderr)
            return 5
        muxed.replace(args.output)
    valid, message = validate_video(ffprobe, args.output, args.duration,
                                    QUALITY_PRESETS[args.quality],
                                    require_audio=bool(args.narration_audio))
    if not valid:
        print(f"Rendered file failed validation: {message}", file=sys.stderr)
        return 3
    print(f"[LUNAVIKO 3D] Draft rendered: {args.output}")
    print(f"[LUNAVIKO 3D] {message}")
    print("Watch the complete video before using or publishing it.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
