"""Tests for the allowlisted Colab task runner."""
import tempfile
import unittest
from pathlib import Path

from studio.colab_task_runner import recent_runs, run_task


class ColabTaskRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name)
        (self.repo / ".git").mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def test_rejects_arbitrary_task_names(self):
        with self.assertRaises(ValueError):
            run_task(self.repo, "shell", "A test idea")

    def test_ai_mode_requires_explicit_approval(self):
        with self.assertRaises(PermissionError):
            run_task(self.repo, "ai_short", "A test idea", confirm_ai=False)
        self.assertFalse((self.repo / "studio" / "output" / "task_runs").exists())

    def test_recent_runs_is_empty_before_first_task(self):
        self.assertEqual(recent_runs(self.repo), [])


if __name__ == "__main__":
    unittest.main()
