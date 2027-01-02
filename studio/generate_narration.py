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


def write_narration_outputs(output_dir: Path, samples: array, sample_rate: int, timing_data: dict) -> tuple[Path, Path]:
    """Write validated narration and timing files via temporary siblings."""
    if sample_rate <= 0 or not samples:
        raise ValueError("Narration must contain audio samples and a valid sample rate.")
    if not isinstance(timing_data, dict):
        raise ValueError("Narration timing must be a JSON object.")
    durations = timing_data.get("scene_durations")
    if not isinstance(durations, list) or not durations:
        raise ValueError("Narration timing must contain scene durations.")
    if any(not isinstance(value, (int, float)) or isinstance(value, bool)
           or not 0 < value <= 60 for value in durations):
        raise ValueError("Narration scene durations must be between 0 and 60 seconds.")

    output_dir.mkdir(parents=True, exist_ok=True)
    timing_data = {
        "sample_rate": sample_rate,
        "scene_durations": durations,
        "total_duration_seconds": len(combined) / sample_rate,
        "voice": args.voice,
        "engine": Path(engine).name
    }
    narration_path, timing_path = write_narration_outputs(
        output_dir, combined, sample_rate, timing_data
    )
    print(f"Narration saved: {narration_path}")
    print(f"Scene timing saved: {timing_path}")
    print("Voice is synthetic and may sound robotic; review before use.")


if __name__ == "__main__":
    main()
