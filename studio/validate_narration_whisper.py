#!/usr/bin/env python3
"""Opt-in local Whisper transcription check for narration/subtitle review."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def clean(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()

def main() -> None:
    parser = argparse.ArgumentParser(description="Transcribe narration locally with faster-whisper.")
    parser.add_argument("--audio", default=str(ROOT / "output" / "narration.wav"))
    parser.add_argument("--story", default=str(ROOT / "story.json"))
    parser.add_argument("--model", choices=("tiny", "base", "small", "medium"), default="tiny")
    parser.add_argument("--language", default="en")
    args = parser.parse_args()
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise SystemExit("Optional Whisper dependency missing. Install studio/requirements-optional.txt.") from exc
    audio = Path(args.audio)
    if not audio.is_file() or audio.stat().st_size == 0:
        raise SystemExit("Narration WAV is missing or empty.")
    story = json.loads(Path(args.story).read_text(encoding="utf-8"))
    expected = " ".join(str(s.get("narration") or s.get("caption") or "")
                        for s in story.get("scenes", []))
    print(f"Loading Whisper model '{args.model}'. First use may download model files.")
    model = WhisperModel(args.model, device="cpu", compute_type="int8")
    segments, info = model.transcribe(str(audio), language=args.language, vad_filter=True)
    rows = [{"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip()}
            for s in segments]
    transcript = " ".join(row["text"] for row in rows)
    report = {
        "engine": "faster-whisper", "model": args.model, "language": info.language,
        "duration_seconds": round(info.duration, 3), "segments": rows,
        "expected_text": expected, "transcript": transcript,
        "text_match": clean(expected) == clean(transcript),
        "note": "Transcription is an approximate review aid; listen to the audio and check subtitles manually."
    }
    target = audio.parent / "whisper_validation.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Whisper report: {target}")
    print(f"Exact normalized text match: {report['text_match']} (manual listening remains required)")

if __name__ == "__main__":
    main()
