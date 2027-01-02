#!/usr/bin/env python3
"""Opt-in local Whisper transcription check for narration/subtitle review."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def clean(text: str) -> str:
    """Normalize text without discarding letters from non-Latin scripts."""
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(
        "".join(character if character.isalnum() else " " for character in normalized).split()
    )


def load_story(path: Path) -> dict:
    try:
        story = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Cannot read story JSON at {path}: {exc}") from exc
    if not isinstance(story, dict):
        raise SystemExit("Story JSON must contain an object.")
    scenes = story.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise SystemExit("Story JSON must contain a non-empty 'scenes' list.")
    if any(not isinstance(scene, dict) for scene in scenes):
        raise SystemExit("Every story scene must be a JSON object.")
    return story


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Transcribe narration locally with faster-whisper."
    )
    parser.add_argument("--audio", default=str(ROOT / "output" / "narration.wav"))
    parser.add_argument("--out-dir", default=None, help="Directory for whisper_validation.json (defaults to the audio directory).")
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    parser.add_argument("--out-dir", default=str(ROOT / "output"),
                        help="Directory for whisper_validation.json (independent of audio location).")
    parser.add_argument("--model", choices=("tiny", "base", "small", "medium"), default="tiny")
    parser.add_argument("--language", default="en",
                        help="Whisper language code, e.g. en, hi, ta; use auto to detect.")
    args = parser.parse_args()

    audio = Path(args.audio)
    if not audio.is_file() or audio.stat().st_size == 0:
        raise SystemExit(f"Narration WAV is missing or empty: {audio}")
    story = load_story(Path(args.story))
    scenes = story["scenes"]
    expected = " ".join(
        str(scene.get("narration") or scene.get("caption") or "").strip()
        for scene in scenes
    ).strip()
    if not expected:
        raise SystemExit("Story contains no narration or caption text to validate.")

    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise SystemExit(
            "Optional Whisper dependency missing. Install studio/requirements-optional.txt."
        ) from exc

    print(f"Loading Whisper model '{args.model}'. First use may download model files.")
    model = WhisperModel(args.model, device="cpu", compute_type="int8",
                          local_files_only=args.local_files_only)
    language = None if args.language.casefold() == "auto" else args.language
    segments, info = model.transcribe(str(audio), language=language, vad_filter=True)
    rows = [
        {"start": round(segment.start, 3), "end": round(segment.end, 3),
         "text": segment.text.strip()}
        for segment in segments
    ]
    transcript = " ".join(row["text"] for row in rows).strip()
    expected_clean = clean(expected)
    transcript_clean = clean(transcript)
    # Empty normalized strings must never compare as a successful match.
    text_match = bool(expected_clean and transcript_clean and expected_clean == transcript_clean)
    expected_clean, transcript_clean = clean(expected), clean(transcript)
    comparable = bool(expected_clean and transcript_clean)
    report = {
        "engine": "faster-whisper",
        "model": args.model,
        "requested_language": args.language,
        "detected_language": info.language,
        "duration_seconds": round(info.duration, 3),
        "segments": rows,
        "expected_text": expected,
        "transcript": transcript,
        "text_match": text_match,
        "comparison": "unicode_alphanumeric_casefold_exact",
        "note": (
            "Transcription is an approximate review aid; listen to the audio and check "
            "subtitles manually. A text match is not proof of audio quality."
        ),
    }
    output_dir = Path(args.out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / "whisper_validation.json"
    target.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(f"Whisper report: {target}")
    print(f"Exact normalized text match: {text_match} (manual listening remains required)")


if __name__ == "__main__":
    main()
