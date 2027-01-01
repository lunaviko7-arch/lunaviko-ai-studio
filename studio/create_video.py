#!/usr/bin/env python3
"""Create a vertical story video from scene images and captions.

This starter uses local assets only. It does not call paid APIs or publish videos.
If a scene image is missing, a simple illustrated placeholder is generated.
"""
from __future__ import annotations

import argparse
import json
import math
import textwrap
from pathlib import Path

import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def placeholder(size: tuple[int, int], index: int, title: str) -> Image.Image:
    """Make a clean gradient-style background when no scene art is supplied."""
    width, height = size
    top = np.array([18 + index * 7, 28 + index * 4, 65 + index * 8], dtype=np.float32)
    bottom = np.array([75 + index * 5, 42 + index * 3, 105 + index * 4], dtype=np.float32)
    pixels = np.zeros((height, width, 3), dtype=np.uint8)
    for y in range(height):
        amount = y / max(1, height - 1)
        pixels[y, :, :] = (top * (1 - amount) + bottom * amount).clip(0, 255)
    image = Image.fromarray(pixels, "RGB")
    draw = ImageDraw.Draw(image)
    # Decorative stars are deterministic so repeated renders are consistent.
    for n in range(32):
        x = (n * 137 + index * 71) % width
        y = (n * 223 + index * 113) % (height * 3 // 4)
        radius = 2 + (n % 3)
        draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=(245, 235, 190))
    draw.text((width // 2, height // 3), title, font=load_font(42, True),
              fill="white", anchor="mm", align="center", stroke_width=2,
              stroke_fill=(20, 20, 35))
    return image


def cover(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    width, height = size
    image = image.convert("RGB")
    scale = max(width / image.width, height / image.height)
    resized = image.resize((math.ceil(image.width * scale),
                            math.ceil(image.height * scale)), Image.Resampling.LANCZOS)
    left = (resized.width - width) // 2
    top = (resized.height - height) // 2
    return resized.crop((left, top, left + width, top + height))


def caption_frame(image: Image.Image, caption: str) -> Image.Image:
    frame = image.convert("RGBA")
    width, height = frame.size
    overlay = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = load_font(max(30, width // 22), True)
    max_chars = max(18, width // 23)
    lines = textwrap.wrap(caption, width=max_chars)
    lines = lines[:4]
    line_height = max(42, width // 18)
    box_height = line_height * len(lines) + 70
    y0 = height - box_height - 90
    draw.rounded_rectangle((48, y0, width - 48, height - 55),
                           radius=28, fill=(5, 8, 20, 190),
                           outline=(255, 255, 255, 90), width=2)
    y = y0 + 30
    for line in lines:
        draw.text((width // 2, y), line, font=font, fill=(255, 255, 255, 255),
                  anchor="mt", align="center", stroke_width=1,
                  stroke_fill=(0, 0, 0, 180))
        y += line_height
    return Image.alpha_composite(frame, overlay).convert("RGB")


def render(config_path: Path, output_path: Path) -> None:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    width, height = config.get("resolution", [1080, 1920])
    fps = int(config.get("fps", 24))
    duration = float(config.get("scene_duration_seconds", 4))
    scenes = config.get("scenes", [])
    if not scenes:
        raise ValueError("Add at least one scene to story.json.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    writer = imageio.get_writer(
        str(output_path), fps=fps, codec="libx264", quality=8,
        macro_block_size=1, ffmpeg_log_level="error"
    )
    try:
        for index, scene in enumerate(scenes):
            image_path = ROOT / scene.get("image", "")
            if image_path.is_file():
                background = cover(Image.open(image_path), (width, height))
            else:
                background = placeholder((width, height), index, config.get("title", "LUNAVIKO"))
            frame = caption_frame(background, str(scene.get("caption", "")))
            array = np.asarray(frame, dtype=np.uint8)
            for _ in range(max(1, int(fps * duration))):
                writer.append_data(array)
    finally:
        writer.close()
    print(f"Video created: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a vertical story video.")
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    parser.add_argument("--output", default=str(ROOT / "output" / "lunaviko_short.mp4"))
    args = parser.parse_args()
    render(Path(args.story), Path(args.output))


if __name__ == "__main__":
    main()
