#!/usr/bin/env python3
"""Generate short style-aware animated scene clips with AnimateDiff.

This is an optional GPU stage. On a low-memory Colab GPU it uses sequential
CPU offload and conservative 384x672 / 16-frame generation with a modest inference-step budget. If it cannot run,
the renderer still produces the camera-motion version from the scene artwork.
"""
from __future__ import annotations

import argparse
import gc
import json
from pathlib import Path

import imageio.v2 as imageio
from PIL import Image

ROOT = Path(__file__).resolve().parent
DEFAULT_BASE_MODEL = "stable-diffusion-v1-5/stable-diffusion-v1-5"
DEFAULT_MOTION_ADAPTER = "guoyww/animatediff-motion-adapter-v1-5-2"


def save_clip(frames, destination: Path, fps: int, size: tuple[int, int]) -> None:
    """Write a complete animation clip before replacing any previous good clip."""
    if not frames:
        raise ValueError("Animation model returned no frames.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.stem + "_generating" + destination.suffix)
    temporary.unlink(missing_ok=True)
    writer = None
    try:
        writer = imageio.get_writer(
            str(temporary), fps=fps, codec="libx264", quality=8,
            macro_block_size=1, ffmpeg_log_level="error"
        )
        for frame in frames:
            if isinstance(frame, Image.Image):
                image = frame.convert("RGB")
            else:
                image = Image.fromarray(frame).convert("RGB")
            image = image.resize(size, Image.Resampling.LANCZOS)
            writer.append_data(__import__("numpy").asarray(image, dtype="uint8"))
        writer.close()
        writer = None
        if not temporary.is_file() or temporary.stat().st_size == 0:
            raise RuntimeError("Animation clip could not be written or is empty.")
        # Validate that the encoded file can be opened and contains at least one frame.
        reader = imageio.get_reader(str(temporary))
        try:
            next(iter(reader))
        except StopIteration:
            raise RuntimeError("Animation encoder produced a clip with no readable frames.")
        finally:
            reader.close()
        temporary.replace(destination)
    except BaseException:
        if writer is not None:
            try:
                writer.close()
            except Exception:
                pass
        temporary.unlink(missing_ok=True)
        raise


def build_prompt(story: dict, scene: dict) -> str:
    """Build a motion prompt while keeping the story's character design explicit."""
    bible = story.get("character_bible", [])
    if isinstance(bible, str):
        identity = bible.strip()
    elif isinstance(bible, list):
        identity = "; ".join(str(item).strip() for item in bible if str(item).strip())
    else:
        identity = ""

    camera = str(scene.get("camera_direction") or "medium cinematic tracking shot").strip()
    action = str(
        scene.get("character_motion")
        or "the character moves naturally and reacts expressively"
    ).strip()
    visual = str(scene.get("visual_prompt") or "").strip()
    style = str(
        story.get("visual_style_description")
        or story.get("visual_style")
        or "polished cinematic 3D animation with expressive dimensional forms"
    ).strip()
    action_beat = bool(scene.get("action_beat"))
    action_direction = (
        "Key action beat: build anticipation, show a readable pose, clear contact or decisive movement, "
        "then follow-through; use strong foreshortening, a clean silhouette and expressive reaction. "
        "Keep the camera move purposeful and the action physically coherent. "
        if action_beat else
        "Use restrained secondary motion and a readable, controlled performance. "
    )
    identity_block = (
        f"Character identity lock: {identity[:700]}. "
        "Keep the same face, hairstyle, body proportions, clothing and colours; "
        "do not redesign or replace the established characters. "
        if identity else
        "Keep character appearance consistent throughout this clip. "
    )
    return (
        f"Visual treatment: {style[:240]}. "
        "Create an original animated scene that follows the selected visual treatment; "
        "do not force a 3D, blocky, or game-avatar appearance when the selected style is 2D or illustrated. "
        "Use expressive character acting, clean silhouettes, coherent anatomy, cinematic composition "
        "and lighting appropriate to the chosen medium. "
        + identity_block
        + f"Scene: {visual[:520]}. "
        + f"Camera framing and movement: {camera[:140]}. "
        + f"Visible character and environment action: {action[:220]}. "
        + action_direction
        + "Animate the described action clearly across the full clip with smooth continuous motion, "
        "anticipation and follow-through where suitable, subtle secondary movement in cloth, hair, "
        "foliage or particles, stable character identity and background geometry, no sudden pose changes."
    )


def validate_story_data(story: object) -> tuple[list[dict], str]:
    """Validate story and scene structure before loading GPU models."""
    if not isinstance(story, dict):
        raise ValueError("Story file must contain a JSON object.")
    scenes = story.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Story must contain a non-empty scenes list.")
    for index, scene in enumerate(scenes, 1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {index} must be a JSON object.")
        if not str(scene.get("visual_prompt") or "").strip():
            raise ValueError(f"Scene {index} is missing visual_prompt.")
    bible = story.get("character_bible", [])
    if isinstance(bible, str):
        identity = bible.strip()
    elif isinstance(bible, list):
        identity = "; ".join(str(item).strip() for item in bible if isinstance(item, str) and item.strip())
    else:
        identity = ""
    return scenes, identity


def validate_options(frames: int, steps: int, fps: int, video_format: str) -> None:
    """Reject invalid animation settings before loading large GPU models."""
    if frames < 8 or frames > 24:
        raise ValueError("AnimateDiff frame count must be between 8 and 24.")
    if steps < 1 or steps > 50:
        raise ValueError("AnimateDiff inference steps must be between 1 and 50.")
    if fps < 1 or fps > 24:
        raise ValueError("Animation FPS must be between 1 and 24.")
    if video_format not in ("shorts", "landscape"):
        raise ValueError("Story video_format must be shorts or landscape.")


def generate(story_path: Path, base_model: str, motion_adapter: str,
             frames: int, steps: int, fps: int, seed: int) -> dict:
    story = json.loads(story_path.read_text(encoding="utf-8"))
    scenes, _identity = validate_story_data(story)
    video_format = story.get("video_format", "shorts")
    validate_options(frames, steps, fps, video_format)

    try:
        import torch
    except ImportError as exc:
        raise RuntimeError("PyTorch is unavailable. Use a Colab GPU runtime with PyTorch installed.") from exc
    if not torch.cuda.is_available():
        raise RuntimeError("AnimateDiff needs a CUDA GPU. Enable GPU in Colab.")
    try:
        from diffusers import AnimateDiffPipeline, DDIMScheduler, MotionAdapter
    except ImportError as exc:
        raise RuntimeError(
            "AnimateDiff dependencies are unavailable. Install studio/requirements-ai.txt."
        ) from exc
    frame_size = (384, 672) if video_format == "shorts" else (672, 384)

    print(f"[LUNAVIKO] Loading AnimateDiff motion adapter: {motion_adapter}", flush=True)
    adapter = MotionAdapter.from_pretrained(
        motion_adapter, torch_dtype=torch.float16, use_safetensors=True
    )
    print(f"[LUNAVIKO] Loading animation base model for {story.get('visual_style', 'cinematic_3d')}: {base_model}", flush=True)
    pipe = AnimateDiffPipeline.from_pretrained(
        base_model, motion_adapter=adapter, torch_dtype=torch.float16,
        use_safetensors=True
    )
    pipe.scheduler = DDIMScheduler.from_config(
        pipe.scheduler.config, beta_schedule="linear",
        clip_sample=False, timestep_spacing="linspace", steps_offset=1
    )
    pipe.enable_sequential_cpu_offload()
    pipe.enable_vae_slicing()
    pipe.enable_vae_tiling()
    try:
        pipe.enable_attention_slicing("max")
    except (AttributeError, TypeError):
        pass

    animation_dir = ROOT / "assets" / "animations"
    animation_dir.mkdir(parents=True, exist_ok=True)
    status = {"backend": "AnimateDiff", "generated": [], "failed": []}
    story["animation_backend"] = "AnimateDiff"
    story["animation_fps"] = fps
    story["animation_resolution"] = list(frame_size)
    story_path.write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    try:
        for index, scene in enumerate(scenes, 1):
            destination = animation_dir / f"scene{index}.mp4"
            print(f"[LUNAVIKO] Animating scene {index}/{len(scenes)}...", flush=True)
            try:
                prompt = build_prompt(story, scene)
                generator = torch.Generator(device="cpu").manual_seed(seed + index)
                result = pipe(
                    prompt=prompt,
                    negative_prompt=(
                        "flat 2D illustration, still image, frozen pose, deformed face, "
                        "extra limbs, inconsistent character, duplicate person, text, "
                        "subtitles, logo, watermark, blurry, low quality, flicker"
                    ),
                    num_frames=frames,
                    num_inference_steps=steps,
                    guidance_scale=7.0,
                    height=frame_size[1],
                    width=frame_size[0],
                    generator=generator,
                )
                clip_frames = result.frames[0]
                save_clip(clip_frames, destination, fps, frame_size)
                scene["animation"] = f"assets/animations/scene{index}.mp4"
                status["generated"].append(scene["animation"])
                story_path.write_text(
                    json.dumps(story, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8"
                )
                print(f"[LUNAVIKO] Animated clip saved: {destination}", flush=True)
                del result, clip_frames, generator
                gc.collect()
                torch.cuda.empty_cache()
            except Exception as exc:
                status["failed"].append({"scene": index, "reason": str(exc)[:500]})
                # Do not leave an old clip referenced after a failed regeneration.
                scene.pop("animation", None)
                story_path.write_text(
                    json.dumps(story, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8"
                )
                print(f"[LUNAVIKO] Scene {index} animation failed; still artwork will be used: {exc}", flush=True)
                gc.collect()
                torch.cuda.empty_cache()
    finally:
        del pipe, adapter
        gc.collect()
        torch.cuda.empty_cache()

    output_dir = ROOT / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "animation_status.json").write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"[LUNAVIKO] AnimateDiff finished: {len(status['generated'])} animated scenes, "
        f"{len(status['failed'])} fallback scenes.", flush=True
    )
    if not status["generated"]:
        raise RuntimeError("AnimateDiff generated no scene clips; the still-image renderer will be used.")
    return status


def main() -> None:
    parser = argparse.ArgumentParser(description="Animate LUNAVIKO scenes with AnimateDiff.")
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    parser.add_argument("--base-model", default=DEFAULT_BASE_MODEL)
    parser.add_argument("--motion-adapter", default=DEFAULT_MOTION_ADAPTER)
    parser.add_argument("--frames", type=int, default=16)
    parser.add_argument("--steps", type=int, default=10)
    parser.add_argument("--fps", type=int, default=8)
    parser.add_argument("--seed", type=int, default=42027)
    args = parser.parse_args()
    generate(Path(args.story), args.base_model, args.motion_adapter,
             args.frames, args.steps, args.fps, args.seed)


if __name__ == "__main__":
    main()
