#!/usr/bin/env python3
"""Free, local-first creative review, motion presets, and project design memory.

The reviewer performs objective frame/audio diagnostics. It does not claim to
understand story meaning or replace watching and listening to the finished video.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageStat

ROOT = Path(__file__).resolve().parent
DEFAULT_MEMORY = ROOT / "project_memory.json"

# 56 reusable motion recipes. These are original LUNAVIKO presets inspired by
# common animation principles; this library does not bundle third-party skills.
_MOTION_NAMES = [
    "title_fade_up", "title_scale_pop", "title_soft_bounce", "title_slide_left",
    "title_slide_right", "title_reveal_mask", "title_tracking_in", "title_blur_in",
    "subtitle_fade", "subtitle_word_pop", "subtitle_line_stagger", "subtitle_slide_up",
    "chart_bar_grow", "chart_bar_stagger", "chart_line_draw", "chart_point_pop",
    "chart_donut_sweep", "chart_counter_roll", "chart_label_reveal", "chart_legend_fade",
    "explainer_icon_pop", "explainer_card_lift", "explainer_step_stagger",
    "explainer_arrow_draw", "explainer_number_pop", "explainer_split_reveal",
    "scene_push_in", "scene_pull_back", "scene_pan_left", "scene_pan_right",
    "scene_orbit_soft", "scene_parallax_layers", "scene_focus_reveal",
    "scene_crossfade", "scene_wipe_diagonal", "scene_light_sweep",
    "character_enter_left", "character_enter_right", "character_soft_land",
    "character_idle_float", "character_turn_reveal", "character_reaction_pop",
    "transition_whip_soft", "transition_zoom_blur", "transition_iris",
    "transition_dissolve", "transition_vertical_wipe", "transition_match_cut",
    "callout_pin_drop", "callout_pulse_once", "callout_bracket_draw",
    "callout_spotlight", "background_slow_drift", "background_particle_drift",
    "logo_mark_reveal", "endcard_settle",
]
MOTION_PRESETS = {
    name: {
        "duration_ms": 520 if "transition" not in name else 420,
        "easing": ("back.out" if "pop" in name or "bounce" in name or "land" in name
                   else "power2.out" if any(k in name for k in ("grow", "draw", "slide", "reveal"))
                   else "sine.inOut"),
        "principle": "short, readable movement; preserve safe margins and avoid excessive bounce",
    }
    for name in _MOTION_NAMES
}

DEFAULT_MEMORY_DATA: dict[str, Any] = {
    "version": 1,
    "brand": {
        "name": "LUNAVIKO",
        "tagline": "Stories Beyond Imagination",
        "palette": {"background": "#090D1C", "text": "#FFFFFF", "accent": "#FFD34A"},
        "fonts": {"heading": "DejaVu Sans", "body": "DejaVu Sans"},
    },
    "preferences": {
        "motion_intensity": "subtle",
        "caption_position": "lower_safe_area",
        "avoid": ["cluttered layouts", "excessive bounce", "tiny captions", "watermarks"],
        "favourites": ["clear hierarchy", "cinematic pacing", "consistent character design"],
    },
}


def load_project_memory(path: Path = DEFAULT_MEMORY) -> dict[str, Any]:
    """Load user-editable creative preferences, falling back safely to defaults."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("version") == 1:
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return json.loads(json.dumps(DEFAULT_MEMORY_DATA))


