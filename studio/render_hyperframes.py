#!/usr/bin/env python3
"""Optional local HyperFrames renderer for timed scene cards and caption overlays."""
from __future__ import annotations
import argparse, json, shutil, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def main() -> None:
    parser = argparse.ArgumentParser(description="Build and render an optional HyperFrames composition.")
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    parser.add_argument("--out-dir", default=str(ROOT / "output"))
    parser.add_argument("--fps", type=int, default=24)
    args = parser.parse_args()
    node = shutil.which("node")
    npx = shutil.which("npx")
    if not node or not npx:
        raise SystemExit("HyperFrames needs Node.js 22.19+ and npm/npx installed.")
    version = subprocess.run([node, "--version"], capture_output=True, text=True, check=True).stdout.strip()
    try:
        major, minor, *_ = [int(part) for part in version.lstrip("v").split(".")]
    except ValueError:
        raise SystemExit(f"Could not parse Node.js version: {version}") from None
    if (major, minor) < (22, 19):
        raise SystemExit(f"HyperFrames requires Node.js 22.19+; found {version}.")
    if not shutil.which("ffmpeg"):
        raise SystemExit("HyperFrames local rendering requires FFmpeg on PATH.")
    story_path = Path(args.story)
    story = json.loads(story_path.read_text(encoding="utf-8"))
    scenes = story.get("scenes", [])
    if not scenes:
        raise SystemExit("Story contains no scenes.")
    resolution = story.get("resolution", [720, 1280])
    width, height = int(resolution[0]), int(resolution[1])
    output = Path(args.out_dir); output.mkdir(parents=True, exist_ok=True)
    project = output / "hyperframes_project"
    assets = project / "assets"; assets.mkdir(parents=True, exist_ok=True)
    timing_path = output / "narration_timing.json"
    durations = None
    if timing_path.is_file():
        try:
            timing = json.loads(timing_path.read_text(encoding="utf-8")).get("scene_durations")
            if isinstance(timing, list) and len(timing) == len(scenes):
                vals = [float(v) for v in timing]
                if all(0 < v <= 60 for v in vals): durations = vals
        except (OSError, ValueError, TypeError):
            durations = None
    default_duration = float(story.get("scene_duration_seconds", 4))
    cursor = 0.0
    clips = []
    for index, scene in enumerate(scenes, 1):
        image_rel = str(scene.get("image", f"assets/scenes/scene{index}.png"))
        image_path = (ROOT / image_rel).resolve()
        if not image_path.is_relative_to(ROOT) or not image_path.is_file():
            raise SystemExit(f"Scene {index} image missing or outside studio directory: {image_rel}")
        target = assets / f"scene_{index}{image_path.suffix.lower()}"
        shutil.copy2(image_path, target)
        duration = durations[index-1] if durations else default_duration
        caption = str(scene.get("caption", ""))
        clips.append(f'<img id="scene-{index}" class="clip scene" src="assets/{target.name}" alt="Scene {index}" data-start="{cursor:.3f}" data-duration="{duration:.3f}" data-track-index="0">')
        if caption:
            safe = (caption.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace('"',"&quot;"))
            clips.append(f'<div id="caption-{index}" class="clip caption" data-start="{cursor:.3f}" data-duration="{duration:.3f}" data-track-index="2">{safe}</div>')
        cursor += duration
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width={width},height={height}">
<title>LUNAVIKO HyperFrames Draft</title>
<style>
*{{box-sizing:border-box}}html,body{{margin:0;background:#090d1c;color:white}}
#root{{position:relative;width:{width}px;height:{height}px;overflow:hidden;background:#090d1c}}
.scene{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
.caption{{position:absolute;left:8%;right:8%;bottom:9%;padding:1.1em .8em;text-align:center;
font:800 clamp(28px,5vw,68px)/1.15 system-ui,sans-serif;color:white;
text-shadow:0 3px 8px #000,0 0 3px #000;background:linear-gradient(transparent,rgba(0,0,0,.58));
}}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{cursor:.3f}" data-width="{width}" data-height="{height}" data-no-timeline>
{''.join(clips)}
</div></body></html>
"""
    (project / "index.html").write_text(html, encoding="utf-8")
    destination = output / "lunaviko_hyperframes.mp4"
    subprocess.run([npx, "--yes", "hyperframes", "lint", str(project)], check=True, timeout=180)
    subprocess.run([npx, "--yes", "hyperframes", "render", str(project), "--output", str(destination),
                    "--fps", str(args.fps)], check=True, timeout=1800)
    if not destination.is_file() or destination.stat().st_size == 0:
        raise RuntimeError("HyperFrames returned without a non-empty MP4.")
    print(f"HyperFrames draft rendered: {destination}")
    print("This is an alternate timed-scene/caption render; inspect it against the FFmpeg version.")

if __name__ == "__main__":
    main()
