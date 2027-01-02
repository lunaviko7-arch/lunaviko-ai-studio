import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_studio


class PipelineResumeTests(unittest.TestCase):
    def test_resume_mode_is_enabled_from_cli_argument(self):
        run_studio.configure_resume_mode(True)
        self.assertTrue(run_studio.RESUME_MODE)
        run_studio.configure_resume_mode(False)
        self.assertFalse(run_studio.RESUME_MODE)


    def test_untracked_final_package_refresh_is_not_skipped_during_resume(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            status = root / "pipeline_status.json"
            artifact = root / "existing.zip"
            artifact.write_bytes(b"old-package")
            status.write_text(json.dumps({"stages": {
                "fake_stage": {"status": "completed"}
            }}), encoding="utf-8")
            fake_result = type("Result", (), {"stdout": "", "stderr": ""})()
            with (
                patch.object(run_studio, "PIPELINE_STATUS", status),
                patch.object(run_studio, "RESUME_MODE", True),
                patch.object(run_studio, "stage_artifacts", return_value=[artifact]),
                patch.object(run_studio.subprocess, "run", return_value=fake_result) as runner,
            ):
                self.assertTrue(run_studio.run("fake_stage.py", track_status=False))
                runner.assert_called_once()

    def test_completed_stage_is_reused_when_artifacts_exist(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            status = root / "pipeline_status.json"
            artifact = root / "finished.mp4"
            artifact.write_bytes(b"ready")
            status.write_text(json.dumps({"stages": {
                "fake_stage": {"status": "completed"}
            }}), encoding="utf-8")
            with (
                patch.object(run_studio, "PIPELINE_STATUS", status),
                patch.object(run_studio, "RESUME_MODE", True),
                patch.object(run_studio, "stage_artifacts", return_value=[artifact]),
                patch.object(run_studio.subprocess, "run", side_effect=AssertionError("must skip")),
            ):
                self.assertTrue(run_studio.run("fake_stage.py"))

    def test_completed_stage_is_rerun_when_artifact_is_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            status = root / "pipeline_status.json"
            artifact = root / "missing.mp4"
            status.write_text(json.dumps({"stages": {
                "fake_stage": {"status": "completed"}
            }}), encoding="utf-8")
            fake_result = type("Result", (), {"stdout": "", "stderr": ""})()
            with (
                patch.object(run_studio, "PIPELINE_STATUS", status),
                patch.object(run_studio, "RESUME_MODE", True),
                patch.object(run_studio, "stage_artifacts", return_value=[artifact]),
                patch.object(run_studio.subprocess, "run", return_value=fake_result) as runner,
            ):
                self.assertTrue(run_studio.run("fake_stage.py"))
                runner.assert_called_once()


if __name__ == "__main__":
    unittest.main()
