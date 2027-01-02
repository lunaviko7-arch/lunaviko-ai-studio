"""Local-first creative planning and approval-gated pipeline integration.

This module deliberately treats model output as untrusted structured data. It never
executes model-generated commands. Rendering is only possible through the existing
run_studio.py entry point after an explicit approval flag is supplied by the caller.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from typing import Any, Callable
from urllib.error import URLError
from urllib.request import Request, urlopen

STUDIO_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = STUDIO_DIR.parent
ALLOWED_FORMATS = {"shorts", "landscape"}
ALLOWED_LENGTHS = {"short", "long"}
ALLOWED_STYLES = {
    "cinematic_3d", "anime_inspired", "anime_action", "manhwa_panel",
    "comic_ink", "watercolor", "stop_motion", "claymation", "pixel_art",
    "paper_cutout", "storybook_2d", "realistic_cinematic",
}


@dataclass
class CreativePlan:
    """Validated, editable production brief; scene data remains plain JSON."""

    title: str
    idea: str
    hook: str
    format: str = "shorts"
    length: str = "short"
    visual_style: str = "cinematic_3d"
    audience: str = "general"
    story_arc: str = ""
    characters: list[dict[str, str]] = field(default_factory=list)
    scenes: list[dict[str, str]] = field(default_factory=list)
    voice_direction: str = "Clear, expressive narration; keep character voices consistent."
    audio_direction: str = "Original ambient music kept below narration."
    youtube_title: str = ""
    youtube_description: str = ""
    provider: str = "offline"
    warnings: list[str] = field(default_factory=list)

    def validate(self) -> None:
        for name in ("title", "idea", "hook"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Plan field '{name}' must be a non-empty string.")
        if self.format not in ALLOWED_FORMATS:
            raise ValueError("format must be shorts or landscape.")
        if self.length not in ALLOWED_LENGTHS:
            raise ValueError("length must be short or long.")
        if self.visual_style not in ALLOWED_STYLES:
            raise ValueError("visual_style is not supported by the current pipeline.")
        if not isinstance(self.scenes, list) or not self.scenes:
            raise ValueError("A plan must contain at least one scene.")
        if len(self.scenes) > 40:
            raise ValueError("A plan may contain at most 40 scenes.")
        for index, scene in enumerate(self.scenes, start=1):
            if not isinstance(scene, dict) or not all(
                isinstance(scene.get(key), str) and scene[key].strip()
                for key in ("description", "visual")
            ):
                raise ValueError(f"Scene {index} needs non-empty description and visual fields.")

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any], provider: str = "ollama") -> "CreativePlan":
        if not isinstance(data, dict):
            raise ValueError("Model response must be a JSON object.")
        allowed = set(cls.__dataclass_fields__)
        cleaned = {key: value for key, value in data.items() if key in allowed}
        cleaned["provider"] = provider
        plan = cls(**cleaned)
        plan.validate()
        return plan


class OfflinePlanner:
    """Predictable no-model fallback; intentionally labelled as a template."""

    def create(self, idea: str, video_format: str = "shorts", length: str = "short",
               visual_style: str = "cinematic_3d") -> CreativePlan:
        idea = idea.strip()
        if not idea:
            raise ValueError("Please provide a story idea.")
        count = 5 if length == "short" else 20
        beats = [
            ("Opening", "Introduce the main character and the world."),
            ("Goal", "Show what the character wants and why it matters."),
            ("Obstacle", "Introduce a clear, age-appropriate challenge."),
            ("Choice", "Show the character making a meaningful decision."),
            ("Payoff", "Resolve the main story question with an earned ending."),
        ]
        scenes = []
        for index in range(count):
            beat, description = beats[min(index, 4)]
            scenes.append({
                "description": f"{beat}: {description}",
                "visual": f"Original scene based on this premise: {idea}. Establish a distinct composition and readable action.",
            })
        plan = CreativePlan(
            title=f"New story: {idea[:72]}",
            idea=idea,
            hook=f"What unexpected turn will come from this idea: {idea}?",
            format=video_format,
            length=length,
            visual_style=visual_style,
            story_arc="Template outline: introduction, goal, obstacle, choice, and payoff. Expand and review before production.",
            scenes=scenes,
            youtube_title=idea[:90],
            youtube_description="An original LUNAVIKO story draft. Review the finished video before publishing.",
            provider="offline-template",
            warnings=["Offline template plan: this is a production outline, not a fully written AI-generated screenplay."],
        )
        plan.validate()
        return plan


class LocalOllamaProvider:
    """Optional Ollama adapter using only Python's standard library."""

    def __init__(self, model: str | None = None, base_url: str | None = None,
                 timeout: float = 120.0):
        self.model = model or os.getenv("LUNAVIKO_OLLAMA_MODEL", "qwen2.5:3b")
        self.base_url = (base_url or os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")).rstrip("/")
        self.timeout = timeout

    def create_plan(self, idea: str, video_format: str, length: str,
                    visual_style: str) -> CreativePlan:
        schema = {
            "title": "string", "idea": "string", "hook": "string",
            "format": "shorts|landscape", "length": "short|long",
            "visual_style": "supported style id", "audience": "string",
            "story_arc": "string",
            "characters": [{"name": "string", "role": "string", "visual_notes": "string"}],
            "scenes": [{"description": "string", "visual": "string"}],
            "voice_direction": "string", "audio_direction": "string",
            "youtube_title": "string", "youtube_description": "string"
        }
        prompt = (
            "Create a wholly original YouTube story plan. Do not copy any existing "
            "story, characters, dialogue, panels, scene sequence, or distinctive style. "
            "Return only one JSON object matching this schema: "
            + json.dumps(schema)
            + f"\nUser idea: {idea}\nFormat: {video_format}\nLength: {length}"
            + f"\nVisual style id: {visual_style}\nUse 5 scenes for short or 20 for long. "
            "Each scene needs concise description and visual fields. No markdown fences."
        )
        payload = json.dumps({
            "model": self.model,
            "stream": False,
            "format": "json",
            "messages": [{"role": "user", "content": prompt}],
            "options": {"temperature": 0.7},
        }).encode("utf-8")
        request = Request(
            f"{self.base_url}/api/chat", data=payload,
            headers={"Content-Type": "application/json"}, method="POST"
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
            message = result.get("message", {}).get("content", "")
            parsed = json.loads(message)
        except (OSError, URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Local Ollama request failed: {exc}") from exc
        return CreativePlan.from_dict(parsed, provider=f"ollama:{self.model}")


class ProjectMemory:
    """Small SQLite store for non-sensitive project preferences and plan history."""

    def __init__(self, database: str | Path):
        self.database = str(database)
        Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS plans (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, plan_json TEXT NOT NULL)"
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database)

    def set_setting(self, key: str, value: Any) -> None:
        if not key or any(secret in key.lower() for secret in ("password", "token", "secret", "api_key")):
            raise ValueError("Credentials and secret values must not be stored in project memory.")
        encoded = json.dumps(value, ensure_ascii=False)
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO settings(key,value) VALUES(?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, encoded),
            )

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self._connect() as connection:
            row = connection.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def save_plan(self, plan: CreativePlan) -> int:
        encoded = json.dumps(plan.to_dict(), ensure_ascii=False)
        with self._connect() as connection:
            cursor = connection.execute("INSERT INTO plans(plan_json) VALUES(?)", (encoded,))
            return int(cursor.lastrowid)

    def recent_plans(self, limit: int = 10) -> list[dict[str, Any]]:
        limit = max(1, min(int(limit), 50))
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT plan_json FROM plans ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [json.loads(row[0]) for row in rows]


def create_plan(idea: str, video_format: str = "shorts", length: str = "short",
                visual_style: str = "cinematic_3d", provider: LocalOllamaProvider | None = None,
                memory: ProjectMemory | None = None) -> CreativePlan:
    """Create a plan; use local AI when explicitly supplied, otherwise offline fallback."""
    if provider is not None:
        try:
            plan = provider.create_plan(idea, video_format, length, visual_style)
        except (RuntimeError, ValueError, TypeError) as exc:
            plan = OfflinePlanner().create(idea, video_format, length, visual_style)
            plan.warnings.append(f"Local AI unavailable or returned an invalid plan; used offline fallback ({exc}).")
    else:
        plan = OfflinePlanner().create(idea, video_format, length, visual_style)
    if memory is not None:
        memory.save_plan(plan)
    return plan


def render_approved_plan(plan: CreativePlan, approved: bool = False,
                         runner: Callable[..., Any] = subprocess.run) -> list[str]:
    """Invoke the existing pipeline only after an explicit caller approval."""
    if approved is not True:
        raise PermissionError("Rendering is blocked until the user explicitly approves this plan.")
    plan.validate()
    command = [
        sys.executable, str(STUDIO_DIR / "run_studio.py"),
        "--idea", plan.idea,
        "--format", plan.format,
        "--length", plan.length,
        "--visual-style", plan.visual_style,
    ]
    runner(command, cwd=str(REPO_ROOT), check=True)
    return command
