"""Tests for the local-first assistant foundation."""
import json
import tempfile
import unittest
from pathlib import Path

from studio.assistant.assistant_core import (
    CreativePlan,
    OfflinePlanner,
    ProjectMemory,
    create_plan,
    render_approved_plan,
)


class AssistantCoreTests(unittest.TestCase):
    def test_offline_planner_creates_short_plan(self):
        plan = OfflinePlanner().create("A paper boat finds a new river")
        self.assertEqual(plan.provider, "offline-template")
        self.assertEqual(plan.format, "shorts")
        self.assertEqual(len(plan.scenes), 5)
        self.assertTrue(plan.hook)
        plan.validate()

    def test_long_landscape_plan_has_twenty_scenes(self):
        plan = OfflinePlanner().create(
            "A small lighthouse helps a village", "landscape", "long", "watercolor"
        )
        self.assertEqual(plan.format, "landscape")
        self.assertEqual(plan.length, "long")
        self.assertEqual(len(plan.scenes), 20)
        self.assertEqual(plan.visual_style, "watercolor")

    def test_plan_rejects_invalid_format_and_empty_scene(self):
        plan = OfflinePlanner().create("A seed grows")
        plan.format = "square"
        with self.assertRaises(ValueError):
            plan.validate()
        plan.format = "shorts"
        plan.scenes[0]["visual"] = ""
        with self.assertRaises(ValueError):
            plan.validate()

    def test_model_json_is_validated_and_provider_is_set(self):
        source = OfflinePlanner().create("A cloud learns to paint").to_dict()
        plan = CreativePlan.from_dict(source, provider="ollama:test-model")
        self.assertEqual(plan.provider, "ollama:test-model")
        source["format"] = "unknown"
        with self.assertRaises(ValueError):
            CreativePlan.from_dict(source)

    def test_memory_saves_settings_and_plan(self):
        with tempfile.TemporaryDirectory() as folder:
            memory = ProjectMemory(Path(folder) / "project.sqlite3")
            memory.set_setting("visual_style", "watercolor")
            self.assertEqual(memory.get_setting("visual_style"), "watercolor")
            plan = OfflinePlanner().create("A fox builds a garden")
            plan_id = memory.save_plan(plan)
            self.assertGreater(plan_id, 0)
            self.assertEqual(memory.recent_plans(1)[0]["idea"], plan.idea)

    def test_memory_refuses_secret_like_setting_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            memory = ProjectMemory(Path(folder) / "project.sqlite3")
            with self.assertRaises(ValueError):
                memory.set_setting("youtube_api_key", "should-not-be-stored")

    def test_render_requires_explicit_approval(self):
        plan = OfflinePlanner().create("A little cloud")
        calls = []
        def fake_runner(command, **kwargs):
            calls.append((command, kwargs))
        with self.assertRaises(PermissionError):
            render_approved_plan(plan, approved=False, runner=fake_runner)
        self.assertEqual(calls, [])

    def test_approved_render_calls_only_existing_runner(self):
        plan = OfflinePlanner().create("A tiny moon")
        calls = []
        def fake_runner(command, **kwargs):
            calls.append((command, kwargs))
        command = render_approved_plan(plan, approved=True, runner=fake_runner)
        self.assertEqual(calls[0][0], command)
        self.assertIn("--idea", command)
        self.assertIn("A tiny moon", command)
        self.assertIn("run_studio.py", command[1])


if __name__ == "__main__":
    unittest.main()
