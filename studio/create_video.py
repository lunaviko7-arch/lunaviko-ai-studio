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
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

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


def motion_frame(
    image: Image.Image, progress: float, scene_index: int,
    camera_direction: str = ""
) -> Image.Image:
    """Create a deliberate cinematic camera move with varied shot language."""
    width, height = image.size
    try:
        progress = float(progress)
    except (TypeError, ValueError, OverflowError):
        progress = 0.0
    if not math.isfinite(progress):
        progress = 0.0
    progress = max(0.0, min(1.0, progress))
    camera = str(camera_direction).lower().replace("_", " ").replace("-", " ")
    if any(word in camera for word in ("orbit", "arc", "circular")):
        preset = "orbit"
    elif any(word in camera for word in ("pull back", "dolly out", "zoom out", "retreat")):
        preset = "pull"
    elif any(word in camera for word in ("push in", "dolly in", "zoom in", "approach", "focus reveal")):
        preset = "push"
    elif any(word in camera for word in ("tracking left", "pan left", "move left", "leftward")):
        preset = "left"
    elif any(word in camera for word in ("tracking right", "pan right", "move right", "rightward")):
        preset = "right"
    elif any(word in camera for word in ("descending", "crane down", "tilt down", "fall")):
        preset = "fall"
    elif any(word in camera for word in ("ascending", "crane up", "tilt up", "rise")):
        preset = "rise"
    else:
        preset = ("push", "pull", "left", "right", "rise", "fall", "orbit")[scene_index % 7]
    eased = progress * progress * (3.0 - 2.0 * progress)
    if preset == "pull":
        zoom = 1.105 - 0.075 * eased
    elif preset == "orbit":
        zoom = 1.105 + 0.018 * math.sin(progress * math.pi * 2)
    else:
        zoom = 1.035 + 0.075 * eased
    enlarged = image.resize(
        (round(width * zoom), round(height * zoom)), Image.Resampling.LANCZOS
    )
    max_x = max(0, enlarged.width - width)
    max_y = max(0, enlarged.height - height)
    if preset == "left":
        x = round(max_x * (1.0 - eased))
    elif preset == "right":
        x = round(max_x * eased)
    else:
        x = round(max_x * (0.5 + 0.42 * math.sin(progress * math.pi - math.pi / 2)))
    if preset == "rise":
        y = round(max_y * (1.0 - eased))
    elif preset == "fall":
        y = round(max_y * eased)
    else:
        y = round(max_y * (0.5 + 0.28 * math.sin(progress * math.pi - math.pi / 2)))
    frame = enlarged.crop((x, y, x + width, y + height))
    angle = 0.65 * math.sin(progress * math.pi * 2) if preset == "orbit" else 0.0
    if angle:
        frame = frame.rotate(angle, resample=Image.Resampling.BICUBIC)
    return frame


