"""Audio alignment and objective media QC utilities for LUNAVIKO."""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any


def viseme_for_phoneme(token: str) -> str:
    """Map ARPABET/IPA-like phoneme labels to a compact stylized viseme set."""
    raw = str(token).strip().lower().replace("ˈ", "").replace("ˌ", "").replace("ː", "")
    ipa = {"p": "closed", "b": "closed", "m": "closed", "f": "teeth_lip", "v": "teeth_lip",
           "θ": "tongue", "ð": "tongue", "ɑ": "open", "æ": "open", "ʌ": "open",
           "ɒ": "open", "a": "open", "ɛ": "wide", "e": "wide", "ɪ": "wide", "i": "wide",
           "u": "round", "ʊ": "round", "o": "round", "ɔ": "round", "w": "round"}
    if raw in ipa:
        return ipa[raw]
    p = re.sub(r"[^A-Z]", "", str(token).upper())
    if not p:
        return "mid" if raw else "rest"
    if p in {"P", "B", "M"}:
        return "closed"
    if p in {"F", "V"}:
        return "teeth_lip"
    if p in {"TH", "DH"}:
        return "tongue"
    if p in {"AA", "AE", "AH", "AO", "AW", "AY", "A", "ɑ", "æ"}:
        return "open"
    if p in {"IY", "IH", "EY", "EH", "Y", "EE"}:
        return "wide"
    if p in {"UW", "UH", "OW", "OY", "W", "U", "O"}:
        return "round"
    return "mid"


def phonemize_words_with_espeak(words: list[dict[str, Any]], *, executable: str = "espeak-ng") -> list[dict[str, Any]]:
    """Attach IPA phone tokens to timed words using local eSpeak NG; no network required."""
    binary = shutil.which(executable)
    if not binary:
        raise ValueError(f"{executable} was not found; install eSpeak NG or provide phoneme arrays.")
    result = []
    for index, word in enumerate(words):
        if not isinstance(word, dict) or not isinstance(word.get("text"), str) or not word["text"].strip():
            raise ValueError(f"words[{index}] requires non-empty text")
        spoken = subprocess.run([binary, "-q", "--ipa=3", "--sep=_", word["text"]],
                                capture_output=True, text=True, timeout=15, check=False)
        if spoken.returncode:
            raise ValueError(f"eSpeak NG could not phonemize word {index}: {spoken.stderr[-300:]}")
        phones = [phone.strip() for phone in spoken.stdout.strip().split("_") if phone.strip()]
        if not phones:
            raise ValueError(f"eSpeak NG returned no phonemes for word {index}")
        result.append({**word, "phonemes": phones, "phonemizer": "espeak-ng",
                       "alignment": "estimated_within_word_interval"})
    return result


def build_viseme_events(words: list[dict[str, Any]], *, fps: int, duration_seconds: float) -> list[dict[str, Any]]:
    """Expand word-level timestamps and optional phoneme labels into frame cues.

    If phoneme arrays are absent, emits one conservative word-level mouth cue.
    This is a timed viseme approximation, not a forced-alignment engine.
    """
    if isinstance(fps, bool) or not isinstance(fps, int) or fps <= 0:
        raise ValueError("fps must be a positive integer")
    if not isinstance(duration_seconds, (int, float)) or isinstance(duration_seconds, bool) or not math.isfinite(duration_seconds) or duration_seconds <= 0:
        raise ValueError("duration_seconds must be positive")
    if not isinstance(words, list):
        raise ValueError("words must be a list")
    events = []
    for index, word in enumerate(words):
        if not isinstance(word, dict):
            raise ValueError(f"words[{index}] must be an object")
        start, end = word.get("start"), word.get("end")
        if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in (start, end)):
            raise ValueError(f"words[{index}] requires finite start and end timestamps")
        if start < 0 or end <= start or end > duration_seconds + 0.05:
            raise ValueError(f"words[{index}] timestamps are outside the audio duration")
        phonemes = word.get("phonemes")
        if isinstance(phonemes, list) and phonemes:
            weights = [max(1, len(str(p))) for p in phonemes]
            total = sum(weights)
            cursor = float(start)
            for p_index, (phoneme, weight) in enumerate(zip(phonemes, weights)):
                stop = end if p_index == len(phonemes) - 1 else cursor + (end - start) * weight / total
                events.append({"frame": round(cursor * fps), "end_frame": max(round(cursor * fps) + 1, round(stop * fps)),
                               "start_seconds": round(cursor, 6), "end_seconds": round(stop, 6),
                               "viseme": viseme_for_phoneme(str(phoneme)), "source_word": str(word.get("text", "")), "speaker_id": word.get("speaker_id"),
                               "alignment": "estimated_phoneme"})
                cursor = stop
        else:
            events.append({"frame": round(float(start) * fps), "end_frame": max(round(float(start) * fps) + 1, round(float(end) * fps)),
                           "start_seconds": float(start), "end_seconds": float(end),
                           "viseme": "open" if len(str(word.get("text", ""))) > 2 else "mid",
                           "source_word": str(word.get("text", "")), "speaker_id": word.get("speaker_id"), "alignment": "word_fallback"})
    return sorted(events, key=lambda item: (item["frame"], item["end_frame"]))


