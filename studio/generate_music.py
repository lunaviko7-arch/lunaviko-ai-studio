#!/usr/bin/env python3
"""Create a gentle, original ambient music bed offline with simple synthesis.

This is algorithmically composed background audio, not an existing song or
AI music service. It uses no API, subscription, or external audio files.
"""
from __future__ import annotations

import argparse
import json
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
SAMPLE_RATE = 22050

# A simple original four-chord progression in C major / A minor.
CHORDS = [
    (130.81, 164.81, 196.00),  # C
    (110.00, 130.81, 164.81),  # Am
    (87.31, 110.00, 130.81),   # F
    (98.00, 123.47, 146.83),   # G
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a soft original ambient music bed.")
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    parser.add_argument("--out-dir", default=str(ROOT / "output"))
    args = parser.parse_args()

    story = json.loads(Path(args.story).read_text(encoding="utf-8"))
    scenes = story.get("scenes", [])
    if not scenes:
        raise SystemExit("No scenes found in story.json.")

    output_dir = Path(args.out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    timing_path = output_dir / "narration_timing.json"
    durations = None
    if timing_path.is_file():
        try:
            durations = json.loads(timing_path.read_text(encoding="utf-8")).get("scene_durations")
            if not isinstance(durations, list) or len(durations) != len(scenes):
                durations = None
        except (OSError, ValueError, TypeError):
            durations = None
    if durations is None:
        durations = [float(story.get("scene_duration_seconds", 4))] * len(scenes)

    segments = []
    for index, duration in enumerate(durations):
        count = max(1, int(round(float(duration) * SAMPLE_RATE)))
        t = np.arange(count, dtype=np.float32) / SAMPLE_RATE
        chord = CHORDS[index % len(CHORDS)]
        pad = (
            np.sin(2 * np.pi * chord[0] * t)
            + 0.72 * np.sin(2 * np.pi * chord[1] * t)
            + 0.58 * np.sin(2 * np.pi * chord[2] * t)
            + 0.18 * np.sin(2 * np.pi * chord[0] * 2 * t)
        ) / 2.48
        fade = min(0.8, float(duration) / 3)
        envelope = np.ones(count, dtype=np.float32)
        fade_count = max(1, int(fade * SAMPLE_RATE))
        ramp = np.linspace(0.0, 1.0, fade_count, dtype=np.float32)
        envelope[:fade_count] = ramp
        envelope[-fade_count:] = np.minimum(envelope[-fade_count:], ramp[::-1])
        slow_breath = 0.88 + 0.12 * np.sin(2 * np.pi * 0.12 * t)
        segments.append((pad * envelope * slow_breath * 0.32).astype(np.float32))

    music = np.concatenate(segments)
    music = np.clip(music, -0.9, 0.9)
    pcm = (music * 32767).astype("<i2")
    output = output_dir / "background_music.wav"
    with wave.open(str(output), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(SAMPLE_RATE)
        audio.writeframes(pcm.tobytes())
    print(f"Original ambient music saved: {output}")
    print("This is a simple synthesized background bed; review its sound before use.")


if __name__ == "__main__":
    main()