def anime_action_frame(
    image: Image.Image, progress: float, scene_index: int,
    intensity: float = 0.45, impact: bool = False
) -> Image.Image:
    """Add original, restrained anime-action accents without copying a franchise look."""
    try:
        progress = float(progress)
        intensity = float(intensity)
    except (TypeError, ValueError, OverflowError):
        progress, intensity = 0.0, 0.0
    if not math.isfinite(progress):
        progress = 0.0
    if not math.isfinite(intensity):
        intensity = 0.0
    progress = max(0.0, min(1.0, progress))
    intensity = max(0.0, min(1.0, intensity))
    if intensity <= 0:
        return image.convert("RGB")

    width, height = image.size
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    cx = width * (0.50 + 0.08 * math.sin(scene_index * 1.7))
    cy = height * (0.44 + 0.06 * math.cos(scene_index * 1.3))
    line_alpha = int(24 + 62 * intensity)
    reach = math.hypot(width, height) * 0.72
    # The phase drifts across the shot so streaks feel like motion, not a static overlay.
    phase = (progress - 0.5) * 0.34
    pulse = 0.82 + 0.18 * math.sin(progress * math.tau * 2)
    line_alpha = int(line_alpha * pulse)
    for ray in range(32):
        angle = (math.tau * ray / 32) + scene_index * 0.11 + phase
        inner = 0.22 + (ray % 4) * 0.035
        outer = 0.72 + (ray % 3) * 0.045
        x1 = cx + math.cos(angle) * reach * inner
        y1 = cy + math.sin(angle) * reach * inner
        x2 = cx + math.cos(angle) * reach * outer
        y2 = cy + math.sin(angle) * reach * outer
        colour = (235, 246, 255, line_alpha) if ray % 3 else (255, 211, 74, line_alpha)
        draw.line((x1, y1, x2, y2), fill=colour, width=max(1, round(min(width, height) / 420)))

    vignette_alpha = int(38 * intensity)
    band = max(2, int(min(width, height) * 0.045))
    for inset in range(band):
        alpha = int(vignette_alpha * (1 - inset / band))
        draw.rectangle((inset, inset, width - 1 - inset, height - 1 - inset),
                       outline=(3, 7, 18, alpha), width=1)

    # Give the action treatment a crisp, saturated grade without crushing shadows.
    base = ImageEnhance.Contrast(image.convert("RGB")).enhance(1.10 + 0.08 * intensity)
    base = ImageEnhance.Color(base).enhance(1.08 + 0.12 * intensity)
    if impact:
        flash_strength = max(0.0, 1.0 - abs(progress - 0.52) / 0.075)
        if flash_strength:
            # Brief, deterministic impact jolt; no random frame-to-frame jitter.
            shake = flash_strength * intensity
            dx = round(math.sin(scene_index + 1) * 7 * shake)
            dy = round(math.cos(scene_index + 1) * 5 * shake)
            base = base.transform(
                image.size, Image.Transform.AFFINE,
                (1, 0, dx, 0, 1, dy),
                resample=Image.Resampling.BICUBIC,
                fillcolor=(5, 8, 18),
            )
            flash_alpha = int(105 * flash_strength * intensity)
            flash = Image.new("RGBA", image.size, (230, 245, 255, flash_alpha))
            overlay = Image.alpha_composite(overlay, flash)

    return Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")


