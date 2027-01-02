#!/usr/bin/env python3
"""Generate each story scene with Stable Diffusion using Hugging Face Diffusers.

Needs a CUDA GPU in Colab for practical use. Downloads open model weights;
no paid inference API is called. Review the model licence before monetisation.
"""
from __future__ import annotations

import argparse
import gc
import json
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent
DEFAULT_MODEL = "stable-diffusion-v1-5/stable-diffusion-v1-5"


def make_pipeline(model_id: str):
    try:
        import torch
        from diffusers import StableDiffusionPipeline
    except ImportError as exc:
        raise RuntimeError(
            "AI image dependencies are missing. Install studio/requirements-ai.txt first."
        ) from exc
    if not torch.cuda.is_available():
        raise RuntimeError(
            "AI image generation needs a CUDA GPU. In Colab choose Runtime > Change runtime type > GPU, "
            "then rerun the notebook. No procedural image will be mislabeled as AI output."
        )
    print(f"Loading AI image model: {model_id}")
    pipe = StableDiffusionPipeline.from_pretrained(
        model_id, torch_dtype=torch.float16, use_safetensors=True
    )
    # Sequential offload is slower but supports lower-memory Colab GPUs.
    pipe.enable_sequential_cpu_offload()
    pipe.set_progress_bar_config(disable=False)
    return pipe


def portrait_canvas(image: Image.Image, video_format: str) -> Image.Image:
    if video_format == "shorts":
        return ImageOps.fit(image.convert("RGB"), (720, 1280), method=Image.Resampling.LANCZOS)
    width, height = 1280, 720
    background = ImageOps.fit(image.convert("RGB"), (width, height)).filter(
        ImageFilter.GaussianBlur(28)
    )
    foreground = ImageOps.contain(image.convert("RGB"), (480, height))
    x = (width - foreground.width) // 2
    y = (height - foreground.height) // 2
    background.paste(foreground, (x, y))
    return background


def build_prompt(story: dict, scene: dict) -> str:
    """Build an image prompt with the story's shared character identity guide."""
    bible = story.get("character_bible", [])
    if isinstance(bible, str):
        bible_text = bible.strip()
    elif isinstance(bible, list):
        bible_text = "; ".join(str(item).strip() for item in bible if str(item).strip())
    else:
        bible_text = ""

    visual = str(scene.get("visual_prompt", "")).strip()
    identity = (
        f" MAIN CHARACTER IDENTITY LOCK: {bible_text[:900]}."
        if bible_text else ""
    )
    return (
        "premium stylized 3D game-cinematic frame, original expressive blocky game-avatar characters, "
        "articulated square-rounded heads, torsos, arms and legs, expressive faces, "
        "distinctive original clothing, detailed fabric and believable 3D materials, "
        "cinematic composition, rich environmental detail, volumetric lighting, "
        "depth of field, beautiful colour grading, physically based 3D rendering. "
        "Preserve the exact established character face, hairstyle, body proportions, outfit, "
        "and colour palette described in the identity guide; do not redesign characters. "
        "Show one clear physical action with readable silhouette."
        + identity + " Scene details: " + visual
    )


def save_scene_image_atomic(image: Image.Image, target: Path) -> Path:
    """Install a complete scene PNG without damaging a previous good image."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.stem + "_generating" + target.suffix)
    temporary.unlink(missing_ok=True)
    try:
        image.save(temporary, format="PNG")
        if not temporary.is_file() or temporary.stat().st_size == 0:
            raise RuntimeError("AI artwork encoder produced an empty scene image.")
        temporary.replace(target)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return target


def generate(story_path: Path, model_id: str = DEFAULT_MODEL,
             steps: int = 20, seed: int = 2027) -> list[Path]:
    story = json.loads(story_path.read_text(encoding="utf-8"))
    scenes = story.get("scenes", [])
    if not scenes:
        raise ValueError("Story contains no scenes.")
    video_format = story.get("video_format", "shorts")
    if video_format not in ("shorts", "landscape"):
        raise ValueError("Story video_format must be shorts or landscape.")

    pipe = make_pipeline(model_id)
    output_paths = []
    output_size = (512, 768)
    negative = (
        "text, subtitles, letters, watermark, logo, extra limbs, deformed hands, "
        "duplicate characters, blurry, low quality, inconsistent character design"
    )
    try:
        for index, scene in enumerate(scenes, 1):
            prompt = str(scene.get("visual_prompt", "")).strip()
            if not prompt:
                raise ValueError(f"Scene {index} has no visual_prompt.")
            full_prompt = build_prompt(story, scene)
            generator = __import__("torch").Generator(device="cuda").manual_seed(seed + index)
            print(f"Generating AI artwork {index}/{len(scenes)}")
            result = pipe(
                prompt=full_prompt,
                negative_prompt=negative,
                width=output_size[0],
                height=output_size[1],
                num_inference_steps=steps,
                guidance_scale=7.0,
                generator=generator
            )
            image = portrait_canvas(result.images[0], video_format)
            target = ROOT / scene.get("image", f"assets/scenes/scene{index}.png")
            save_scene_image_atomic(image, target)
            output_paths.append(target)
            print(f"Saved AI scene: {target.relative_to(ROOT)}")
            del result, image, generator
            gc.collect()
            __import__("torch").cuda.empty_cache()
    finally:
        del pipe
        gc.collect()
        __import__("torch").cuda.empty_cache()

    # Record which image model produced the scene files for review provenance.
    story["generation_mode"] = "ai"
    story["image_model"] = model_id
    story_path.write_text(
        json.dumps(story, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )
    return output_paths


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate LUNAVIKO scene artwork with AI.")
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--steps", type=int, default=20)
    parser.add_argument("--seed", type=int, default=2027)
    args = parser.parse_args()
    generate(Path(args.story), args.model, args.steps, args.seed)


if __name__ == "__main__":
    main()
