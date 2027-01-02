#!/usr/bin/env python3
"""Optional HyperFrames renderer for timed scene cards and caption overlays.

HyperFrames renders scene cards and captions, then muxes available narration and music.
"""
from __future__ import annotations
import argparse
import html
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HYPERFRAMES_VERSION = os.environ.get("LUNAVIKO_HYPERFRAMES_VERSION", "0.10.85")

def node_version_supported(version: str) -> bool:
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", version.strip())
    if not match:
        return False
    major, minor, _patch = map(int, match.groups())
    return (major, minor) >= (22, 19)

def validate_scene_durations(values, expected_count: int):
    if not isinstance(values, list) or len(values) != expected_count:
        return None
    result = []
    for value in values:
        if isinstance(value, bool):
            return None
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(number) or not 0 < number <= 60:
            return None
        result.append(number)
    return result

def validate_resolution(value):
    if (not isinstance(value, (list, tuple)) or len(value) != 2
            or any(isinstance(v, bool) or not isinstance(v, int) for v in value)):
        raise SystemExit("Story resolution must contain two integer dimensions.")
    width, height = value
    if width < 2 or height < 2 or width % 2 or height % 2:
        raise SystemExit("Story resolution dimensions must be positive even integers.")
    return width, height

def validate_fps(value):
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 120:
        raise SystemExit("--fps must be an integer from 1 to 120.")
    return value

def _run(command, *, timeout, env=None):
    return subprocess.run(command, check=True, timeout=timeout, env=env,
                          capture_output=True, text=True)