def inspect_media(video: str | Path, *, ffmpeg: str = "ffmpeg", ffprobe: str = "ffprobe",
                  subtitles: str | Path | None = None) -> dict[str, Any]:
    """Measure video/audio integrity and flag black/frozen/silent/clipped sections."""
    path = Path(video)
    report: dict[str, Any] = {"video": str(path), "status": "needs_review", "checks": {}, "warnings": []}
    ffmpeg_path, ffprobe_path = shutil.which(ffmpeg), shutil.which(ffprobe)
    if not path.is_file() or path.stat().st_size == 0:
        report["checks"]["file"] = {"status": "failed", "detail": "Missing or empty video"}
        return report
    report["checks"]["file"] = {"status": "passed", "size_bytes": path.stat().st_size}
    if not ffprobe_path or not ffmpeg_path:
        report["checks"]["tools"] = {"status": "unavailable"}
        report["warnings"].append("ffmpeg/ffprobe unavailable; media analysis was not run.")
        return report
    probe = subprocess.run([ffprobe_path, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                           capture_output=True, text=True, timeout=45, check=False)
    if probe.returncode:
        report["checks"]["probe"] = {"status": "failed", "detail": probe.stderr[-1200:]}
        return report
    data = json.loads(probe.stdout)
    video_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    duration = float(data.get("format", {}).get("duration", 0) or 0)
    report["metadata"] = {"duration_seconds": duration,
                          "width": video_stream.get("width") if video_stream else None,
                          "height": video_stream.get("height") if video_stream else None,
                          "video_codec": video_stream.get("codec_name") if video_stream else None,
                          "audio_codec": audio_stream.get("codec_name") if audio_stream else None,
                          "has_audio": bool(audio_stream)}
    report["checks"]["video_stream"] = {"status": "passed" if video_stream else "failed"}
    width = int(video_stream.get("width", 0)) if video_stream else 0
    height = int(video_stream.get("height", 0)) if video_stream else 0
    ratio_ok = height > 0 and width > 0 and abs((width / height) - (9 / 16)) <= 0.025
    report["checks"]["portrait"] = {"status": "passed" if ratio_ok else "warning",
                                    "expected_ratio": "9:16", "actual_ratio": round(width / height, 4) if height else None}
    report["checks"]["audio_stream"] = {"status": "passed" if audio_stream else "warning"}
    decode = subprocess.run([ffmpeg_path, "-v", "error", "-i", str(path), "-f", "null", "-"],
                            capture_output=True, text=True, timeout=180, check=False)
    report["checks"]["full_decode"] = {"status": "passed" if decode.returncode == 0 else "failed",
                                       "detail": decode.stderr[-1200:]}
    filters = "blackdetect=d=0.5:pix_th=0.10,freezedetect=n=-50dB:d=1.5"
    scan = subprocess.run([ffmpeg_path, "-hide_banner", "-i", str(path), "-vf", filters,
                           "-an", "-f", "null", "-"], capture_output=True, text=True, timeout=180, check=False)
    details = scan.stderr
    report["checks"]["visual_anomalies"] = {
        "status": "failed" if scan.returncode else ("warning" if ("black_start:" in details or "freeze_start:" in details) else "passed"),
        "black_events": len(re.findall(r"black_start:", details)),
        "freeze_events": len(re.findall(r"freeze_start:", details)),
    }
    if audio_stream:
        audio = subprocess.run([ffmpeg_path, "-hide_banner", "-i", str(path), "-vn", "-af",
                                "volumedetect", "-f", "null", "-"], capture_output=True, text=True,
                               timeout=90, check=False)
        mean = re.search(r"mean_volume:\s*(-?[\d.]+) dB", audio.stderr)
        peak = re.search(r"max_volume:\s*(-?[\d.]+) dB", audio.stderr)
        mean_db = float(mean.group(1)) if mean else None
        peak_db = float(peak.group(1)) if peak else None
        report["checks"]["audio_levels"] = {
            "status": "warning" if (mean_db is None or mean_db < -55 or (peak_db is not None and peak_db >= -0.1)) else "passed",
            "mean_volume_db": mean_db, "peak_volume_db": peak_db,
        }
    if subtitles is not None:
        srt = Path(subtitles)
        if not srt.is_file():
            report["checks"]["subtitles"] = {"status": "failed", "detail": "Subtitle file missing"}
        else:
            blocks = re.findall(r"(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})", srt.read_text(encoding="utf-8-sig"))
            def seconds(stamp: str) -> float:
                h, m, tail = stamp.split(":")
                sec, ms = tail.split(",")
                return int(h)*3600 + int(m)*60 + int(sec) + int(ms)/1000
            invalid = sum(1 for a, b in blocks if seconds(b) <= seconds(a) or seconds(b) > duration + 0.1)
            report["checks"]["subtitles"] = {"status": "passed" if blocks and invalid == 0 else "warning",
                                             "cue_count": len(blocks), "invalid_cues": invalid}
    report["status"] = "needs_review" if any(v["status"] in {"failed", "warning", "unavailable"}
                                                for v in report["checks"].values()) else "checks_passed"
    report["automated_publish_approval"] = False
    return report


def mix_audio_tracks(video: str | Path, output: str | Path, *, narration: str | Path | None = None,
                     music: str | Path | None = None, effects: list[dict[str, Any]] | None = None,
                     duration: float | None = None, ffmpeg: str = "ffmpeg") -> Path:
    """Mix narration, ducked music and timed effects without changing the source video."""
    ffmpeg_path = shutil.which(ffmpeg)
    if not ffmpeg_path:
        raise ValueError("ffmpeg executable not found")
    source, target = Path(video), Path(output)
    if not source.is_file():
        raise ValueError("input video does not exist")
    if duration is None:
        probe = shutil.which("ffprobe")
        if not probe:
            raise ValueError("ffprobe is required when mix duration is not specified")
        measured = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration",
                                   "-of", "default=noprint_wrappers=1:nokey=1", str(source)],
                                  capture_output=True, text=True, timeout=30, check=False)
        if measured.returncode:
            raise ValueError("Could not determine source video duration")
        duration = float(measured.stdout.strip())
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("duration must be a positive finite number")
    inputs = ["-i", str(source)]
    labels = []
    next_index = 1
    if narration:
        p = Path(narration)
        if not p.is_file(): raise ValueError(f"narration asset missing: {p}")
        inputs += ["-i", str(p)]
        labels.append(f"[{next_index}:a]aresample=48000,volume=1.0[narr]")
        next_index += 1
    if music:
        p = Path(music)
        if not p.is_file(): raise ValueError(f"music asset missing: {p}")
        inputs += ["-stream_loop", "-1", "-i", str(p)]
        labels.append(f"[{next_index}:a]aresample=48000,volume=0.22[music_src]")
        next_index += 1
    for i, effect in enumerate(effects or []):
        p = Path(effect.get("asset", ""))
        if not p.is_file(): raise ValueError(f"effect asset missing: {p}")
        start = float(effect.get("start_seconds", 0))
        gain = float(effect.get("gain_db", 0))
        if not math.isfinite(start) or start < 0 or start >= duration or not math.isfinite(gain):
            raise ValueError(f"effect {i} has invalid timing or gain")
        inputs += ["-i", str(p)]
        labels.append(f"[{next_index}:a]aresample=48000,volume={gain}dB,adelay={round(start*1000)}|{round(start*1000)}[fx{i}]")
        next_index += 1
    audio_labels = []
    if narration and music:
        labels.append("[music_src][narr]sidechaincompress=threshold=0.025:ratio=7:attack=15:release=280[ducked_music]")
        audio_labels.extend(["[narr]", "[ducked_music]"])
    else:
        if narration: audio_labels.append("[narr]")
        if music: audio_labels.append("[music_src]")
    audio_labels += [f"[fx{i}]" for i in range(len(effects or []))]
    if not audio_labels:
        raise ValueError("At least one audio source is required")
    target.parent.mkdir(parents=True, exist_ok=True)
    fade_start = max(0.0, duration - min(1.25, duration / 3))
    filtergraph = ";".join(labels) + ";" + "".join(audio_labels) + f"amix=inputs={len(audio_labels)}:duration=longest:normalize=0,alimiter=limit=0.95,afade=t=out:st={fade_start:.3f}:d={min(1.25,duration/3):.3f}[aout]"
    command = [ffmpeg_path, "-y", *inputs, "-filter_complex", filtergraph,
               "-map", "0:v:0", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac",
               "-b:a", "192k", "-t", f"{duration:.3f}",
               "-movflags", "+faststart", str(target)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=240, check=False)
    if result.returncode or not target.is_file() or target.stat().st_size == 0:
        target.unlink(missing_ok=True)
        raise RuntimeError("Audio mix failed: " + result.stderr[-1500:])
    return target
