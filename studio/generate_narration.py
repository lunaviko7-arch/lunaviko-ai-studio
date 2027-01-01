#!/usr/bin/env python3
"""Create offline narration audio for each story scene using eSpeak.

The generated WAV is aligned with scene timing. Requires espeak-ng or espeak
to be installed on the system; no API key, paid service, or network is used.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
import wave
from array import array
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def wav_info(path: Path) -> tuple[int, int, int, bytes]:
    with wave.open(str(path), "rb") as audio:
        params = (audio.getnchannels(), audio.getsampwidth(), audio.getframerate())
        frames = audio.readframes(audio.getnframes())
    return params[0], params[1], params[2], frames


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate offline English scene narration.")
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    parser.add_argument("--out-dir", default=str(ROOT / "output"))
    parser.add_argument("--voice", default="en-us", help="eSpeak voice name, e.g. en-us or en-gb")
    parser.add_argument("--speed", type=int, default=155, help="Speech speed in words per minute")
    args = parser.parse_args()

    engine = shutil.which("espeak-ng") or shutil.which("espeak")
    if not engine:
        raise SystemExit("No eSpeak engine found. Install espeak-ng, then run this script again.")

    story = json.loads(Path(args.story).read_text(encoding="utf-8"))
    scenes = story.get("scenes", [])
    if not scenes:
        raise SystemExit("No scenes found in story.json.")

    output_dir = Path(args.out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    # Clear stale outputs so a failed rerun cannot reuse an older voice track.
    for stale_name in ("narration.wav", "narration_timing.json"):
        stale_path = output_dir / stale_name
        if stale_path.exists():
            stale_path.unlink()
    scene_seconds = float(story.get("scene_duration_seconds", 4))
    sample_rate = None
    combined = array("h")
    durations = []

    with tempfile.TemporaryDirectory(prefix="lunaviko_tts_") as temp_dir:
        for index, scene in enumerate(scenes, start=1):
            caption = str(scene.get("narration") or scene.get("caption") or "").strip()
            if not caption:
                caption = " "
            wav_path = Path(temp_dir) / f"scene_{index}.wav"
            subprocess.run(
                [engine, "-v", args.voice, "-s", str(args.speed), "-w", str(wav_path), caption],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True
            )
            channels, sample_width, rate, raw = wav_info(wav_path)
            if channels != 1 or sample_width != 2:
                raise RuntimeError("Unexpected eSpeak WAV format; expected mono 16-bit PCM.")
            if sample_rate is None:
                sample_rate = rate
            if rate != sample_rate:
                raise RuntimeError("eSpeak returned inconsistent sample rates.")

            samples = array("h")
            samples.frombytes(raw)
            spoken_seconds = len(samples) / rate
            segment_seconds = max(scene_seconds, spoken_seconds + 0.35)
            target_samples = int(round(segment_seconds * rate))
            if len(samples) < target_samples:
                samples.extend([0] * (target_samples - len(samples)))
            else:
                samples = samples[:target_samples]
            combined.extend(samples)
            durations.append(segment_seconds)
            print(f"Scene {index}: narration {spoken_seconds:.1f}s; scene {segment_seconds:.1f}s")

    if sample_rate is None:
        raise RuntimeError("Narration audio was not generated.")

    narration_path = output_dir / "narration.wav"
    with wave.open(str(narration_path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(sample_rate)
        audio.writeframes(combined.tobytes())

    timing_path = output_dir / "narration_timing.json"
    timing_path.write_text(json.dumps({
        "sample_rate": sample_rate,
        "scene_durations": durations,
        "total_duration_seconds": len(combined) / sample_rate,
        "voice": args.voice,
        "engine": Path(engine).name
    }, indent=2) + "\n", encoding="utf-8")
    print(f"Narration saved: {narration_path}")
    print(f"Scene timing saved: {timing_path}")
    print("Voice is synthetic and may sound robotic; review before use.")


if __name__ == "__main__":
    main()
