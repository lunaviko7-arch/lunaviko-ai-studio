#!/usr/bin/env python3
"""Command-line tools for LUNAVIKO Creative Director foundations."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from creative_director import (
    build_audio_timeline, build_editable_timeline, creative_review,
    generate_tone_sfx, search_openverse,
)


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
    discover.add_argument("--output", type=Path, required=True)

    audio = commands.add_parser("audio-timeline", help="Map frame-indexed cues to seconds")
    audio.add_argument("--events", type=Path, required=True)
    audio.add_argument("--fps", type=int, required=True)
    audio.add_argument("--output", type=Path, required=True)

    review = commands.add_parser("review", help="Create an advisory creative review report")
    review.add_argument("--shot-plan", type=Path, required=True)
    review.add_argument("--audio-events", type=Path)
    review.add_argument("--output", type=Path, required=True)

    export = commands.add_parser("export-otio", help="Export an editable multi-track OTIO JSON timeline")
    export.add_argument("--project", type=Path, required=True)
    export.add_argument("--output", type=Path, required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "sfx":
            path = generate_tone_sfx(args.output, kind=args.kind, duration=args.duration)
            print(f"Procedural SFX written: {path}")
        elif args.command == "openverse":
            candidates = search_openverse(args.query)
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
        elif args.command == "export-otio":
            path = build_editable_timeline(_read_json(args.project), args.output)
            print(f"Editable OTIO timeline saved: {path}")
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
