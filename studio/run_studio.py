#!/usr/bin/env python3
"""Run the complete LUNAVIKO draft pipeline from one story idea.

Default mode uses offline templates/procedural art. Pass --ai to use local
Hugging Face story and image models. This tool never publishes or uploads.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
PIPELINE_STATUS = OUTPUT / "pipeline_status.json"
RESUME_MODE = False
RUN_SIGNATURE = ""


def configure_resume_mode(enabled: bool) -> None:
    """Activate stage reuse only when the CLI explicitly requests resume."""
    global RESUME_MODE
    RESUME_MODE = bool(enabled)


def stage_artifacts(stage: str) -> list[Path]:
    mapping = {
        "generate_story": [ROOT / "story.json"], "generate_ai_story": [ROOT / "story.json"],
        "generate_art": [ROOT / "assets" / "scenes" / "scene1.png"],
        "generate_ai_art": [ROOT / "assets" / "scenes" / "scene1.png"],
        "generate_narration": [OUTPUT / "narration.wav"],
        "generate_narration_edge": [OUTPUT / "narration.wav"],
        "generate_music": [OUTPUT / "background_music.wav"],
        "generate_subtitles": [OUTPUT / "subtitles.srt"],
        "create_video": [OUTPUT / "lunaviko_short.mp4"],
        "prepare_publish": [OUTPUT / "thumbnail_draft.jpg", OUTPUT / "youtube_metadata_draft.json"],
        "package_output": [OUTPUT / "lunaviko_review_package.zip"],
        "creative_tools": [OUTPUT / "creative_review.json"],
        "generate_3d_short": [OUTPUT / "lunaviko_3d_short.mp4"],
        "blender_3d_renderer": [OUTPUT / "lunaviko_3d_short.mp4"],
        "apply_project_memory": [ROOT / "story.json", OUTPUT / "project_memory.json"],
        "seed_project_memory": [OUTPUT / "project_memory.json"],
        "preproduction_exports": [
            OUTPUT / "preproduction" / "shot_list.json",
            OUTPUT / "preproduction" / "storyboard_panels.json",
            OUTPUT / "preproduction" / "animatic_timeline.json",
        ],
        "check_story": [ROOT / "story.json"],
        "narration_edge": [OUTPUT / "narration.wav"],
        "narration_espeak": [OUTPUT / "narration.wav"],
        "whisper_validation": [OUTPUT / "whisper_validation.json"],
        "hyperframes_renderer": [OUTPUT / "lunaviko_hyperframes.mp4"],
    }
    if stage in {"generate_art", "generate_ai_art"}:
        try:
            story = json.loads((ROOT / "story.json").read_text(encoding="utf-8"))
            scenes = story.get("scenes", [])
            expected = [ROOT / scene["image"] for scene in scenes
                        if isinstance(scene, dict) and isinstance(scene.get("image"), str)]
            return expected or mapping.get(stage, [])
        except (OSError, json.JSONDecodeError, AttributeError, TypeError):
            return mapping.get(stage, [])
    return mapping.get(stage, [])



def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def record_stage(stage: str, status: str, detail: str = "") -> dict:
    """Persist an honest, resumable status record for each pipeline stage."""
    PIPELINE_STATUS.parent.mkdir(parents=True, exist_ok=True)
    report = {"pipeline": "LUNAVIKO AI Studio", "updated_at": _timestamp(), "stages": {}}
    if PIPELINE_STATUS.is_file():
        try:
            loaded = json.loads(PIPELINE_STATUS.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("stages"), dict):
                report = loaded
        except (OSError, json.JSONDecodeError):
            pass
    entry = {"status": status, "updated_at": _timestamp()}
    if detail:
        entry["detail"] = detail[:500]
    report.setdefault("stages", {})[stage] = entry
    report["updated_at"] = _timestamp()
    if RUN_SIGNATURE:
        report["run_signature"] = RUN_SIGNATURE
    temporary_status = PIPELINE_STATUS.with_suffix(".json.tmp")
    temporary_status.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_status.replace(PIPELINE_STATUS)
    return report


def run(*command: str, optional: bool = False, track_status: bool = True, stage_name: str | None = None) -> bool:
    step_name = stage_name or (Path(command[0]).stem if command else "pipeline_step")
    if RESUME_MODE and track_status:
        try:
            saved = json.loads(PIPELINE_STATUS.read_text(encoding="utf-8"))
            previous = saved.get("stages", {}).get(step_name, {})
            required = stage_artifacts(step_name)
            if (previous.get("status") == "completed" and required
                    and all(path.is_file() and path.stat().st_size > 0 for path in required)):
                print(f"[LUNAVIKO] Resume: reusing completed stage {step_name}.", flush=True)
                return True
        except (OSError, json.JSONDecodeError, AttributeError):
            pass
    print(f"\n[LUNAVIKO] Starting: {step_name}", flush=True)
    if track_status:
        record_stage(step_name, "running")
    try:
        result = subprocess.run([sys.executable, "-u", *command], cwd=ROOT.parent,
                                check=True, capture_output=True, text=True)
        if result.stdout:
            print(result.stdout, end="" if result.stdout.endswith("\n") else "\n")
        if result.stderr:
            print(result.stderr, end="" if result.stderr.endswith("\n") else "\n", file=sys.stderr)
        if track_status:
            record_stage(step_name, "completed")
        print(f"[LUNAVIKO] Completed: {step_name}", flush=True)
        return True
    except (OSError, subprocess.CalledProcessError) as exc:
        if isinstance(exc, subprocess.CalledProcessError):
            detail = f"{type(exc).__name__}; return code {exc.returncode}; stderr={(exc.stderr or exc.stdout or '').strip()[:350]}"
        else:
            detail = f"{type(exc).__name__}: {exc}"[:500]
        if track_status:
            record_stage(step_name, "skipped" if optional else "failed", detail)
        if optional:
            print(f"[LUNAVIKO] Optional step skipped: {step_name} ({detail})", flush=True)
            return False
        print(f"[LUNAVIKO] Failed: {step_name} ({detail})", flush=True)
        raise


def write_animation_status(output_dir: Path, animation_ok: bool, disabled: bool = False) -> dict:
    """Ensure every AI run records whether animation ran or fell back."""
    status_path = output_dir / "animation_status.json"
    if disabled:
        status = {
            "backend": "disabled",
            "generated": [],
            "failed": [],
            "stage_completed": True,
            "note": "Animation was disabled with --no-animation.",
        }
    elif status_path.is_file():
        return json.loads(status_path.read_text(encoding="utf-8"))
    else:
        status = {
            "backend": "AnimateDiff",
            "generated": [],
            "failed": [{
                "scene": None,
                "reason": (
                    "Animation stage could not complete; see the pipeline log. "
                    "The renderer will use still artwork with camera movement."
                ),
            }],
            "stage_completed": False,
        }
    output_dir.mkdir(parents=True, exist_ok=True)
    status_path.write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return status


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a complete review-ready LUNAVIKO video from one prompt."
    )
    parser.add_argument("--idea", required=True, help="Your new story idea")
    parser.add_argument("--resume", action="store_true", help="Resume from recorded completed stages when their output files still exist.")
    parser.add_argument("--episode-id", default=None, help="Stable episode ID for series continuity; auto-generated when omitted.")
    parser.add_argument("--episode-title", default=None, help="Optional episode title stored in project memory.")
    parser.add_argument("--reference-premise", default=None, help="Optional short, high-level manhwa/comic premise reference; never paste panels or chapters.")
    parser.add_argument("--visual-style", choices=("cinematic_3d", "anime_inspired", "anime_action", "manhwa_panel", "comic_ink", "watercolor", "stop_motion", "claymation", "pixel_art", "paper_cutout", "storybook_2d", "realistic_cinematic"), default="cinematic_3d")
    parser.add_argument("--format", choices=("shorts", "landscape"), default="shorts")
    parser.add_argument("--length", choices=("short", "long"), default="short")
    parser.add_argument("--voice", default="en-us", help="eSpeak voice name (used when --tts-provider espeak).")
    parser.add_argument("--tts-provider", choices=("espeak", "edge"), default="espeak", help="Optional online Edge TTS; eSpeak remains the offline default.")
    parser.add_argument("--whisper-check", action="store_true", help="Opt in to local Whisper transcription validation (downloads the selected model on first use).")
    parser.add_argument("--whisper-model", choices=("tiny", "base", "small", "medium"), default="tiny")
    parser.add_argument("--whisper-language", default="en", help="Whisper language code, e.g. en, hi.")
    parser.add_argument("--edge-voice", default="en-US-AriaNeural", help="Edge TTS voice name.")
    parser.add_argument("--edge-rate", default="+0%", help="Edge TTS speech rate, e.g. +5%% or -10%%.")
    parser.add_argument("--edge-timeout", type=float, default=45.0, help="Maximum Edge TTS seconds per scene.")
    parser.add_argument("--renderer", choices=("ffmpeg", "hyperframes"), default="ffmpeg", help="Keep FFmpeg as default; HyperFrames is an optional alternate renderer.")
    parser.add_argument("--blender-3d", action="store_true", help="Render the primary deliverable with the Blender 3D Shorts renderer; Blender and FFmpeg/ffprobe must be installed.")
    parser.add_argument("--3d-quality", choices=("auto", "preview", "premium"), default="auto", help="Automatically choose conservative Blender quality, or force preview/premium.")
    parser.add_argument("--ai", action="store_true", help="Use real local AI models for story and scene images (requires CUDA GPU).")
    parser.add_argument("--trend-aware", action="store_true", help="Fetch public India trend signals and use them only as optional story inspiration (AI mode).")
    parser.add_argument("--no-animation", action="store_true", help="Skip the optional AnimateDiff character-animation stage.")
    parser.add_argument("--story-model", default="Qwen/Qwen2.5-1.5B-Instruct")
    parser.add_argument("--image-model", default="stable-diffusion-v1-5/stable-diffusion-v1-5")
    args = parser.parse_args()

    if args.blender_3d and (args.format != "shorts" or args.length != "short"):
        parser.error("--blender-3d currently supports vertical Shorts with short duration only; remove --blender-3d for landscape/long videos.")

    if args.ai:
        try:
            import torch
        except ImportError as exc:
            raise SystemExit("AI dependencies missing. Install studio/requirements-ai.txt first.") from exc
        if not torch.cuda.is_available():
            raise SystemExit("AI mode needs a CUDA GPU. In Colab select Runtime > Change runtime type > GPU, then rerun.")

    global RUN_SIGNATURE
    configure_resume_mode(args.resume)
    config = {
        "idea": args.idea, "reference_premise": args.reference_premise,
        "episode_title": args.episode_title,
        "format": args.format, "length": args.length,
        "ai": args.ai, "visual_style": args.visual_style,
        "trend_aware": args.trend_aware, "no_animation": args.no_animation,
        "whisper_check": args.whisper_check, "whisper_model": args.whisper_model,
        "whisper_language": args.whisper_language, "edge_voice": args.edge_voice,
        "edge_rate": args.edge_rate, "edge_timeout": args.edge_timeout,
        "story_model": args.story_model, "image_model": args.image_model,
        "tts_provider": args.tts_provider, "voice": args.voice,
        "renderer": args.renderer, "blender_3d": args.blender_3d,
        "3d_quality": args.__dict__["3d_quality"],
    }
    RUN_SIGNATURE = hashlib.sha256(json.dumps(config, sort_keys=True).encode("utf-8")).hexdigest()
    run_config_path = OUTPUT / "run_config.json"
    prior_config = {}
    if args.resume:
        try:
            prior_config = json.loads(run_config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise SystemExit("Cannot resume: run_config.json is missing or invalid. Start a fresh run.")
        if prior_config.get("run_signature") != RUN_SIGNATURE:
            raise SystemExit("Cannot resume with changed story or settings. Start a fresh run instead.")
        if args.episode_id and args.episode_id != prior_config.get("episode_id"):
            raise SystemExit("Cannot resume using a different episode ID. Reuse the original ID or start a fresh run.")
    episode_id = args.episode_id or prior_config.get("episode_id") or datetime.now(timezone.utc).strftime("episode-%Y%m%d-%H%M%S")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    if not args.resume:
        for name in (
            "narration.wav", "narration_timing.json", "background_music.wav",
            "subtitles.srt", "lunaviko_short.mp4", "lunaviko_short_audio.mp4",
            "thumbnail_draft.jpg", "youtube_metadata_draft.json",
            "lunaviko_review_package.zip", "trend_brief.json", "animation_status.json",
            "pipeline_status.json", "run_config.json", "whisper_validation.json", "creative_review.json",
            "asset_rights_review.json",
            "lunaviko_hyperframes.mp4", "lunaviko_3d_short.mp4", "lunaviko_3d_short_audio_mux.mp4",
            "lunaviko_3d_short.production_project.json", "lunaviko_3d_short.shot_plan.json",
        ):
            path = OUTPUT / name
            if path.is_file():
                path.unlink()
        stale_project = OUTPUT / "hyperframes_project"
        if stale_project.is_dir():
            shutil.rmtree(stale_project)
        stale_3d_frames = OUTPUT / "lunaviko_3d_short.mp4.frames"
        if stale_3d_frames.is_dir():
            shutil.rmtree(stale_3d_frames)
    temporary_config = run_config_path.with_suffix(".json.tmp")
    temporary_config.write_text(json.dumps({"run_signature": RUN_SIGNATURE, "episode_id": episode_id, **config}, indent=2) + "\n", encoding="utf-8")
    temporary_config.replace(run_config_path)
    record_stage("pipeline", "running", f"episode={episode_id}; format={args.format}; length={args.length}; ai={args.ai}; visual_style={args.visual_style}; inspired={bool(args.reference_premise)}")

    trend_brief = OUTPUT / "trend_brief.json"
    if args.trend_aware:
        trend_ok = run("studio/discover_trends.py", "--region", "IN", "--output", str(trend_brief), optional=True)
        if not trend_ok:
            record_stage("trend_inspiration", "skipped", "Trend sources unavailable; original idea remains the source.")
    seed_command = [
        "studio/apply_project_memory.py", "--state", str(OUTPUT / "project_memory.json"),
        "--seed-only",
    ]
    run(*seed_command, stage_name="seed_project_memory")
    memory_command = [
        "studio/apply_project_memory.py", "--story", "studio/story.json",
        "--state", str(OUTPUT / "project_memory.json"), "--episode-id", episode_id,
    ]
    if args.episode_title:
        memory_command.extend(["--episode-title", args.episode_title])

    if args.ai:
        story_command = ["studio/generate_ai_story.py", "--idea", args.idea,
            "--format", args.format, "--length", args.length,
            "--model", args.story_model, "--visual-style", args.visual_style]
        story_command.extend(["--continuity-state", str(OUTPUT / "project_memory.json")])
        if args.reference_premise:
            story_command.extend(["--reference-premise", args.reference_premise])
        if args.trend_aware and trend_brief.is_file():
            story_command.extend(["--trend-brief", str(trend_brief)])
        run(*story_command)
        run(*memory_command, stage_name="apply_project_memory")
        run("studio/generate_ai_art.py", "--model", args.image_model)
        if not args.no_animation:
            animation_ok = run(
                "studio/generate_ai_animation.py", "--base-model", args.image_model,
                optional=True
            )
            status = write_animation_status(OUTPUT, animation_ok)
            record_stage(
                "animation",
                "completed" if status.get("generated") else "fallback",
                f"{len(status.get('generated', []))} animated clips; {len(status.get('failed', []))} fallback scenes.",
            )
        else:
            write_animation_status(OUTPUT, animation_ok=False, disabled=True)
            record_stage("animation", "skipped", "Disabled by --no-animation.")
    else:
        offline_story_command = ["studio/generate_story.py", "--idea", args.idea,
            "--format", args.format, "--length", args.length, "--visual-style", args.visual_style]
        if args.reference_premise:
            offline_story_command.extend(["--reference-premise", args.reference_premise])
        run(*offline_story_command)
        run(*memory_command, stage_name="apply_project_memory")
        run("studio/generate_art.py")
    run("studio/export_story_preproduction.py", "--story", "studio/story.json",
        "--output-dir", "studio/output/preproduction", stage_name="preproduction_exports")
    run("studio/check_story.py")
    if args.tts_provider == "edge":
        tts_ok = run("studio/generate_narration_edge.py", "--voice", args.edge_voice,
                     "--rate", args.edge_rate, "--timeout", str(args.edge_timeout),
                     "--out-dir", str(OUTPUT), optional=True, stage_name="narration_edge")
        if tts_ok:
            record_stage("narration_provider", "completed", f"Edge TTS voice={args.edge_voice}; rate={args.edge_rate}.")
        else:
            record_stage("narration_provider", "fallback", "Edge TTS failed; attempting offline eSpeak.")
            espeak_ok = run("studio/generate_narration.py", "--voice", args.voice,
                            optional=True, stage_name="narration_espeak_fallback")
            if espeak_ok:
                record_stage("narration_provider", "fallback", "Edge TTS failed; offline eSpeak narration completed.")
            else:
                record_stage("narration_provider", "failed", "Edge TTS and offline eSpeak both failed.")
    else:
        espeak_ok = run("studio/generate_narration.py", "--voice", args.voice,
                        optional=True, stage_name="narration_espeak")
        record_stage("narration_provider", "completed" if espeak_ok else "failed",
                     "Offline eSpeak selected." if espeak_ok else "Offline eSpeak failed.")
    narration_file = OUTPUT / "narration.wav"
    if not narration_file.is_file() or narration_file.stat().st_size == 0:
        record_stage("narration", "skipped", "No narration WAV was produced; review the pipeline log.")
    else:
        record_stage("narration", "completed", "Narration WAV created.")
    run("studio/generate_music.py")
    run("studio/generate_subtitles.py")
    if args.whisper_check:
        run("studio/validate_narration_whisper.py", "--model", args.whisper_model,
            "--language", args.whisper_language, "--out-dir", str(OUTPUT),
            optional=True, stage_name="whisper_validation")
    else:
        record_stage("whisper_validation", "skipped", "Opt in with --whisper-check; no model downloaded.")
    run("studio/create_video.py")
    if args.blender_3d:
        blender_command = [
            "studio/generate_3d_short.py", "--idea", args.idea,
            "--output", str(OUTPUT / "lunaviko_3d_short.mp4"),
            "--story-json", str(ROOT / "story.json"),
            "--quality", args.__dict__["3d_quality"],
        ]
        timing_file = OUTPUT / "narration_timing.json"
        if timing_file.is_file():
            blender_command.extend(["--narration-timing", str(timing_file)])
        if narration_file.is_file() and narration_file.stat().st_size:
            blender_command.extend(["--narration-audio", str(narration_file)])
            music_file = OUTPUT / "background_music.wav"
            if music_file.is_file() and music_file.stat().st_size:
                blender_command.extend(["--music-audio", str(music_file)])
        subtitle_file = OUTPUT / "subtitles.srt"
        if subtitle_file.is_file() and subtitle_file.stat().st_size:
            blender_command.extend(["--subtitles", str(subtitle_file)])
        run(*blender_command, stage_name="blender_3d_renderer")
    else:
        record_stage("blender_3d_renderer", "skipped", "Enable with --blender-3d; standard 2D renderer remains default.")
    final_video = OUTPUT / ("lunaviko_3d_short.mp4" if args.blender_3d else "lunaviko_short.mp4")
    run("studio/creative_tools.py", "--video", str(final_video),
        "--out", str(OUTPUT / "creative_review.json"), optional=True)
    if args.renderer == "hyperframes":
        run("studio/render_hyperframes.py", optional=True, stage_name="hyperframes_renderer")
    else:
        record_stage("hyperframes_renderer", "skipped", "FFmpeg renderer selected; use --renderer hyperframes to try the optional alternate.")
    run("studio/prepare_publish.py")
    package_command = ["studio/package_output.py", "--video", str(final_video)]
    if args.blender_3d:
        package_command.append("--skip-resolution-check")
    run(*package_command)
    media_report_path = OUTPUT / "media_validation.json"
    if media_report_path.is_file():
        try:
            media_report = json.loads(media_report_path.read_text(encoding="utf-8"))
            media_status = media_report.get("review_status")
            media_warnings = media_report.get("warnings", [])
            record_stage(
                "media_validation",
                "passed" if media_status == "checks_passed" else "needs_manual_review",
                "; ".join(str(item) for item in media_warnings[:4])
                or "Technical media checks completed; human review is still required.",
            )
        except (OSError, json.JSONDecodeError, AttributeError):
            record_stage("media_validation", "needs_manual_review", "Media validation report could not be read.")
    else:
        record_stage("media_validation", "needs_manual_review", "Media validation report was not generated.")

    video = final_video
    package = OUTPUT / "lunaviko_review_package.zip"
    if not video.is_file() or not package.is_file():
        record_stage("pipeline", "failed", "Required MP4 or review ZIP is missing.")
        raise SystemExit("Pipeline did not produce the required video and review ZIP.")
    record_stage("pipeline", "completed", "Draft MP4 and review ZIP created; manual review still required.")
    # Refresh the ZIP so it contains the final completed stage report.
    try:
        run(*package_command, track_status=False)
    except (OSError, subprocess.CalledProcessError):
        record_stage("pipeline", "failed", "Could not refresh final review package.")
        raise
    print("\nLUNAVIKO draft pipeline finished.")
    print(f"Video: {video}")
    print(f"Review package: {package}")
    print(f"Stage report: {PIPELINE_STATUS}")
    print("Review the video and metadata manually. Nothing has been uploaded or published.")


if __name__ == "__main__":
    main()
