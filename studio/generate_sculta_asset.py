#!/usr/bin/env python3
"""Generate a checked GLB asset and preview from a Sculta-Pipe source file."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from sculta_adapter import run_sculta_asset

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a strict-checked procedural 3D asset with Sculta.")
    parser.add_argument("--script", required=True, type=Path, help="A .sculta or .pipe source file.")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "output" / "sculta_assets")
    parser.add_argument("--unit", choices=("m", "cm", "mm", "um", "in", "ft"), default="mm")
    parser.add_argument("--binary", default=None, help="Optional path/name of the Sculta CLI.")
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args(argv)
    try:
        result = run_sculta_asset(args.script, args.output_dir, binary=args.binary,
                                  unit=args.unit, timeout=args.timeout)
    except (FileNotFoundError, ValueError, RuntimeError, OSError) as exc:
        print(f"[LUNAVIKO Sculta] {exc}", file=sys.stderr)
        return 2
    print("[LUNAVIKO Sculta] Strict model evaluation completed.")
    print(json.dumps({
        "model": str(result.model_path), "preview": str(result.preview_path),
        "report": str(result.report_path), "observation": result.observation,
    }, ensure_ascii=False, indent=2))
    print("[LUNAVIKO Sculta] Import the GLB into Blender for scene assembly and animation.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
