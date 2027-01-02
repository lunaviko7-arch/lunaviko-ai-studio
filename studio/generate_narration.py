#!/usr/bin/env python3
"""Create offline narration audio for each story scene using eSpeak.

The generated WAV is aligned with scene timing. Requires espeak-ng or espeak
to be installed on the system; no API key, paid service, or network is used.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import tempfile
import wave
from array import array
from pathlib import Path

from voice_profiles import delivery_for_profile, index_voice_profiles, profile_for_scene

ROOT = Path(__file__).resolve().parent


def wav_info(path: Path) -> tuple[int, int, int, bytes]:
    with wave.open(str(path), "rb") as audio:
        params = (audio.getnchannels(), audio.getsampwidth(), audio.getframerate())
        frames = audio.readframes(audio.getnframes())
    return params[0], params[1], params[2], frames


def write_narration_outputs(
    output_dir: Path, samples: array, sample_rate: int, timing_data: dict
) -> tuple[Path, Path]:
    """Write and validate narration/timing files before replacing prior outputs."""
    if isinstance(sample_rate, bool) or not isinstance(sample_rate, int) or sample_rate <= 0:
        raise ValueError("Narration sample rate must be a positive integer.")
    if not isinstance(samples, array) or samples.typecode != "h" or not samples:
        raise ValueError("Narration must contain non-empty 16-bit audio samples.")
    if not isinstance(timing_data, dict):
        raise ValueError("Narration timing must be a JSON object.")

    durations = timing_data.get("scene_durations")
    if not isinstance(durations, list) or not durations:
        raise ValueError("Narration timing must contain scene durations.")
    if any(
        isinstance(value, bool) or not isinstance(value, (int, float))
        or not math.isfinite(value) or not 0 < value <= 60
        for value in durations
    ):
        raise ValueError("Narration scene durations must be between 0 and 60 seconds.")

    output_dir.mkdir(parents=True, exist_ok=True)
    narration_path = output_dir / "narration.wav"
    timing_path = output_dir / "narration_timing.json"
    wav_temp = output_dir / "narration_generating.wav"
    timing_temp = output_dir / "narration_timing_generating.json"
    wav_backup = output_dir / "narration_previous.wav"
    timing_backup = output_dir / "narration_timing_previous.json"

    for path in (wav_temp, timing_temp, wav_backup, timing_backup):
        path.unlink(missing_ok=True)

    try:
        with wave.open(str(wav_temp), "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(sample_rate)
            audio.writeframes(samples.tobytes())

        generated_timing = dict(timing_data)
        timing_temp.write_text(
            json.dumps(generated_timing, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )

        channels, width, rate, frames = wav_info(wav_temp)
        if channels != 1 or width != 2 or rate != sample_rate or not frames:
            raise RuntimeError("Generated narration WAV failed validation.")
        parsed_timing = json.loads(timing_temp.read_text(encoding="utf-8"))
        if parsed_timing != generated_timing:
            raise RuntimeError("Generated narration timing failed validation.")

        # Preserve the previous pair and roll back if either installation fails.
        had_wav = narration_path.exists()
        had_timing = timing_path.exists()
        if had_wav:
            narration_path.replace(wav_backup)
        if had_timing:
            timing_path.replace(timing_backup)
        try:
            wav_temp.replace(narration_path)
            timing_temp.replace(timing_path)
        except BaseException:
            narration_path.unlink(missing_ok=True)
            timing_path.unlink(missing_ok=True)
            if had_wav and wav_backup.exists():
                wav_backup.replace(narration_path)
            if had_timing and timing_backup.exists():
                timing_backup.replace(timing_path)
            raise
        wav_backup.unlink(missing_ok=True)
        timing_backup.unlink(missing_ok=True)
    except BaseException:
        wav_temp.unlink(missing_ok=True)
        timing_temp.unlink(missing_ok=True)
        # Backups are restored if installation was interrupted.
        if wav_backup.exists() and not narration_path.exists():
            wav_backup.replace(narration_path)
        if timing_backup.exists() and not timing_path.exists():
            timing_backup.replace(timing_path)
        raise

    return narration_path, timing_path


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
    scene_seconds = float(story.get("scene_duration_seconds", 4))
    sample_rate = None
    combined = array("h")
    durations = []
    voice_profiles = index_voice_profiles(story)
    voice_cast_used = {}

    with tempfile.TemporaryDirectory(prefix="lunaviko_tts_") as temp_dir:
        for index, scene in enumerate(scenes, start=1):
            caption = str(scene.get("narration") or scene.get("caption") or "").strip()
            if not caption:
                caption = " "
            wav_path = Path(temp_dir) / f"scene_{index}.wav"
            profile = profile_for_scene(scene, voice_profiles)
            pitch, profile_speed = delivery_for_profile(profile)
            speed = min(220, max(90, round(args.speed * profile_speed / 155)))
            speaker_id = str(scene.get("speaker_id") or "narrator")
            voice_cast_used[speaker_id] = {
                "voice": args.voice, "pitch": pitch, "speed_wpm": speed,
                "profile_applied": profile is not None,
            }
            subprocess.run(
                [engine, "-v", args.voice, "-p", str(pitch), "-s", str(speed), "-w", str(wav_path), caption],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True
            )
            channels, sample_width, rate, raw = wav_info(wav_path)
            if channels != 1 or sample_width != 2:
                raise RuntimeError("Unexpected eSpeak WAV format; expected mono 16-bit PCM.")
            if sample_rate is None:
                sample_rate = rate
            if rate != sample_rate:
                raise RuntimeError("eSpeak returned inconsistent sample rates.")

            scene_samples = array("h")
            scene_samples.frombytes(raw)
            spoken_seconds = len(scene_samples) / rate
            segment_seconds = max(scene_seconds, spoken_seconds + 0.35)
            target_samples = int(round(segment_seconds * rate))
            if len(scene_samples) < target_samples:
                scene_samples.extend([0] * (target_samples - len(scene_samples)))
            else:
                scene_samples = scene_samples[:target_samples]
            combined.extend(scene_samples)
            durations.append(segment_seconds)
            print(f"Scene {index}: narration {spoken_seconds:.1f}s; scene {segment_seconds:.1f}s")

    if sample_rate is None:
        raise RuntimeError("Narration audio was not generated.")

    narration_path, timing_path = write_narration_outputs(
        output_dir,
        combined,
        sample_rate,
        {
            "scene_durations": durations,
            "voice": args.voice,
            "engine": Path(engine).name,
            "voice_profiles": voice_profiles,
            "voice_cast_used": voice_cast_used,
            "voice_casting": "per-scene eSpeak delivery profile when speaker_id is present; base voice remains selected by --voice",
        },
    )
    print(f"Narration saved: {narration_path}")
    print(f"Scene timing saved: {timing_path}")
    print("Voice is synthetic and may sound robotic; review before use.")


if __name__ == "__main__":
    main()
