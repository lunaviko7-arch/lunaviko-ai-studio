#!/usr/bin/env python3
"""Run the complete LUNAVIKO draft pipeline from one story idea.

Default mode uses offline templates/procedural art. Pass --ai to use local
Hugging Face story and image models. This tool never publishes or uploads.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"


def run(*command: str, optional: bool = False) -> bool:
    step_name = Path(command[0]).name if command else "pipeline step"
    print(f"\n[LUNAVIKO] Starting: {step_name}", flush=True)
    try:
        # Unbuffered child output is important in Colab: otherwise model downloads
        # and long-running generation can appear frozen with no visible progress.
        subprocess.run([sys.executable, "-u", *command], cwd=ROOT.parent, check=True)
        print(f"[LUNAVIKO] Completed: {step_name}", flush=True)
        return True
    except (OSError, subprocess.CalledProcessError) as exc:
        if optional:
            print(f"[LUNAVIKO] Optional step skipped: {step_name} ({exc})", flush=True)
            return False
        print(f"[LUNAVIKO] Failed: {step_name} ({exc})", flush=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a complete review-ready LUNAVIKO video from one prompt."
    )
    parser.add_argument("--idea", required=True, help="One-sentence original story idea")
    parser.add_argument("--format", choices=("shorts", "landscape"), default="shorts")
    parser.add_argument("--length", choices=("short", "long"), default="short")
    parser.add_argument("--voice", default="en-us")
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
    # Remove previous run assets so optional failures cannot silently reuse stale files.
    for name in (
        "narration.wav", "narration_timing.json", "background_music.wav",
        "subtitles.srt", "lunaviko_short.mp4", "lunaviko_short_audio.mp4",
        "thumbnail_draft.jpg", "youtube_metadata_draft.json",
        "lunaviko_review_package.zip", "trend_brief.json", "animation_status.json",
    ):
        path = OUTPUT / name
        if path.is_file():
            path.unlink()

    trend_brief = OUTPUT / "trend_brief.json"
    if args.trend_aware:
        run("studio/discover_trends.py", "--region", "IN", "--output", str(trend_brief), optional=True)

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
            # Make the fallback visible in Colab even when AnimateDiff fails
            # before it can write its own per-scene status file (for example,
            # model download, CUDA, or dependency errors).
            status_path = OUTPUT / "animation_status.json"
            if not status_path.is_file():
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
                status_path.write_text(
                    __import__("json").dumps(status, ensure_ascii=False, indent=2) + "\\n",
                    encoding="utf-8",
                )
            elif not animation_ok:
                # Preserve any detailed status emitted by the animation script.
                print("[LUNAVIKO] Animation fallback status saved for review.", flush=True)
        else:
            (OUTPUT / "animation_status.json").write_text(
                __import__("json").dumps({
                    "backend": "disabled",
                    "generated": [],
                    "failed": [],
                    "stage_completed": True,
                    "note": "Animation was disabled with --no-animation.",
                }, ensure_ascii=False, indent=2) + "\\n",
                encoding="utf-8",
            )
    else:
        run("studio/generate_story.py", "--idea", args.idea,
            "--format", args.format, "--length", args.length)
        run("studio/generate_art.py")
    run("studio/check_story.py")
    run("studio/generate_narration.py", "--voice", args.voice, optional=True)
    run("studio/generate_music.py")
    run("studio/generate_subtitles.py")
    run("studio/create_video.py")
    run("studio/prepare_publish.py")
    run("studio/package_output.py")

    video = OUTPUT / "lunaviko_short.mp4"
    package = OUTPUT / "lunaviko_review_package.zip"
    if not video.is_file() or not package.is_file():
        raise SystemExit("Pipeline did not produce the required video and review ZIP.")
    print("\nLUNAVIKO draft pipeline finished.")
    print(f"Video: {video}")
    print(f"Review package: {package}")
    print("Review the video and metadata manually. Nothing has been uploaded or published.")


if __name__ == "__main__":
    main()
