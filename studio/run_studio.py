#!/usr/bin/env python3
"""Run the complete LUNAVIKO draft pipeline from one story idea.

Default mode uses offline templates/procedural art. Pass --ai to use local
Hugging Face story and image models. This tool never publishes or uploads.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
PIPELINE_STATUS = OUTPUT / "pipeline_status.json"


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
    PIPELINE_STATUS.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def run(*command: str, optional: bool = False, track_status: bool = True) -> bool:
    step_name = Path(command[0]).stem if command else "pipeline_step"
    print(f"\n[LUNAVIKO] Starting: {step_name}", flush=True)
    if track_status:
        record_stage(step_name, "running")
    try:
        subprocess.run([sys.executable, "-u", *command], cwd=ROOT.parent, check=True)
        if track_status:
            record_stage(step_name, "completed")
        print(f"[LUNAVIKO] Completed: {step_name}", flush=True)
        return True
    except (OSError, subprocess.CalledProcessError) as exc:
        detail = f"{type(exc).__name__}; return code {exc.returncode}" if isinstance(exc, subprocess.CalledProcessError) else type(exc).__name__
        if track_status:
            record_stage(step_name, "skipped" if optional else "failed", detail)
        if optional:
            print(f"[LUNAVIKO] Optional step skipped: {step_name} ({type(exc).__name__})", flush=True)
            return False
        print(f"[LUNAVIKO] Failed: {step_name} ({type(exc).__name__})", flush=True)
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
    parser.add_argument("--idea", required=True, help="One-sentence original story idea")
    parser.add_argument("--format", choices=("shorts", "landscape"), default="shorts")
    parser.add_argument("--length", choices=("short", "long"), default="short")
    parser.add_argument("--voice", default="en-us", help="eSpeak voice name (used when --tts-provider espeak).")
    parser.add_argument("--tts-provider", choices=("espeak", "edge"), default="espeak", help="Optional online Edge TTS; eSpeak remains the offline default.")
    parser.add_argument("--whisper-check", action="store_true", help="Opt in to local Whisper transcription validation (downloads the selected model on first use).")
    parser.add_argument("--whisper-model", choices=("tiny", "base", "small", "medium"), default="tiny")
    parser.add_argument("--renderer", choices=("ffmpeg", "hyperframes"), default="ffmpeg", help="Keep FFmpeg as default; HyperFrames is an optional alternate renderer.")
    parser.add_argument("--ai", action="store_true", help="Use real local AI models for story and scene images (requires CUDA GPU).")
    parser.add_argument("--trend-aware", action="store_true", help="Fetch public India trend signals and use them only as optional story inspiration (AI mode).")
    parser.add_argument("--no-animation", action="store_true", help="Skip the optional AnimateDiff character-animation stage.")
    parser.add_argument("--story-model", default="Qwen/Qwen2.5-1.5B-Instruct")
    parser.add_argument("--image-model", default="stable-diffusion-v1-5/stable-diffusion-v1-5")
    args = parser.parse_args()

    if args.ai:
        try:
            import torch
        except ImportError as exc:
            raise SystemExit("AI dependencies missing. Install studio/requirements-ai.txt first.") from exc
        if not torch.cuda.is_available():
            raise SystemExit("AI mode needs a CUDA GPU. In Colab select Runtime > Change runtime type > GPU, then rerun.")

    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name in (
        "narration.wav", "narration_timing.json", "background_music.wav",
        "subtitles.srt", "lunaviko_short.mp4", "lunaviko_short_audio.mp4",
        "thumbnail_draft.jpg", "youtube_metadata_draft.json",
        "lunaviko_review_package.zip", "trend_brief.json", "animation_status.json",
        "pipeline_status.json",
    ):
        path = OUTPUT / name
        if path.is_file():
            path.unlink()
    record_stage("pipeline", "running", f"format={args.format}; length={args.length}; ai={args.ai}")

    trend_brief = OUTPUT / "trend_brief.json"
    if args.trend_aware:
        trend_ok = run("studio/discover_trends.py", "--region", "IN", "--output", str(trend_brief), optional=True)
        if not trend_ok:
            record_stage("trend_inspiration", "skipped", "Trend sources unavailable; original idea remains the source.")
    if args.ai:
        story_command = ["studio/generate_ai_story.py", "--idea", args.idea,
            "--format", args.format, "--length", args.length,
            "--model", args.story_model]
        if args.trend_aware and trend_brief.is_file():
            story_command.extend(["--trend-brief", str(trend_brief)])
        run(*story_command)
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
        run("studio/generate_story.py", "--idea", args.idea,
            "--format", args.format, "--length", args.length)
        run("studio/generate_art.py")
    run("studio/check_story.py")
    if args.tts_provider == "edge":
        tts_ok = run("studio/generate_narration_edge.py", optional=True)
        if not tts_ok:
            record_stage("narration_provider", "fallback", "Edge TTS unavailable; retrying with offline eSpeak.")
            run("studio/generate_narration.py", "--voice", args.voice, optional=True)
    else:
        run("studio/generate_narration.py", "--voice", args.voice, optional=True)
    if not (OUTPUT / "narration.wav").is_file():
        record_stage("narration", "skipped", "No narration WAV was produced; review the pipeline log.")
    else:
        record_stage("narration", "completed", "Narration WAV created.")
    run("studio/generate_music.py")
    run("studio/generate_subtitles.py")
    if args.whisper_check:
        run("studio/validate_narration_whisper.py", "--model", args.whisper_model, optional=True)
    else:
        record_stage("whisper_validation", "skipped", "Opt in with --whisper-check; no model downloaded.")
    run("studio/create_video.py")
    if args.renderer == "hyperframes":
        run("studio/render_hyperframes.py", optional=True)
    else:
        record_stage("hyperframes_renderer", "skipped", "FFmpeg renderer selected; use --renderer hyperframes to try the optional alternate.")
    run("studio/prepare_publish.py")
    run("studio/package_output.py")

    video = OUTPUT / "lunaviko_short.mp4"
    package = OUTPUT / "lunaviko_review_package.zip"
    if not video.is_file() or not package.is_file():
        record_stage("pipeline", "failed", "Required MP4 or review ZIP is missing.")
        raise SystemExit("Pipeline did not produce the required video and review ZIP.")
    record_stage("pipeline", "completed", "Draft MP4 and review ZIP created; manual review still required.")
    # Refresh the ZIP so it contains the final completed stage report.
    try:
        run("studio/package_output.py", track_status=False)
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
