#!/usr/bin/env python3
"""Command-line tools for LUNAVIKO Creative Director foundations."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from creative_director import (
    build_audio_timeline, build_editable_timeline, creative_review,
    generate_tone_sfx, search_openverse, build_environment_keyframes,
    apply_canon_update,
)
from advanced_media import build_viseme_events, inspect_media, mix_audio_tracks, phonemize_words_with_espeak, review_openverse_rights


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(data, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="LUNAVIKO Creative Director tools")
    commands = parser.add_subparsers(dest="command", required=True)

    sfx = commands.add_parser("sfx", help="Generate an original procedural WAV sound effect")
    sfx.add_argument("--kind", choices=("ui_tone", "soft_whoosh", "footstep", "stylized_impact", "magic_chime"), required=True)
    sfx.add_argument("--output", type=Path, required=True)
    sfx.add_argument("--duration", type=float, default=0.25)

    discover = commands.add_parser("openverse", help="Search Openverse; save candidates for manual rights review")
    discover.add_argument("--query", required=True)
    discover.add_argument("--media-type", choices=("audio", "images"), default="audio")
    discover.add_argument("--output", type=Path, required=True)

    audio = commands.add_parser("audio-timeline", help="Map frame-indexed cues to seconds")
    audio.add_argument("--events", type=Path, required=True)
    audio.add_argument("--fps", type=int, required=True)
    audio.add_argument("--output", type=Path, required=True)

    review = commands.add_parser("review", help="Create an advisory creative review report")
    review.add_argument("--shot-plan", type=Path, required=True)
    review.add_argument("--audio-events", type=Path)
    review.add_argument("--output", type=Path, required=True)

    environment = commands.add_parser("environment", help="Validate and map environment changes to frames")
    environment.add_argument("--changes", type=Path, required=True)
    environment.add_argument("--fps", type=int, required=True)
    environment.add_argument("--duration", type=float, required=True)
    environment.add_argument("--output", type=Path, required=True)

    canon = commands.add_parser("canon-update", help="Review a proposed story-universe canon update")
    canon.add_argument("--canon", type=Path, required=True)
    canon.add_argument("--update", type=Path, required=True)
    canon.add_argument("--approve-conflicts", action="store_true")
    canon.add_argument("--output", type=Path, required=True)

    export = commands.add_parser("export-otio", help="Export an editable multi-track OTIO JSON timeline")
    export.add_argument("--project", type=Path, required=True)
    export.add_argument("--output", type=Path, required=True)

    visemes = commands.add_parser("visemes", help="Create timestamped viseme cues from aligned word/phoneme JSON")
    visemes.add_argument("--words", type=Path, required=True)
    visemes.add_argument("--fps", type=int, default=24)
    visemes.add_argument("--duration", type=float, required=True)
    visemes.add_argument("--phonemize", action="store_true", help="Use local eSpeak NG to estimate phoneme sequence within each timed word.")
    visemes.add_argument("--output", type=Path, required=True)

    inspector = commands.add_parser("inspect-media", help="Run objective video/audio/subtitle quality checks")
    inspector.add_argument("--video", type=Path, required=True)
    inspector.add_argument("--subtitles", type=Path)
    inspector.add_argument("--output", type=Path, required=True)

    rights = commands.add_parser("rights-review", help="Assess known licence constraints; creator approval remains mandatory")
    rights.add_argument("--candidate", type=Path, required=True)
    rights.add_argument("--non-commercial", action="store_true")
    rights.add_argument("--no-modifications", action="store_true")
    rights.add_argument("--creator-approved", action="store_true")
    rights.add_argument("--output", type=Path, required=True)

    mixer = commands.add_parser("mix-audio", help="Mix narration, music and frame-timed effect assets")
    mixer.add_argument("--video", type=Path, required=True)
    mixer.add_argument("--narration", type=Path)
    mixer.add_argument("--music", type=Path)
    mixer.add_argument("--effects", type=Path, help="JSON array of {asset,start_seconds,gain_db}")
    mixer.add_argument("--duration", type=float)
    mixer.add_argument("--output", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "sfx":
            path = generate_tone_sfx(args.output, kind=args.kind, duration=args.duration)
            print(f"Procedural SFX written: {path}")
        elif args.command == "openverse":
            candidates = search_openverse(args.query, media_type=args.media_type)
            _write_json({"query": args.query, "results": candidates,
                         "note": "Candidates are not approved; verify each licence and attribution before use."},
                        args.output)
            print(f"Saved {len(candidates)} Openverse candidates for rights review: {args.output}")
        elif args.command == "audio-timeline":
            _write_json(build_audio_timeline(_read_json(args.events), args.fps), args.output)
            print(f"Frame-accurate audio timeline saved: {args.output}")
        elif args.command == "review":
            cues = _read_json(args.audio_events) if args.audio_events else None
            report = creative_review(_read_json(args.shot_plan), audio_events=cues)
            _write_json(report, args.output)
            print(f"Advisory creative review saved: {args.output} ({report['status']})")
        elif args.command == "environment":
            changes = _read_json(args.changes)
            result = build_environment_keyframes(changes, fps=args.fps, duration_seconds=args.duration)
            _write_json({"keyframes": result}, args.output)
            print(f"Environment keyframes saved: {args.output}")
        elif args.command == "canon-update":
            merged = apply_canon_update(_read_json(args.canon), _read_json(args.update),
                                        approve_conflicts=args.approve_conflicts)
            _write_json(merged, args.output)
            print(f"Approved canon snapshot saved: {args.output}")
        elif args.command == "visemes":
            words = _read_json(args.words)
            if args.phonemize:
                words = phonemize_words_with_espeak(words)
            cues = build_viseme_events(words, fps=args.fps, duration_seconds=args.duration)
            _write_json({"fps": args.fps, "duration_seconds": args.duration, "events": cues}, args.output)
            print(f"Viseme cues saved: {args.output} ({len(cues)} events)")
        elif args.command == "inspect-media":
            report = inspect_media(args.video, subtitles=args.subtitles)
            _write_json(report, args.output)
            print(f"Media inspection saved: {args.output} ({report['status']})")
        elif args.command == "rights-review":
            report = review_openverse_rights(
                _read_json(args.candidate), commercial_use=not args.non_commercial,
                modifications=not args.no_modifications, creator_approved=args.creator_approved,
            )
            _write_json(report, args.output)
            print(f"Rights review saved: {args.output} (eligible={report['eligible_for_requested_use']})")
        elif args.command == "mix-audio":
            effects = _read_json(args.effects) if args.effects else []
            path = mix_audio_tracks(args.video, args.output, narration=args.narration,
                                    music=args.music, effects=effects, duration=args.duration)
            print(f"Mixed video saved: {path}")
        elif args.command == "export-otio":
            path = build_editable_timeline(_read_json(args.project), args.output)
            print(f"Editable OTIO timeline saved: {path}")
    except (OSError, ValueError, TypeError, RuntimeError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