def mux_audio(video: Path, output: Path, ffmpeg: str, narration: Path, music: Path, *, timeout: int = 180) -> None:
    """Mix available narration/music into a rendered video using an atomic output."""
    sources = [path for path in (narration, music) if path.is_file() and path.stat().st_size > 0]
    if not sources:
        raise RuntimeError("No narration or music WAV exists for audio muxing.")
    temporary = output.with_name(output.stem + ".audio.tmp.mp4")
    temporary.unlink(missing_ok=True)
    command = [ffmpeg, "-y", "-i", str(video)]
    for source in sources:
        command.extend(["-i", str(source)])
    command.extend(["-map", "0:v:0"])
    if narration.is_file() and narration.stat().st_size > 0 and music.is_file() and music.stat().st_size > 0:
        audio_filter = (
            "[1:a]volume=1.0[voice];"
            "[2:a]volume=0.16[music];"
            "[voice][music]amix=inputs=2:duration=longest:dropout_transition=2,"
            "apad[aout]"
        )
    elif narration.is_file() and narration.stat().st_size > 0:
        audio_filter = "[1:a]apad[aout]"
    else:
        # Music-only renders should remain background-level, not full narration volume.
        audio_filter = "[1:a]volume=0.16,apad[aout]"
    command.extend(["-filter_complex", audio_filter, "-map", "[aout]"])
    # apad lets the finite video determine the output duration. Without it,
    # -shortest can truncate a video when its narration/music ends early.
    command.extend(["-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(temporary)])
    try:
        subprocess.run(command, check=True, timeout=timeout, capture_output=True, text=True)
        if not temporary.is_file() or temporary.stat().st_size == 0:
            raise RuntimeError("FFmpeg produced no usable audio-mixed MP4.")
        temporary.replace(output)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def validate_output_metadata(metadata: dict, width: int, height: int, *,
                             expected_duration: float | None = None,
                             expect_audio: bool = False) -> None:
    """Reject final renders whose streams, dimensions, or duration are invalid."""
    if not isinstance(metadata, dict) or not isinstance(metadata.get("streams"), list):
        raise RuntimeError("FFprobe returned an invalid stream report.")
    streams = metadata["streams"]
    video = next((stream for stream in streams
                  if isinstance(stream, dict) and stream.get("codec_type") == "video"), None)
    if video is None:
        raise RuntimeError("Final HyperFrames output has no video stream.")
    if video.get("width") != width or video.get("height") != height:
        raise RuntimeError("Final HyperFrames output dimensions do not match the requested resolution.")
    if expect_audio and not any(
        isinstance(stream, dict) and stream.get("codec_type") == "audio"
        for stream in streams
    ):
        raise RuntimeError("Final HyperFrames output is missing its expected audio stream.")
    try:
        duration = float(metadata.get("format", {}).get("duration", 0))
    except (AttributeError, TypeError, ValueError):
        duration = 0.0
    if not math.isfinite(duration) or duration <= 0:
        raise RuntimeError("Final HyperFrames output has an invalid duration.")
    if expected_duration is not None:
        tolerance = max(1.0, expected_duration * 0.02)
        if not math.isfinite(expected_duration) or expected_duration <= 0 or abs(duration - expected_duration) > tolerance:
            raise RuntimeError("Final HyperFrames output duration changed unexpectedly during audio muxing.")

def gsap_timeline_markup() -> str:
    """Return HyperFrames' seekable, paused GSAP timeline for scenes and captions."""
    return """<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
<script>
window.__timelines = window.__timelines || {};
const timeline = gsap.timeline({ paused: true });
document.querySelectorAll(".scene").forEach((element) => {
  const start = Number(element.dataset.start || 0);
  const duration = Number(element.dataset.duration || 1);
  const transition = Math.min(0.4, duration * 0.25);
  timeline.fromTo(
    element,
    { autoAlpha: 0, scale: 1.025 },
    { autoAlpha: 1, scale: 1, duration: transition, ease: "power2.out" },
    start
  );
  if (duration > transition) {
    timeline.to(
      element,
      { autoAlpha: 0, duration: transition, ease: "power1.in" },
      Math.max(start, start + duration - transition)
    );
  }
});
const compositionDuration = Number(document.querySelector("#root")?.dataset.duration || 0);
if (compositionDuration > 0) {
  timeline.to({}, { duration: compositionDuration }, 0);
}
document.querySelectorAll(".caption").forEach((element) => {
  const start = Number(element.dataset.start || 0);
  const duration = Number(element.dataset.duration || 1);
  timeline.fromTo(
    element,
    { autoAlpha: 0, y: 32 },
    { autoAlpha: 1, y: 0, duration: 0.42, ease: "power3.out" },
    start + 0.10
  );
  if (duration > 0.55) {
    timeline.to(
      element,
      { autoAlpha: 0, y: -8, duration: 0.16, ease: "power1.in" },
      Math.max(start + 0.10, start + duration - 0.16)
    );
  }
});
window.__timelines.main = timeline;
</script>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build and render an optional HyperFrames composition.")
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    parser.add_argument("--out-dir", default=str(ROOT / "output"))
    parser.add_argument("--fps", type=int, default=None)
    args = parser.parse_args()

    story_path = Path(args.story).resolve()
    try:
        story = json.loads(story_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Cannot read story JSON: {exc}") from exc
    if not isinstance(story, dict) or not isinstance(story.get("scenes"), list) or not story["scenes"]:
        raise SystemExit("Story JSON must contain a non-empty scenes list.")
    scenes = story["scenes"]
    if any(not isinstance(scene, dict) for scene in scenes):
        raise SystemExit("Every story scene must be an object.")

    node, npx = shutil.which("node"), shutil.which("npx")
    if not node or not npx:
        raise SystemExit("HyperFrames needs Node.js 22.19+ and npm/npx installed.")
    version = subprocess.run([node, "--version"], capture_output=True, text=True, check=True).stdout.strip()
    if not node_version_supported(version):
        raise SystemExit(f"HyperFrames requires Node.js 22.19+; found {version}.")
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise SystemExit("HyperFrames requires both FFmpeg and FFprobe on PATH.")
    fps = validate_fps(args.fps if args.fps is not None else story.get("fps", 24))
    width, height = validate_resolution(story.get("resolution", [720, 1280]))
    try:
        default_duration = float(story.get("scene_duration_seconds", 4))
    except (TypeError, ValueError):
        raise SystemExit("scene_duration_seconds must be a finite positive number.") from None
    if isinstance(story.get("scene_duration_seconds", 4), bool) or not math.isfinite(default_duration) or default_duration <= 0:
        raise SystemExit("scene_duration_seconds must be a finite positive number.")

    output = Path(args.out_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    project = output / "hyperframes_project"
    if project.exists():
        shutil.rmtree(project)
    assets = project / "assets"
    assets.mkdir(parents=True)
    timing_path = output / "narration_timing.json"
    durations = None
    if timing_path.is_file():
        try:
            timing = json.loads(timing_path.read_text(encoding="utf-8"))
            durations = validate_scene_durations(timing.get("scene_durations") if isinstance(timing, dict) else None, len(scenes))
        except (OSError, json.JSONDecodeError):
            durations = None

    cursor, clips = 0.0, []
    for index, scene in enumerate(scenes, 1):
        image_rel = str(scene.get("image", f"assets/scenes/scene{index}.png"))
        source = Path(image_rel)
        image_path = (story_path.parent / source).resolve()
        if not image_path.is_file():
            image_path = (ROOT / source).resolve()
        if not image_path.is_file():
            raise SystemExit(f"Scene {index} image missing: {image_rel}")
        target = assets / f"scene_{index}{image_path.suffix.lower()}"
        shutil.copy2(image_path, target)
        duration = durations[index - 1] if durations else default_duration
        caption = html.escape(str(scene.get("caption", "")), quote=True)
        # Start each incoming image slightly early so GSAP can crossfade it
        # over the outgoing image without a blank interval. Captions keep their
        # original narration-aligned timings.
        transition_overlap = min(0.4, duration * 0.25) if index > 1 else 0.0
        image_start = max(0.0, cursor - transition_overlap)
        image_duration = duration + transition_overlap
        clips.append(
            f'<img id="scene-{index}" class="clip scene" src="assets/{target.name}" alt="Scene {index}" '
            f'data-start="{image_start:.3f}" data-duration="{image_duration:.3f}" data-track-index="0">'
        )
        if caption:
            clips.append(
                f'<div id="caption-{index}" class="clip caption" data-track-kind="captions" '
                f'data-start="{cursor:.3f}" data-duration="{duration:.3f}" data-track-index="2">{caption}</div>'
            )
        cursor += duration

    gsap_markup = gsap_timeline_markup()
    html_doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width={width}, height={height}">
<title>LUNAVIKO HyperFrames Draft</title><style>
*{{box-sizing:border-box}}html,body{{margin:0;background:#090d1c;color:white}}
#root{{position:relative;width:{width}px;height:{height}px;overflow:hidden;background:#090d1c}}
.scene{{position:absolute;z-index:1;inset:0;width:100%;height:100%;object-fit:cover;opacity:0}}
.caption{{position:absolute;z-index:3;left:8%;right:8%;bottom:9%;padding:1.1em .8em;text-align:center;
font:800 clamp(28px,5vw,68px)/1.15 system-ui,sans-serif;color:white;text-shadow:0 3px 8px #000;opacity:0}}
</style></head><body><div id="root" data-composition-id="main" data-start="0"
data-duration="{cursor:.3f}" data-width="{width}" data-height="{height}">
{''.join(clips)}</div>{gsap_markup}</body></html>"""
    (project / "index.html").write_text(html_doc, encoding="utf-8")

    destination = output / "lunaviko_hyperframes.mp4"
    temporary = output / "lunaviko_hyperframes.tmp.mp4"
    temporary.unlink(missing_ok=True)
    env = os.environ.copy()
    env.update({"HYPERFRAMES_NO_UPDATE_CHECK": "1", "HYPERFRAMES_SKIP_SKILLS": "1",
                "HYPERFRAMES_NO_TELEMETRY": "1"})
    package = f"hyperframes@{HYPERFRAMES_VERSION}"
    doctor = _run([npx, "--yes", package, "doctor", "--json"], timeout=240, env=env)
    try:
        doctor_report = json.loads(doctor.stdout)
    except json.JSONDecodeError:
        raise RuntimeError("HyperFrames doctor did not return valid JSON.") from None
    if not doctor_report.get("renderReady", False):
        raise SystemExit("HyperFrames doctor reports renderReady=false; install/configure Chrome, FFmpeg, FFprobe and required system resources.")
    _run([npx, "--yes", package, "lint", str(project)], timeout=180, env=env)
    _run([npx, "--yes", package, "render", str(project), "--output", str(temporary),
          "--fps", str(fps)], timeout=1800, env=env)
    if not temporary.is_file() or temporary.stat().st_size == 0:
        raise RuntimeError("HyperFrames returned without a non-empty MP4.")
    probe = _run([ffprobe, "-v", "error", "-show_entries", "stream=codec_type,width,height",
                  "-show_entries", "format=duration", "-of", "json", str(temporary)],
                 timeout=30, env=env)
    metadata = json.loads(probe.stdout)
    streams = metadata.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    duration = float(metadata.get("format", {}).get("duration", 0))
    if not video or video.get("width") != width or video.get("height") != height or not math.isfinite(duration) or duration <= 0:
        temporary.unlink(missing_ok=True)
        raise RuntimeError("HyperFrames MP4 failed FFprobe dimension/duration validation.")
    narration = output / "narration.wav"
    music = output / "background_music.wav"
    if narration.is_file() or music.is_file():
        mux_audio(temporary, destination, ffmpeg, narration, music)
        temporary.unlink(missing_ok=True)
    else:
        temporary.replace(destination)
        print("No narration/music WAV found; output has no audio track.")
    final_probe = _run([ffprobe, "-v", "error", "-show_entries", "stream=codec_type,width,height",
                        "-show_entries", "format=duration", "-of", "json", str(destination)], timeout=30, env=env)
    try:
        final_meta = json.loads(final_probe.stdout)
        validate_output_metadata(
            final_meta, width, height,
            expected_duration=duration,
            expect_audio=(narration.is_file() and narration.stat().st_size > 0)
                         or (music.is_file() and music.stat().st_size > 0),
        )
        # Metadata checks are not enough: decode the complete final file as a
        # final corruption check after muxing, not just the silent render.
        _run([ffmpeg, "-v", "error", "-i", str(destination), "-f", "null", "-"], timeout=300, env=env)
    except (json.JSONDecodeError, RuntimeError, subprocess.SubprocessError, OSError):
        destination.unlink(missing_ok=True)
        raise
    print(f"HyperFrames draft rendered and validated: {destination}")

if __name__ == "__main__":
    main()
