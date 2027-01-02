from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

import generate_3d_short


class ThreeDShortLauncherTests(unittest.TestCase):
    def test_build_command_passes_idea_output_and_duration_after_blender_separator(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "draft.mp4"
            command = generate_3d_short.build_command(
                "/usr/bin/blender", "A map glows in the forest", output, 12
            )
        self.assertEqual(command[:3], ["/usr/bin/blender", "--background", "--python"])
        self.assertIn("--", command)
        separator = command.index("--")
        self.assertEqual(command[separator + 1:], [
            "--idea", "A map glows in the forest",
            "--output", str(output.resolve()),
            "--duration", "12",
        ])

    def test_main_reports_success_only_after_nonempty_mp4_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "draft.mp4"

            def fake_blender(command, check=False):
                output.write_bytes(b"mock-mp4")
                return type("Result", (), {"returncode": 0})()

            with (
                patch.object(generate_3d_short.shutil, "which", return_value="/usr/bin/blender"),
                patch.object(generate_3d_short.subprocess, "run", side_effect=fake_blender),
            ):
                result = generate_3d_short.main([
                    "--idea", "Two friends find a glowing map",
                    "--duration", "12",
                    "--output", str(output),
                ])

            self.assertEqual(result, 0)
            self.assertGreater(output.stat().st_size, 0)

    def test_main_returns_failure_when_blender_does_not_create_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "missing.mp4"
            with (
                patch.object(generate_3d_short.shutil, "which", return_value="/usr/bin/blender"),
                patch.object(generate_3d_short.subprocess, "run", return_value=type("Result", (), {"returncode": 0})()),
            ):
                result = generate_3d_short.main([
                    "--idea", "A short test story",
                    "--duration", "5",
                    "--output", str(output),
                ])
            self.assertEqual(result, 2)

    def test_main_rejects_duration_outside_supported_range(self):
        with patch.object(generate_3d_short.shutil, "which", return_value="/usr/bin/blender"):
            with self.assertRaises(SystemExit):
                generate_3d_short.main(["--idea", "A test", "--duration", "31"])


if __name__ == "__main__":
    unittest.main()
