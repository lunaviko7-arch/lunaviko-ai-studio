#!/usr/bin/env python3
"""Create a portrait or landscape story video with gentle camera motion and soft transitions.

Uses local scene images only. It does not call paid APIs or publish videos.
If a scene image is missing, a simple illustrated placeholder is generated.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import textwrap
from pathlib import Path

import imageio_ffmpeg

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


def motion_frame(image: Image.Image, progress: float, scene_index: int) -> Image.Image:
    """Apply a gentle Ken Burns-style zoom and alternating horizontal drift."""
    width, height = image.size
    zoom = 1.0 + 0.055 * progress
    enlarged = image.resize((round(width * zoom), round(height * zoom)),
                            Image.Resampling.BICUBIC)
    max_x = max(0, enlarged.width - width)
    max_y = max(0, enlarged.height - height)
    direction = 1 if scene_index % 2 == 0 else -1
    x = round(max_x * (progress if direction > 0 else 1.0 - progress))
    y = round(max_y * (0.25 + 0.5 * progress))
    return enlarged.crop((x, y, x + width, y + height))


def caption_frame(image: Image.Image, caption: str) -> Image.Image:
    frame = image.convert("RGBA")
    width, height = frame.size
    overlay = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font_size = max(30, min(60, height // 32))
    font = load_font(font_size, True)
    max_chars = max(18, width // max(16, font_size // 2))
    lines = textwrap.wrap(caption, width=max_chars)[:4]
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
    transition_seconds = float(config.get("transition_seconds", 0.35))
    scenes = config.get("scenes", [])
    if not scenes:
        raise ValueError("Add at least one scene to story.json.")
    if width <= 0 or height <= 0 or fps <= 0 or duration <= 0:
        raise ValueError("Resolution, fps, and scene duration must be positive.")

    timing_path = output_path.parent / "narration_timing.json"
    timing = None
    if timing_path.is_file():
        try:
            timing = json.loads(timing_path.read_text(encoding="utf-8")).get("scene_durations")
            if not isinstance(timing, list) or len(timing) != len(scenes):
                timing = None
        except (OSError, ValueError, TypeError):
            timing = None

    transition_frames = 0
    output_path.parent.mkdir(parents=True, exist_ok=True)
    writer = imageio.get_writer(
        str(output_path), fps=fps, codec="libx264", quality=8,
        macro_block_size=1, ffmpeg_log_level="error"
    )
    try:
        previous = None
        for index, scene in enumerate(scenes):
            print(f"Rendering scene {index + 1}/{len(scenes)}...", flush=True)
            scene_duration = float(timing[index]) if timing else duration
            frames_per_scene = max(1, math.ceil(fps * scene_duration))
            transition_frames = min(frames_per_scene // 2, max(0, int(fps * transition_seconds)))
            image_path = ROOT / scene.get("image", "")
            if image_path.is_file():
                with Image.open(image_path) as source:
                    background = cover(source, (width, height))
            else:
                background = placeholder((width, height), index, config.get("title", "LUNAVIKO"))

            for frame_index in range(frames_per_scene):
                progress = frame_index / max(1, frames_per_scene - 1)
                moving = motion_frame(background, progress, index)
                current = caption_frame(moving, str(scene.get("caption", "")))
                if frame_index < transition_frames:
                    alpha = (frame_index + 1) / (transition_frames + 1)
                    if previous is None:
                        current = Image.blend(Image.new("RGB", (width, height), "black"),
                                              current, alpha)
                    else:
                        current = Image.blend(previous, current, alpha)
                writer.append_data(np.asarray(current, dtype=np.uint8))
            previous = current
    finally:
        writer.close()
    narration_path = output_path.parent / "narration.wav"
    music_path = output_path.parent / "background_music.wav"
    if narration_path.is_file() or music_path.is_file():
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        muxed_path = output_path.with_name(output_path.stem + "_audio.mp4")
        command = [ffmpeg, "-y", "-i", str(output_path)]
        if narration_path.is_file():
            command.extend(["-i", str(narration_path)])
        if music_path.is_file():
            command.extend(["-i", str(music_path)])
        command.extend(["-map", "0:v:0"])
        if narration_path.is_file() and music_path.is_file():
            command.extend([
                "-filter_complex",
                "[1:a]volume=1.0[voice];[2:a]volume=0.16[music];"
                "[voice][music]amix=inputs=2:duration=longest:dropout_transition=2[aout]",
                "-map", "[aout]"
            ])
        else:
            command.extend(["-map", "1:a:0"])
        command.extend([
            "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart", str(muxed_path)
        ])
        try:
            subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            muxed_path.replace(output_path)
            if narration_path.is_file() and music_path.is_file():
                print("Narration and original ambient music mixed into the video.")
            elif narration_path.is_file():
                print("Narration added to the video.")
            else:
                print("Original ambient music added to the video.")
        except (OSError, subprocess.CalledProcessError) as exc:
            if muxed_path.exists():
                muxed_path.unlink()
            print(f"Could not add audio; keeping the silent video. Reason: {exc}")
    else:
        print("No audio files found; keeping the video silent.")
    print(f"Video created: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a portrait or landscape story video with gentle motion.")
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    parser.add_argument("--output", default=str(ROOT / "output" / "lunaviko_short.mp4"))
    args = parser.parse_args()
    render(Path(args.story), Path(args.output))


if __name__ == "__main__":
    main()
