"""Safe, allowlisted task runner for the LUNAVIKO Google Colab notebook.

This is a user-started local runner, not a remote-control service. It deliberately
accepts only named project tasks and never executes arbitrary shell input.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ALLOWED_TASKS = {"tests", "3d_preview", "ai_short"}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_json_atomic(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    temp.replace(path)


def _mark_abandoned_runs(run_root: Path) -> None:
    """Mark runs left in 'running' state after a disconnected Colab session."""
    if not run_root.exists():
        return
    for status_path in run_root.glob("*/status.json"):
        try:
            status = json.loads(status_path.read_text(encoding="utf-8"))
            if status.get("state") == "running":
                status["state"] = "interrupted_or_runtime_disconnected"
                status["updated_at"] = _utc_now()
                status["note"] = (
                    "The previous Colab kernel ended before it could record a final result. "
                    "Inspect its log and the pipeline's own checkpoints before retrying."
                )
                _write_json_atomic(status_path, status)
        except (OSError, ValueError):
            # Preserve malformed status files for manual inspection.
            continue


def _run_logged(command: list[str], cwd: Path, log_path: Path, env: dict | None = None) -> int:
    """Run a fixed command, streaming combined output to Colab and a durable log."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8", errors="replace") as log:
        log.write("$ " + " ".join(command) + "\n\n")
        log.flush()
        process = subprocess.Popen(
            command,
            cwd=str(cwd),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        assert process.stdout is not None
        for line in process.stdout:
            print(line, end="")
            log.write(line)
            log.flush()
        return process.wait()


def run_task(repo: str | Path, task: str, idea: str, confirm_ai: bool = False) -> dict:
    """Run one approved LUNAVIKO task and persist status/logs under studio/output."""
    if task not in ALLOWED_TASKS:
        raise ValueError(f"Unsupported task {task!r}. Choose one of: {', '.join(sorted(ALLOWED_TASKS))}.")
    root = Path(repo).resolve()
    if not (root / ".git").is_dir():
        raise RuntimeError(f"{root} is not a Git checkout. Run the notebook setup cell first.")
    if not idea or not idea.strip():
        raise ValueError("IDEA must contain a short story premise.")

    # AI generation can download large model weights and consume substantial GPU
    # quota/storage. Require an explicit notebook opt-in before creating run files
    # or starting any installation/download step.
    if task == "ai_short":
        if not confirm_ai:
            raise PermissionError(
                "AI generation is disabled until you explicitly set "
                "CONFIRM_AI_RUN = True in the Colab notebook."
            )
        try:
            import torch
        except ImportError as exc:
            raise RuntimeError(
                "AI generation requires the Colab PyTorch runtime. "
                "Run the GPU check cell and select a CUDA runtime first."
            ) from exc
        if not torch.cuda.is_available():
            raise RuntimeError(
                "AI generation requires a CUDA GPU. Select Runtime > Change runtime type > GPU."
            )

    output_root = root / "studio" / "output"
    run_root = output_root / "task_runs"
    _mark_abandoned_runs(run_root)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_dir = run_root / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    log_path = run_dir / "run.log"
    status_path = run_dir / "status.json"

    status = {
        "run_id": run_id,
        "task": task,
        "idea": idea.strip(),
        "state": "running",
        "started_at": _utc_now(),
        "updated_at": _utc_now(),
        "log": str(log_path.relative_to(root)),
        "output_dir": str(output_root.relative_to(root)),
        "approval": "explicit notebook selection",
    }
    _write_json_atomic(status_path, status)

    py = sys.executable
    commands: list[list[str]] = []
    if task == "tests":
        commands = [
            [py, "-m", "unittest", "discover", "-s", "studio/tests", "-v"],
            [py, "studio/check_story.py"],
        ]
    elif task == "3d_preview":
        commands = [[
            py, "studio/generate_3d_short.py",
            "--idea", idea.strip(), "--duration", "12", "--quality", "preview",
            "--output", str(output_root / "lunaviko_3d_short.mp4"),
        ]]
    elif task == "ai_short":
        commands = [
            [py, "-m", "pip", "install", "-q", "-r", "studio/requirements-ai.txt"],
            [
                py, "studio/run_studio.py", "--idea", idea.strip(),
                "--ai", "--trend-aware", "--blender-3d", "--3d-quality", "preview",
            ],
        ]

    try:
        for index, command in enumerate(commands, start=1):
            print(f"\n=== {task}: step {index}/{len(commands)} ===")
            code = _run_logged(command, root, log_path, env=os.environ.copy())
            if code != 0:
                raise subprocess.CalledProcessError(code, command)
        status.update({
            "state": "succeeded",
            "updated_at": _utc_now(),
            "finished_at": _utc_now(),
            "exit_code": 0,
        })
    except Exception as exc:
        status.update({
            "state": "failed",
            "updated_at": _utc_now(),
            "finished_at": _utc_now(),
            "error_type": type(exc).__name__,
            "error": str(exc)[:2000],
        })
        _write_json_atomic(status_path, status)
        print(f"\nTask failed. Log saved to: {log_path}")
        raise
    _write_json_atomic(status_path, status)
    print(f"\nTask {task} finished successfully.")
    print(f"Status: {status_path}")
    print(f"Log: {log_path}")
    return status


def recent_runs(repo: str | Path, limit: int = 10) -> list[dict]:
    """Return recent task status records without exposing environment secrets."""
    run_root = Path(repo) / "studio" / "output" / "task_runs"
    records = []
    if run_root.exists():
        for path in sorted(run_root.glob("*/status.json"), reverse=True)[:max(1, limit)]:
            try:
                records.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
    return records
