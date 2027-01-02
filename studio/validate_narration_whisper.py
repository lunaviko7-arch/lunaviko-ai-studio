#!/usr/bin/env python3
"""Opt-in local Whisper transcription check for narration/subtitle review."""
from __future__ import annotations
import argparse
import json
import os
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")
import tempfile
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def clean(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return " ".join("".join(ch if ch.isalnum() else " " for ch in normalized).split())

def load_story(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Cannot read story JSON at {path}: {exc}") from exc
    if not isinstance(value, dict) or not isinstance(value.get("scenes"), list) or not value["scenes"]:
        raise SystemExit("Story JSON must be an object containing a non-empty scenes list.")
    if any(not isinstance(scene, dict) for scene in value["scenes"]):
        raise SystemExit("Every story scene must be an object.")
    return value

def atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\\n")
            stream.flush()
            os.fsync(stream.fileno())
        Path(name).replace(path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise

def main() -> None:
    parser = argparse.ArgumentParser(description="Transcribe narration locally with faster-whisper.")
    parser.add_argument("--audio", default=str(ROOT / "output" / "narration.wav"))
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    parser.add_argument("--out-dir", default=None, help="Report directory; defaults to the audio directory.")
    parser.add_argument("--model", choices=("tiny", "base", "small", "medium"), default="tiny")
    parser.add_argument("--language", default="en", help="Language code or auto.")
    parser.add_argument("--local-files-only", action="store_true", help="Use cached model files only; do not download.")
    args = parser.parse_args()
    audio = Path(args.audio)
    if not audio.is_file() or audio.stat().st_size == 0:
        raise SystemExit(f"Narration WAV is missing or empty: {audio}")
    scenes = load_story(Path(args.story))["scenes"]
    expected = " ".join(str(s.get("narration") or s.get("caption") or "").strip() for s in scenes).strip()
    if not expected:
        raise SystemExit("Story contains no narration or caption text to validate.")
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise SystemExit("Optional Whisper dependency missing. Install studio/requirements-optional.txt.") from exc
    model = WhisperModel(args.model, device="cpu", compute_type="int8", local_files_only=args.local_files_only)
    language = None if args.language.casefold() == "auto" else args.language
    segments, info = model.transcribe(str(audio), language=language, vad_filter=False)
    rows = [{"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip()} for s in segments]
    transcript = " ".join(row["text"] for row in rows).strip()
    a, b = clean(expected), clean(transcript)
    comparable = bool(a and b)
    report = {
        "engine": "faster-whisper", "model": args.model,
        "requested_language": args.language, "detected_language": info.language,
        "duration_seconds": round(info.duration, 3), "segments": rows,
        "expected_text": expected, "transcript": transcript,
        "text_match": (a == b) if comparable else None,
        "text_comparison": "unicode_alphanumeric_casefold_exact" if comparable else "not_comparable",
        "note": "Approximate review aid only. Listen to the audio and check subtitles manually."
    }
    target_dir = Path(args.out_dir) if args.out_dir else audio.parent
    target = target_dir / "whisper_validation.json"
    atomic_json(target, report)
    print(f"Whisper report: {target}")
    print(f"Exact normalized text match: {report['text_match']} (manual listening remains required)")

if __name__ == "__main__":
    main()
