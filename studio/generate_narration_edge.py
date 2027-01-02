#!/usr/bin/env python3
"""Optional online Edge TTS narration; eSpeak remains the offline fallback."""
from __future__ import annotations
import argparse, asyncio, json, subprocess, tempfile
from array import array
from pathlib import Path
import imageio_ffmpeg
from generate_narration import write_narration_outputs, wav_info
from voice_profiles import edge_delivery_for_profile, edge_voice_for_profile, index_voice_profiles, profile_for_scene

ROOT = Path(__file__).resolve().parent

async def synthesize(text: str, voice: str, rate: str, pitch: str, target: Path, timeout: float) -> None:
    try:
        import edge_tts
    except ImportError as exc:
        raise SystemExit("Optional Edge TTS dependency missing. Install studio/requirements-optional.txt.") from exc
    await asyncio.wait_for(
        edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch).save(str(target)),
        timeout=timeout,
    )

def main() -> None:
    parser = argparse.ArgumentParser(description="Generate optional Edge TTS narration.")
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    parser.add_argument("--out-dir", default=str(ROOT / "output"))
    parser.add_argument("--voice", default="en-US-AriaNeural")
    parser.add_argument("--rate", default="+0%")
    parser.add_argument("--timeout", type=float, default=45.0, help="Maximum seconds per scene TTS request.")
    args = parser.parse_args()
    if not 1 <= args.timeout <= 300:
        raise SystemExit("--timeout must be between 1 and 300 seconds.")
    try:
        story = json.loads(Path(args.story).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Cannot read story JSON: {exc}") from exc
    if not isinstance(story, dict) or not isinstance(story.get("scenes"), list):
        raise SystemExit("Story JSON must contain a scenes list.")
    scenes = story["scenes"]
    if not scenes or any(not isinstance(scene, dict) for scene in scenes):
        raise SystemExit("No scenes found in story.json.")
    output = Path(args.out_dir)
    scene_seconds = float(story.get("scene_duration_seconds", 4))
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    combined = array("h")
    durations = []
    voice_profiles = index_voice_profiles(story)
    voice_cast_used = {}
    with tempfile.TemporaryDirectory(prefix="lunaviko_edge_") as temp:
        for index, scene in enumerate(scenes, 1):
            text = str(scene.get("narration") or scene.get("caption") or "").strip()
            if not text:
                # Preserve the scene slot without making a network request for blank speech.
                silence_seconds = max(scene_seconds, 0.1)
                durations.append(silence_seconds)
                combined.extend([0] * round(silence_seconds * 24000))
                print(f"Scene {index}: no narration; inserting silence for {silence_seconds:.1f}s")
                continue
            profile = profile_for_scene(scene, voice_profiles)
            voice = edge_voice_for_profile(profile, args.voice)
            profile_rate, profile_pitch = edge_delivery_for_profile(profile)
            rate = args.rate if profile is None else profile_rate
            pitch = profile_pitch if profile is not None else "+0Hz"
            speaker_id = str(scene.get("speaker_id") or "narrator")
            voice_cast_used[speaker_id] = {"voice": voice, "rate": rate, "pitch": pitch}
            mp3 = Path(temp) / f"scene_{index}.mp3"
            wav = Path(temp) / f"scene_{index}.wav"
            asyncio.run(synthesize(text, voice, rate, pitch, mp3, args.timeout))
            subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(mp3),
                            "-ac", "1", "-ar", "24000", "-sample_fmt", "s16", str(wav)],
                           check=True, timeout=90)
            channels, width, rate, raw = wav_info(wav)
            if channels != 1 or width != 2 or rate != 24000 or not raw:
                raise RuntimeError("Edge TTS audio failed WAV validation.")
            samples = array("h"); samples.frombytes(raw)
            spoken = len(samples) / rate
            duration = max(scene_seconds, spoken + 0.35)
            target_samples = round(duration * rate)
            samples = samples[:target_samples]
            if len(samples) < target_samples:
                samples.extend([0] * (target_samples - len(samples)))
            combined.extend(samples); durations.append(duration)
            print(f"Scene {index}: Edge TTS {spoken:.1f}s; slot {duration:.1f}s")
    write_narration_outputs(output, combined, 24000, {
        "scene_durations": durations, "voice": args.voice, "engine": "edge-tts-online",
        "voice_profiles": voice_profiles, "voice_cast_used": voice_cast_used
    })
    print("Edge TTS narration saved. This service required an internet connection.")

if __name__ == "__main__":
    main()
