"""Optional Sculta bridge for checked, procedural 3D asset generation.

Sculta is additive. Blender remains responsible for character animation,
rigging, scene assembly, lighting and final video rendering.
"""
from __future__ import annotations
import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCULTA_PROJECT_URL = "https://github.com/wrong-nebula/sculta"

@dataclass(frozen=True)
class ScultaAssetResult:
    model_path: Path
    preview_path: Path
    report_path: Path
    observation: dict[str, Any]
    command: tuple[str, ...]

def find_sculta(binary: str | None = None) -> str | None:
    """Prefer the native CLI; fall back to the official Node.js/WASM launcher."""
    configured = binary or os.environ.get("SCULTA_CLI")
    if configured:
        return shutil.which(configured) or (configured if Path(configured).is_file() else None)
    return shutil.which("sculta") or shutil.which("npx")

def build_eval_command(executable: str, script_path: Path, model_path: Path,
                       preview_path: Path, unit: str = "mm") -> list[str]:
    """Build a strict Sculta eval command for native CLI or official npm/WASM."""
    prefix = ([executable, "-y", "sculta-3d"] if Path(executable).name in {"npx", "npx.cmd"}
              else [executable])
    return [*prefix, "eval", "--strict", "--critique", "--unit", unit,
            "--json", "--out", str(model_path.resolve()),
            "--render", str(preview_path.resolve()), "--view", "iso",
            str(script_path.resolve())]

def run_sculta_asset(script_path: str | Path, output_dir: str | Path, *,
                     binary: str | None = None, unit: str = "mm",
                     timeout: int = 120) -> ScultaAssetResult:
    """Generate a GLB and PNG preview, requiring Sculta's strict checks."""
    script = Path(script_path).expanduser().resolve()
    destination = Path(output_dir).expanduser().resolve()
    if not script.is_file():
        raise FileNotFoundError(f"Sculta script not found: {script}")
    if script.suffix.lower() not in {".sculta", ".pipe"}:
        raise ValueError("Sculta source must use a .sculta or .pipe extension.")
    if unit not in {"m", "cm", "mm", "um", "in", "ft"}:
        raise ValueError(f"Unsupported Sculta unit: {unit}")
    if not 1 <= int(timeout) <= 1800:
        raise ValueError("timeout must be between 1 and 1800 seconds.")
    executable = find_sculta(binary)
    if not executable:
        raise FileNotFoundError(
            "Sculta CLI and npx were not found. Install Node.js 18+ for the "
            "official zero-install npm/WASM runner, or install the native CLI "
            f"from {SCULTA_PROJECT_URL}. Existing Blender rendering is unaffected."
        )
    destination.mkdir(parents=True, exist_ok=True)
    stem = script.stem
    model_path = destination / f"{stem}.glb"
    preview_path = destination / f"{stem}.png"
    report_path = destination / f"{stem}.sculta-report.json"
    # Never let artifacts from an earlier run make a failed/incomplete export
    # look successful. These paths are this adapter's deterministic outputs.
    for artifact in (model_path, preview_path, report_path):
        try:
            artifact.unlink()
        except FileNotFoundError:
            pass
    command = build_eval_command(executable, script, model_path, preview_path, unit)
    try:
        completed = subprocess.run(command, capture_output=True, text=True,
                                   check=False, timeout=int(timeout))
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Sculta evaluation timed out after {timeout} seconds.") from exc
    except OSError as exc:
        raise RuntimeError(f"Could not start Sculta: {exc}") from exc
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "No diagnostic output.").strip()
        raise RuntimeError(
            f"Sculta rejected or failed the model (exit {completed.returncode}): {detail[:1600]}"
        )
    if not model_path.is_file() or model_path.stat().st_size == 0:
        raise RuntimeError("Sculta exited successfully but did not create a non-empty GLB.")
    if not preview_path.is_file() or preview_path.stat().st_size == 0:
        raise RuntimeError("Sculta exited successfully but did not create a non-empty PNG preview.")
    try:
        observation = json.loads(completed.stdout)
    except (TypeError, json.JSONDecodeError):
        observation = {"raw_stdout": completed.stdout.strip()}
    if not isinstance(observation, dict):
        observation = {"observation": observation}
    report = {
        "engine": "Sculta", "source_script": str(script),
        "model": str(model_path), "preview": str(preview_path),
        "unit": unit, "strict": True, "critique": True,
        "exit_code": completed.returncode, "observation": observation,
    }
    temporary_report = report_path.with_suffix(report_path.suffix + ".tmp")
    temporary_report.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    temporary_report.replace(report_path)
    return ScultaAssetResult(model_path, preview_path, report_path,
                             observation, tuple(command))

def build_mcp_config(project_root: str | Path) -> dict[str, Any]:
    """Return an MCP config scoped to this project directory."""
    root = Path(project_root).expanduser().resolve()
    return {"mcpServers": {"sculta": {
        "command": "npx",
        "args": ["-y", "-p", "sculta-3d", "sculta-mcp", "--root", str(root)],
    }}}