def save_project_memory(data: dict[str, Any], path: Path = DEFAULT_MEMORY) -> None:
    """Validate and atomically save the project's non-personal design preferences."""
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("Project memory must be a version 1 JSON object.")
    brand = data.get("brand")
    prefs = data.get("preferences")
    if not isinstance(brand, dict) or not isinstance(prefs, dict):
        raise ValueError("Project memory needs brand and preferences objects.")
    for section, key in ((brand, "palette"), (brand, "fonts")):
        if not isinstance(section.get(key), dict):
            raise ValueError(f"brand.{key} must be an object.")
    for key in ("avoid", "favourites"):
        if not isinstance(prefs.get(key), list) or not all(isinstance(x, str) for x in prefs[key]):
            raise ValueError(f"preferences.{key} must be a list of strings.")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def _relative_luminance(hex_color: str) -> float:
    """Return WCAG relative luminance for a #RRGGBB colour."""
    if not isinstance(hex_color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", hex_color):
        raise ValueError("Colour must be a six-digit #RRGGBB value.")
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast_ratio(first: str, second: str) -> float:
    a, b = sorted((_relative_luminance(first), _relative_luminance(second)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def audit_project_design(memory: dict[str, Any]) -> dict[str, Any]:
    """Audit editable brand settings for basic contrast and configuration issues."""
    issues: list[dict[str, str]] = []
    brand = memory.get("brand", {}) if isinstance(memory, dict) else {}
    palette = brand.get("palette", {}) if isinstance(brand, dict) else {}
    fonts = brand.get("fonts", {}) if isinstance(brand, dict) else {}
    ratios: dict[str, float] = {}
    for label, foreground, background, minimum in (
        ("body_text_on_background", "text", "background", 4.5),
        ("accent_on_background", "accent", "background", 3.0),
    ):
        try:
            ratio = _contrast_ratio(palette[foreground], palette[background])
            ratios[label] = round(ratio, 2)
            if ratio < minimum:
                issues.append({"severity": "warning", "check": label,
                               "message": f"Contrast ratio {ratio:.2f}:1 is below the {minimum:.1f}:1 target."})
        except (KeyError, TypeError, ValueError):
            issues.append({"severity": "error", "check": label,
                           "message": "Missing or invalid palette colour; expected #RRGGBB values."})
    for role in ("heading", "body"):
        if not isinstance(fonts.get(role), str) or not fonts[role].strip():
            issues.append({"severity": "error", "check": f"{role}_font",
                           "message": f"Missing {role} font name in project memory."})
    preferences = memory.get("preferences", {}) if isinstance(memory, dict) else {}
    if isinstance(preferences, dict) and preferences.get("caption_position") not in (
        "lower_safe_area", "upper_safe_area", "center"
    ):
        issues.append({"severity": "warning", "check": "caption_position",
                       "message": "Unknown caption position; renderer may use its default placement."})
    return {"status": "review" if issues else "pass", "contrast_ratios": ratios, "issues": issues}


def _parse_media(ffmpeg: str, video: Path) -> tuple[float | None, bool, str]:
    result = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(video)],
        capture_output=True, text=True, timeout=45, check=False,
    )
    details = result.stderr or result.stdout
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", details)
    duration = None
    if match:
        h, m, s = match.groups()
        duration = int(h) * 3600 + int(m) * 60 + float(s)
    return duration, bool(re.search(r"Audio:", details)), details


def _sample_frame(ffmpeg: str, video: Path, seconds: float, destination: Path) -> bool:
    result = subprocess.run(
        [ffmpeg, "-y", "-ss", f"{seconds:.3f}", "-i", str(video),
         "-frames:v", "1", "-vf", "scale=160:160:force_original_aspect_ratio=decrease",
         str(destination)],
        capture_output=True, text=True, timeout=45, check=False,
    )
    return result.returncode == 0 and destination.is_file() and destination.stat().st_size > 0


def review_video(video: Path, output: Path, sample_count: int = 8) -> dict[str, Any]:
    """Create timestamped objective checks using the bundled FFmpeg executable."""
    import imageio_ffmpeg

    video = video.resolve()
    if not video.is_file() or video.stat().st_size == 0:
        raise FileNotFoundError(f"Video is missing or empty: {video}")
    if not 2 <= sample_count <= 30:
        raise ValueError("sample_count must be between 2 and 30.")
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    duration, has_audio, probe_text = _parse_media(ffmpeg, video)
    findings: list[dict[str, Any]] = []
    sampled = 0
    previous = None

    if duration is None or duration <= 0:
        findings.append({"severity": "error", "time_seconds": 0, "check": "duration",
                         "message": "Could not read video duration; inspect the MP4 manually."})
        times = []
    else:
        times = [duration * (i + 0.5) / sample_count for i in range(sample_count)]

    with tempfile.TemporaryDirectory(prefix="lunaviko-review-") as temp:
        for index, timestamp in enumerate(times):
            frame_path = Path(temp) / f"frame_{index:02d}.jpg"
            if not _sample_frame(ffmpeg, video, timestamp, frame_path):
                findings.append({"severity": "warning", "time_seconds": round(timestamp, 2),
                                 "check": "frame_decode", "message": "Could not sample this point in the video."})
                continue
            sampled += 1
            with Image.open(frame_path) as image:
                rgb = image.convert("RGB")
                stats = ImageStat.Stat(rgb)
                mean_luma = sum(stats.mean) / 3
                variance = sum(stats.stddev) / 3
                if mean_luma < 7:
                    findings.append({"severity": "warning", "time_seconds": round(timestamp, 2),
                                     "check": "dark_frame", "message": "Sampled frame is almost entirely dark."})
                if variance < 3:
                    findings.append({"severity": "warning", "time_seconds": round(timestamp, 2),
                                     "check": "low_detail", "message": "Sampled frame has very little visual variation."})
                thumb = rgb.resize((24, 24))
                pixels = list(thumb.getdata())
                average = tuple(sum(p[c] for p in pixels) / len(pixels) for c in range(3))
                if previous is not None:
                    delta = sum(abs(average[c] - previous[c]) for c in range(3)) / 3
                    if delta > 95:
                        findings.append({"severity": "info", "time_seconds": round(timestamp, 2),
                                         "check": "large_visual_change", "message": "Large visual change between sampled points; check the cut for continuity."})
                previous = average

    if not has_audio:
        findings.append({"severity": "error", "time_seconds": 0, "check": "audio_stream",
                         "message": "No audio stream detected."})
    else:
        silence = subprocess.run(
            [ffmpeg, "-hide_banner", "-i", str(video), "-af", "silencedetect=noise=-48dB:d=2",
             "-f", "null", "-"],
            capture_output=True, text=True, timeout=180, check=False,
        )
        for match in re.finditer(r"silence_start: (\d+(?:\.\d+)?)", silence.stderr or ""):
            timestamp = float(match.group(1))
            findings.append({"severity": "warning", "time_seconds": round(timestamp, 2),
                             "check": "audio_silence", "message": "Audio silence lasting at least two seconds begins here; confirm it is intentional."})
    if sampled == 0:
        findings.append({"severity": "error", "time_seconds": 0, "check": "frame_sampling",
                         "message": "No video frames could be sampled."})

    report = {
        "reviewer": "LUNAVIKO local heuristic reviewer",
        "review_scope": "technical frame/audio diagnostics only; no semantic video understanding",
        "video": str(video),
        "duration_seconds": round(duration, 3) if duration else None,
        "audio_stream": has_audio,
        "sampled_frames": sampled,
        "sample_count_requested": sample_count,
        "project_memory": load_project_memory(),
        "design_audit": audit_project_design(load_project_memory()),
        "findings": findings,
        "manual_review_required": True,
        "note": "This report cannot judge story meaning, character consistency, lip sync, music taste, or subtitle correctness. Watch and listen to the complete export.",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.name + ".tmp")
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run free local LUNAVIKO creative checks.")
    parser.add_argument("--video", help="MP4 to review")
    parser.add_argument("--out", default=str(ROOT / "output" / "creative_review.json"))
    parser.add_argument("--samples", type=int, default=8)
    parser.add_argument("--print-motion-presets", action="store_true")
    args = parser.parse_args()
    if args.print_motion_presets:
        print(json.dumps(MOTION_PRESETS, indent=2))
        return
    if not args.video:
        parser.error("--video is required unless --print-motion-presets is used.")
    report = review_video(Path(args.video), Path(args.out), args.samples)
    print(f"Creative review: {args.out}")
    print(f"Sampled {report['sampled_frames']} frames; {len(report['findings'])} findings.")
    print("Human review is still required.")


if __name__ == "__main__":
    main()
