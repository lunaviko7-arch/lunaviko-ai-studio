from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))
import creative_tool_adapters as adapters


class CreativeToolAdapterTests(unittest.TestCase):
    def test_status_is_read_only_and_keeps_default_pipeline(self):
        with patch.object(adapters.shutil, "which", return_value=None):
            report = adapters.detect_toolchain()
        self.assertEqual(report["default_pipeline"], "blender_3d")
        self.assertFalse(report["auto_install"])
        self.assertFalse(report["tools"]["rea_video"]["available"])
        self.assertFalse(report["tools"]["earshot"]["available"])

    def test_rea_video_uses_deterministic_non_vlm_cli_and_checks_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "ref.mp4"
            video.write_bytes(b"video")
            output = root / "rea"
            def fake_run(command, **kwargs):
                self.assertIn("--no-asr", command)
                self.assertIn("--no-moments", command)
                self.assertIn("--no-packaging", command)
                output.mkdir(parents=True, exist_ok=True)
                (output / "breakdown.json").write_text("{}", encoding="utf-8")
                return subprocess.CompletedProcess(command, 0, "", "")
            with patch.object(adapters.shutil, "which", return_value="/fake/rea-video"):
                with patch.object(adapters.subprocess, "run", side_effect=fake_run):
                    result = adapters.decompose_reference_video(video, output)
            self.assertEqual(result.name, "breakdown.json")

    def test_rea_video_rejects_missing_input_and_nonempty_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                adapters.decompose_reference_video(root / "missing.mp4", root / "out")
            video = root / "ref.mp4"
            video.write_bytes(b"x")
            output = root / "out"
            output.mkdir()
            (output / "keep.txt").write_text("keep", encoding="utf-8")
            with self.assertRaises(adapters.CreativeToolError):
                adapters.decompose_reference_video(video, output)

    def test_earshot_generates_to_atomic_target_without_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "step.wav"
            def fake_run(command, **kwargs):
                output = Path(command[command.index("-o") + 1])
                output.write_bytes(b"RIFF")
                return subprocess.CompletedProcess(command, 0, "", "")
            with patch.object(adapters.shutil, "which", return_value="/fake/earshot"):
                with patch.object(adapters.subprocess, "run", side_effect=fake_run):
                    result = adapters.generate_earshot_sfx("soft footsteps on grass", target, duration_seconds=1.2)
            self.assertEqual(result, target.resolve())
            self.assertTrue(target.is_file())
            self.assertFalse(target.with_name("step.lunaviko-tmp.wav").exists())
            with self.assertRaises(adapters.CreativeToolError):
                adapters.generate_earshot_sfx("another sound", target)

    def test_earshot_rejects_invalid_prompt_duration_and_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                adapters.generate_earshot_sfx(" ", root / "a.wav")
            with self.assertRaises(ValueError):
                adapters.generate_earshot_sfx("sound", root / "a.wav", duration_seconds=50)
            with self.assertRaises(ValueError):
                adapters.generate_earshot_sfx("sound", root / "a.txt")

    def test_shotcraft_catalog_searches_local_markdown_without_executing_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            card = root / "references" / "shots" / "Camera" / "tracking.md"
            card.parent.mkdir(parents=True)
            card.write_text("# Tracking Reveal\nA camera follows the subject, then reveals the title.\n", encoding="utf-8")
            results = adapters.list_video_shotcraft_recipes(root, query="tracking")
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["title"], "Tracking Reveal")
            self.assertEqual(results[0]["category"], "Camera")

    def test_shotcraft_handoff_is_valid_json_and_does_not_copy_demo_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            card = root / "references" / "shots" / "Transitions" / "wipe.md"
            card.parent.mkdir(parents=True)
            card.write_text("# Soft Wipe\nA restrained transition.\n<script>not copied</script>", encoding="utf-8")
            destination = root / "out" / "handoff.json"
            result = adapters.export_shotcraft_handoff(
                {"title": "Test", "scenes": [{"caption": "A discovery"}]}, root, destination
            )
            payload = json.loads(result.read_text(encoding="utf-8"))
            self.assertEqual(payload["story_title"], "Test")
            self.assertNotIn("<script>", result.read_text(encoding="utf-8"))
            self.assertEqual(payload["scenes"][0]["scene_index"], 1)


if __name__ == "__main__":
    unittest.main()