def caption_frame(image: Image.Image, caption: str, progress: float = 0.0) -> Image.Image:
    """Render bold word-highlighted captions inside safe margins, even for long words."""
    frame = image.convert("RGBA")
    width, height = frame.size
    words = str(caption).split()
    if not words:
        return frame.convert("RGB")

    overlay = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    max_line_width = max(1, int(width * 0.84))
    base_size = max(18, min(76, height // 27))
    minimum_size = max(12, min(24, height // 55))
    lines: list[list[tuple[str, int, bool]]] = []
    font = load_font(base_size, True)
    space_width = draw.textlength(" ", font=font)

    # Reduce type size until the caption fits in at most three balanced lines.
    for font_size in range(base_size, minimum_size - 1, -2):
        font = load_font(font_size, True)
        space_width = draw.textlength(" ", font=font)
        candidate_lines: list[list[tuple[str, int, bool]]] = [[]]
        line_width = 0.0
        for word_index, word in enumerate(words):
            chunks: list[str] = []
            chunk = ""
            for character in word:
                proposed = chunk + character
                if chunk and draw.textlength(proposed, font=font) > max_line_width:
                    chunks.append(chunk)
                    chunk = character
                else:
                    chunk = proposed
            if chunk:
                chunks.append(chunk)

            for chunk_index, part in enumerate(chunks):
                part_width = draw.textlength(part, font=font)
                has_space = bool(candidate_lines[-1]) and chunk_index == 0
                needed = part_width + (space_width if has_space else 0)
                if candidate_lines[-1] and line_width + needed > max_line_width:
                    candidate_lines.append([])
                    line_width = 0.0
                    has_space = False
                    needed = part_width
                candidate_lines[-1].append((part, word_index, has_space))
                line_width += needed
        lines = candidate_lines
        if len(lines) <= 3:
            break

    # Keep captions compact; signal omitted overflow rather than drawing off-screen.
    if len(lines) > 3:
        lines = lines[:3]
        last_line = lines[-1]
        if last_line:
            part, word_index, has_space = last_line[-1]
            ellipsis = "…"
            while part and draw.textlength(part + ellipsis, font=font) > max_line_width:
                part = part[:-1]
            last_line[-1] = (part + ellipsis, word_index, has_space)

    try:
        progress = float(progress)
    except (TypeError, ValueError, OverflowError):
        progress = 0.0
    if not math.isfinite(progress):
        progress = 0.0
    progress = max(0.0, min(1.0, progress))
    active_word = min(len(words) - 1, int(progress * len(words)))
    line_height = max(1, int(font_size * 1.22))
    total_height = len(lines) * line_height
    y = max(0, min(height - line_height, int(height * 0.72 - total_height / 2)))

    for line in lines:
        widths = [draw.textlength(part, font=font) for part, _index, _space in line]
        line_width = sum(widths) + space_width * sum(1 for _part, _index, has_space in line if has_space)
        x = max(0, (width - line_width) / 2)
        for (part, word_index, has_space), part_width in zip(line, widths):
            if has_space:
                x += space_width
            fill = (255, 211, 74, 255) if word_index == active_word else (255, 255, 255, 255)
            draw.text(
                (round(x), y), part, font=font, fill=fill,
                stroke_width=max(1, font_size // 13), stroke_fill=(12, 12, 18, 255)
            )
            x += part_width
        y += line_height
    return Image.alpha_composite(frame, overlay).convert("RGB")

def load_animation_frames(path: Path) -> list[Image.Image]:
    """Read a generated scene clip once so the main renderer can sample it efficiently."""
    if not path.is_file():
        return []
    frames: list[Image.Image] = []
    reader = None
    read_error = None
    try:
        reader = imageio.get_reader(str(path))
        for array in reader:
            frames.append(Image.fromarray(np.asarray(array)).convert("RGB"))
    except Exception as exc:
        # Decoder backends can raise different exception types while yielding frames.
        read_error = exc
    finally:
        if reader is not None:
            try:
                reader.close()
            except Exception as exc:
                if read_error is None:
                    read_error = exc
    if read_error is not None:
        print(f"Could not read animation clip {path}; using still art: {read_error}")
        return []
    return frames


def sample_animation(frames: list[Image.Image], progress: float) -> Image.Image:
    """Ping-pong a short motion clip and blend adjacent frames for smooth 24-fps output."""
    if not frames:
        raise ValueError("No animation frames supplied.")
    if len(frames) == 1:
        return frames[0].copy()
    span = len(frames) - 1
    position = max(0.0, min(1.0, progress)) * (2 * span)
    if position > span:
        position = 2 * span - position
    lower = int(position)
    upper = min(span, lower + 1)
    fraction = position - lower
    if fraction <= 0:
        return frames[lower].copy()
    return Image.blend(frames[lower], frames[upper], fraction)


def validate_render_config(config: dict) -> tuple[int, int, int, float, float, list[dict]]:
    """Validate render settings before opening an output file or starting FFmpeg."""
    if not isinstance(config, dict):
        raise ValueError("Story configuration must be a JSON object.")
    resolution = config.get("resolution", [1080, 1920])
    if (not isinstance(resolution, (list, tuple)) or len(resolution) != 2
            or any(isinstance(value, bool) or not isinstance(value, int) or value <= 0
                   for value in resolution)):
        raise ValueError("Resolution must contain two positive integers: [width, height].")
    width, height = resolution

    try:
        fps_value = config.get("fps", 24)
        if isinstance(fps_value, bool) or int(fps_value) != float(fps_value):
            raise ValueError
        fps = int(fps_value)
        duration = float(config.get("scene_duration_seconds", 4))
        transition_seconds = float(config.get("transition_seconds", 0.35))
    except (TypeError, ValueError, OverflowError):
        raise ValueError("FPS, scene duration, and transition duration must be numeric.") from None

    if not 1 <= fps <= 60:
        raise ValueError("FPS must be between 1 and 60.")
    if not math.isfinite(duration) or not 0 < duration <= 60:
        raise ValueError("Scene duration must be greater than 0 and at most 60 seconds.")
    if not math.isfinite(transition_seconds) or not 0 <= transition_seconds <= duration / 2:
        raise ValueError("Transition duration must be between 0 and half the scene duration.")

    scenes = config.get("scenes", [])
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Add at least one scene to story.json.")
    if any(not isinstance(scene, dict) for scene in scenes):
        raise ValueError("Every scene must be a JSON object.")
    return width, height, fps, duration, transition_seconds, scenes


def validate_scene_durations(values: object, scene_count: int) -> list[float] | None:
    """Return valid per-scene timings, or None when the timing file is unusable."""
    if not isinstance(values, list) or len(values) != scene_count:
        return None
    if any(isinstance(value, bool) for value in values):
        return None
    try:
        durations = [float(value) for value in values]
    except (TypeError, ValueError, OverflowError):
        return None
    if any(not math.isfinite(value) or not 0 < value <= 60 for value in durations):
        return None
    return durations


def load_scene_timing(timing_path: Path, scene_count: int) -> list[float] | None:
    """Read optional narration timing safely; malformed files use default timing."""
    if not timing_path.is_file():
        return None
    try:
        timing_data = json.loads(timing_path.read_text(encoding="utf-8"))
        if not isinstance(timing_data, dict):
            return None
        return validate_scene_durations(timing_data.get("scene_durations"), scene_count)
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def render(config_path: Path, output_path: Path) -> None:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    width, height, fps, duration, transition_seconds, scenes = validate_render_config(config)

    timing_path = output_path.parent / "narration_timing.json"
    timing = load_scene_timing(timing_path, len(scenes))

    transition_frames = 0
    output_path.parent.mkdir(parents=True, exist_ok=True)
    render_path = output_path.with_name(output_path.stem + "_rendering" + output_path.suffix)
    muxed_path = output_path.with_name(output_path.stem + "_audio.mp4")
    for temporary_path in (render_path, muxed_path):
        if temporary_path.exists():
            temporary_path.unlink()
    try:
        writer = imageio.get_writer(
            str(render_path), fps=fps, codec="libx264", quality=8,
            macro_block_size=1, ffmpeg_log_level="error"
        )
    except BaseException:
        # Encoder startup can leave a partial temporary file before raising.
        render_path.unlink(missing_ok=True)
        raise
    render_failed = False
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

            animation_path = ROOT / scene.get("animation", "")
            animation_frames = load_animation_frames(animation_path) if scene.get("animation") else []

            for frame_index in range(frames_per_scene):
                progress = frame_index / max(1, frames_per_scene - 1)
                if animation_frames:
                    animated = sample_animation(animation_frames, progress)
                    moving = motion_frame(cover(animated, (width, height)), progress, index, scene.get("motion_preset") or scene.get("camera_direction", ""))
                else:
                    moving = motion_frame(background, progress, index, scene.get("motion_preset") or scene.get("camera_direction", ""))
                if config.get("visual_style") == "anime_action":
                    moving = anime_action_frame(
                        moving, progress, index,
                        intensity=0.9 if scene.get("action_beat") else 0.45,
                        impact=bool(scene.get("action_beat")),
                    )
                current = caption_frame(moving, str(scene.get("caption", "")), progress)
                if frame_index < transition_frames:
                    alpha = (frame_index + 1) / (transition_frames + 1)
                    if previous is None:
                        current = Image.blend(Image.new("RGB", (width, height), "black"),
                                              current, alpha)
                    else:
                        current = Image.blend(previous, current, alpha)
                writer.append_data(np.asarray(current, dtype=np.uint8))
            previous = current
    except BaseException:
        render_failed = True
        raise
    finally:
        try:
            writer.close()
        except BaseException:
            render_path.unlink(missing_ok=True)
            raise
        if render_failed:
            # Close may flush or recreate a partial file; remove it afterwards.
            render_path.unlink(missing_ok=True)
    if not render_path.is_file() or render_path.stat().st_size == 0:
        render_path.unlink(missing_ok=True)
        raise RuntimeError("Video renderer produced no usable output; previous video was preserved.")
    narration_path = output_path.parent / "narration.wav"
    music_path = output_path.parent / "background_music.wav"
    if narration_path.is_file() or music_path.is_file():
        try:
            # Locate FFmpeg inside the fallback guard: even discovery can fail.
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
            command = [ffmpeg, "-y", "-i", str(render_path)]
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
            subprocess.run(
                command, check=True, stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE, timeout=120
            )
            if not muxed_path.is_file() or muxed_path.stat().st_size == 0:
                raise RuntimeError("FFmpeg produced no usable audio-muxed video.")
            muxed_path.replace(output_path)
        except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
            muxed_path.unlink(missing_ok=True)
            print(f"Could not add audio; keeping the silent video. Reason: {exc}")
            render_path.replace(output_path)
        else:
            # Cleanup is deliberately outside the mux-failure handler: a cleanup
            # error must never replace a successfully muxed video with silent output.
            try:
                render_path.unlink(missing_ok=True)
            except OSError as exc:
                print(f"Could not remove temporary silent render: {exc}")
            if narration_path.is_file() and music_path.is_file():
                print("Narration and original ambient music mixed into the video.")
            elif narration_path.is_file():
                print("Narration added to the video.")
            else:
                print("Original ambient music added to the video.")
    else:
        print("No audio files found; keeping the video silent.")
        render_path.replace(output_path)
    print(f"Video created: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a portrait or landscape story video with gentle motion.")
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    parser.add_argument("--output", default=str(ROOT / "output" / "lunaviko_short.mp4"))
    args = parser.parse_args()
    render(Path(args.story), Path(args.output))


if __name__ == "__main__":
    main()
