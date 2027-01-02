from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_studio


class OnePromptTests(unittest.TestCase):
    def test_one_prompt_runs_all_draft_stages_without_publishing(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            (output / "creative_review.json").write_text('{"stale": true}', encoding="utf-8")
            calls = []

            def fake_run(*command, optional=False, track_status=True, stage_name=None):
                calls.append(command)
                if command[0] == "studio/package_output.py":
                    (output / "lunaviko_short.mp4").write_bytes(b"mock-video")
                    with zipfile.ZipFile(output / "lunaviko_review_package.zip", "w") as archive:
                        archive.writestr("review.txt", "manual review only")
                return True

            with patch.object(run_studio, "OUTPUT", output), \
                 patch.object(run_studio, "run", side_effect=fake_run), \
                 patch.object(sys, "argv", [
                     "run_studio.py", "--idea", "A tiny robot helps a lost kitten"
                 ]), contextlib.redirect_stdout(io.StringIO()):
                run_studio.main()

            self.assertEqual(
                [call[0] for call in calls],
                [
                    "studio/apply_project_memory.py",
                    "studio/generate_story.py",
                    "studio/apply_project_memory.py",
                    "studio/generate_art.py",
                    "studio/export_story_preproduction.py",
                    "studio/check_story.py",
                    "studio/generate_narration.py",
                    "studio/generate_music.py",
                    "studio/generate_subtitles.py",
                    "studio/create_video.py",
                    "studio/creative_tools.py",
                    "studio/prepare_publish.py",
                    "studio/package_output.py",
                    "studio/package_output.py",
                ],
            )
            self.assertTrue((output / "lunaviko_short.mp4").is_file())
            self.assertTrue((output / "lunaviko_review_package.zip").is_file())
            self.assertFalse((output / "creative_review.json").exists())
            self.assertFalse(any("upload" in " ".join(call).lower() for call in calls))

    def test_ai_prompt_routes_through_both_models_before_review_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            calls = []

            def fake_run(*command, optional=False, track_status=True, stage_name=None):
                calls.append(command)
                if command[0] == "studio/package_output.py":
                    (output / "lunaviko_short.mp4").write_bytes(b"mock-video")
                    with zipfile.ZipFile(output / "lunaviko_review_package.zip", "w") as archive:
                        archive.writestr("review.txt", "manual review only")
                return True

            fake_torch = type("FakeTorch", (), {
                "cuda": type("FakeCuda", (), {"is_available": staticmethod(lambda: True)})()
            })()
            with patch.dict(sys.modules, {"torch": fake_torch}), \
                 patch.object(run_studio, "OUTPUT", output), \
                 patch.object(run_studio, "run", side_effect=fake_run), \
                 patch.object(sys, "argv", [
                     "run_studio.py", "--idea", "A tiny robot helps a lost kitten",
                     "--ai", "--format", "landscape", "--length", "long"
                 ]), contextlib.redirect_stdout(io.StringIO()):
                run_studio.main()

            self.assertEqual(
                [call[0] for call in calls],
                [
                    "studio/apply_project_memory.py",
                    "studio/generate_ai_story.py",
                    "studio/apply_project_memory.py",
                    "studio/generate_ai_art.py",
                    "studio/generate_ai_animation.py",
                    "studio/export_story_preproduction.py",
                    "studio/check_story.py",
                    "studio/generate_narration.py",
                    "studio/generate_music.py",
                    "studio/generate_subtitles.py",
                    "studio/create_video.py",
                    "studio/creative_tools.py",
                    "studio/prepare_publish.py",
                    "studio/package_output.py",
                    "studio/package_output.py",
                ],
            )
            self.assertIn("--format", calls[0])
            self.assertIn("landscape", calls[0])
            self.assertIn("--length", calls[0])
            self.assertIn("long", calls[0])
            self.assertTrue((output / "lunaviko_short.mp4").is_file())
            self.assertTrue((output / "lunaviko_review_package.zip").is_file())
            self.assertFalse(any("upload" in " ".join(call).lower() for call in calls))


if __name__ == "__main__":
    unittest.main()
