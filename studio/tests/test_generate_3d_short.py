from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

import generate_3d_short


class ThreeDShortLauncherTests(unittest.TestCase):
    def test_default_character_profiles_are_valid_and_reusable(self):
        profile_path = generate_3d_short.SCENE.parent / "characters.json"
        profiles = json.loads(profile_path.read_text(encoding="utf-8"))
        self.assertEqual(set(profiles), {"version", "hero", "friend"})
        for key in ("hero", "friend"):
            profile = profiles[key]
            self.assertTrue(profile["id"])
            for color_key in ("body_color", "accent_color", "skin_color"):
                color = profile[color_key]
                self.assertEqual(len(color), 3)
                self.assertTrue(all(0 <= channel <= 1 for channel in color))

    def test_build_command_passes_idea_output_and_duration_after_blender_separator(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "draft.mp4"
            profiles = Path(tmp) / "characters.json"
            command = generate_3d_short.build_command(
                "/usr/bin/blender", "A map glows in the forest", output, 12, profiles
            )
        self.assertEqual(command[:3], ["/usr/bin/blender", "--background", "--python"])
        self.assertIn("--", command)
        separator = command.index("--")
        self.assertEqual(command[separator + 1:], [
            "--idea", "A map glows in the forest",
            "--output", str(output.resolve()),
            "--duration", "12",
            "--characters-json", str(profiles.resolve()),
            "--quality", "premium",
        ])

    def test_build_command_passes_story_shot_plan_when_provided(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "draft.mp4"
            profiles = Path(tmp) / "characters.json"
            plan = Path(tmp) / "plan.json"
            command = generate_3d_short.build_command("/usr/bin/blender", "Story", output, 10, profiles, plan)
        self.assertEqual(command[-2:], ["--shot-plan", str(plan.resolve())])

    def test_build_command_passes_optional_viseme_and_environment_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            command = generate_3d_short.build_command(
                "/usr/bin/blender", "Story", root / "draft.mp4", 10,
                root / "characters.json", quality="preview",
                viseme_json=root / "visemes.json", environment_json=root / "environment.json",
            )
        self.assertIn("--viseme-json", command)
        self.assertIn("--environment-json", command)
        self.assertEqual(command[command.index("--quality") + 1], "preview")

    def test_build_command_passes_native_blender_project_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            command = generate_3d_short.build_command(
                "/usr/bin/blender", "Story", root / "draft.mp4", 10,
                root / "characters.json", project_file=root / "draft.blend",
            )
        self.assertEqual(command[-2:], ["--project-file", str((root / "draft.blend").resolve())])

    def test_main_converts_story_json_and_passes_plan_to_blender(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "draft.mp4"
            story_path = root / "story.json"
            story_path.write_text(json.dumps({
                "title": "A tiny adventure",
                "idea": "Two friends find a key",
                "scene_duration_seconds": 2,
                "scenes": [
                    {"caption": "A key glows."},
                    {"caption": "Luna reaches for it.", "camera_direction": "hero close-up"},
                    {"caption": "Kai points ahead.", "camera_direction": "friend close-up"},
                ],
            }), encoding="utf-8")
            seen_command = []
            def fake_run(command, check=False, **kwargs):
                if "-show_entries" in command:
                    metadata = {
                        "format": {"duration": "6.0"},
                        "streams": [{"codec_type": "video", "codec_name": "h264", "width": 1080, "height": 1920}],
                    }
                    return type("Result", (), {"returncode": 0, "stdout": json.dumps(metadata), "stderr": ""})()
                seen_command.extend(command)
                output.write_bytes(b"mock-mp4")
                return type("Result", (), {"returncode": 0})()
            with (
                patch.object(generate_3d_short.shutil, "which", return_value="/usr/bin/blender"),
                patch.object(generate_3d_short, "detect_hardware", return_value={"recommended_quality": "premium"}),
                patch.object(generate_3d_short.subprocess, "run", side_effect=fake_run),
            ):
                result = generate_3d_short.main([
                    "--idea", "Two friends find a key",
                    "--story-json", str(story_path),
                    "--output", str(output),
                ])
            self.assertEqual(result, 0)
            self.assertIn("--shot-plan", seen_command)
            plan_path = output.with_suffix(".shot_plan.json")
            self.assertTrue(plan_path.is_file())
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
            self.assertEqual(plan["shot_count"], 3)
            self.assertEqual(plan["total_duration_seconds"], 6.0)

    def test_main_reports_success_only_after_nonempty_mp4_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "draft.mp4"

            def fake_blender(command, check=False, **kwargs):
                if "-show_entries" in command:
                    metadata = {
                        "format": {"duration": "12.0"},
                        "streams": [{"codec_type": "video", "codec_name": "h264", "width": 1080, "height": 1920}],
                    }
                    return type("Result", (), {"returncode": 0, "stdout": json.dumps(metadata), "stderr": ""})()
                output.write_bytes(b"mock-mp4")
                return type("Result", (), {"returncode": 0})()

            with (
                patch.object(generate_3d_short.shutil, "which", return_value="/usr/bin/blender"),
                patch.object(generate_3d_short, "detect_hardware", return_value={"recommended_quality": "premium"}),
                patch.object(generate_3d_short.subprocess, "run", side_effect=fake_blender),
            ):
                result = generate_3d_short.main([
                    "--idea", "Two friends find a glowing map",
                    "--duration", "12",
                    "--output", str(output),
                ])

            self.assertEqual(result, 0)
            self.assertGreater(output.stat().st_size, 0)

    def test_main_requires_blend_file_when_save_blend_requested(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "draft.mp4"
            def fake_blender(command, check=False, **kwargs):
                if "-show_entries" in command:
                    metadata = {
                        "format": {"duration": "5.0"},
                        "streams": [{"codec_type": "video", "codec_name": "h264", "width": 720, "height": 1280}],
                    }
                    return type("Result", (), {"returncode": 0, "stdout": json.dumps(metadata), "stderr": ""})()
                output.write_bytes(b"mock-mp4")
                return type("Result", (), {"returncode": 0})()
            with (
                patch.object(generate_3d_short.shutil, "which", return_value="/usr/bin/blender"),
                patch.object(generate_3d_short, "detect_hardware", return_value={"recommended_quality": "preview"}),
                patch.object(generate_3d_short.subprocess, "run", side_effect=fake_blender),
            ):
                result = generate_3d_short.main([
                    "--idea", "A short test story", "--duration", "5",
                    "--output", str(output), "--save-blend",
                ])
            self.assertEqual(result, 6)

    def test_main_returns_failure_when_blender_does_not_create_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "missing.mp4"
            with (
                patch.object(generate_3d_short.shutil, "which", return_value="/usr/bin/blender"),
                patch.object(generate_3d_short, "detect_hardware", return_value={"recommended_quality": "preview"}),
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


    def test_validate_video_rejects_wrong_dimensions(self):
        metadata = {
            "format": {"duration": "12.0"},
            "streams": [{"codec_type": "video", "codec_name": "h264", "width": 1280, "height": 720}],
        }
        result = type("Result", (), {"returncode": 0, "stdout": json.dumps(metadata), "stderr": ""})()
        with patch.object(generate_3d_short.subprocess, "run", return_value=result):
            valid, message = generate_3d_short.validate_video("/usr/bin/ffprobe", Path("draft.mp4"), 12, (720, 1280))
        self.assertFalse(valid)
        self.assertIn("Expected 720x1280", message)

    def test_quality_presets_have_vertical_dimensions(self):
        self.assertEqual(generate_3d_short.QUALITY_PRESETS["preview"], (720, 1280))
        self.assertEqual(generate_3d_short.QUALITY_PRESETS["premium"], (1080, 1920))

    def test_validate_video_rejects_wrong_duration(self):
        metadata = {
            "format": {"duration": "7.0"},
            "streams": [{"codec_type": "video", "codec_name": "h264", "width": 1080, "height": 1920}],
        }
        result = type("Result", (), {"returncode": 0, "stdout": json.dumps(metadata), "stderr": ""})()
        with patch.object(generate_3d_short.subprocess, "run", return_value=result):
            valid, message = generate_3d_short.validate_video("/usr/bin/ffprobe", Path("draft.mp4"), 12)
        self.assertFalse(valid)
        self.assertIn("Expected about 12s", message)



    def test_invalid_mux_preserves_original_blender_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "draft.mp4"
            narration = root / "narration.wav"
            narration.write_bytes(b"audio")
            muxed = root / "draft_audio_mux.mp4"

            commands = []

            def fake_run(command, check=False, **kwargs):
                commands.append(command)
                if command[0] == "/usr/bin/blender":
                    output.write_bytes(b"original-blender-render")
                else:
                    muxed.write_bytes(b"invalid-mux")
                return type("Result", (), {"returncode": 0})()

            with (
                patch.object(generate_3d_short.shutil, "which", side_effect=lambda name: "/usr/bin/blender" if name == "blender" else "/usr/bin/ffprobe" if name == "ffprobe" else "/usr/bin/ffmpeg"),
                patch.object(generate_3d_short, "detect_hardware", return_value={"recommended_quality": "premium"}),
                patch.object(generate_3d_short.subprocess, "run", side_effect=fake_run),
                patch.object(generate_3d_short, "validate_video", return_value=(False, "duration mismatch")),
            ):
                result = generate_3d_short.main([
                    "--idea", "A short test story",
                    "--duration", "12",
                    "--output", str(output),
                    "--narration-audio", str(narration),
                ])
            self.assertEqual(result, 5)
            self.assertEqual(output.read_bytes(), b"original-blender-render")
            self.assertFalse(muxed.exists())
            mux_command = next(command for command in commands if command[0] == "/usr/bin/ffmpeg")
            self.assertIn("-t", mux_command)
            self.assertEqual(mux_command[mux_command.index("-t") + 1], "12")
            self.assertNotIn("-shortest", mux_command)
            self.assertIn("apad=pad_dur=12", " ".join(mux_command))

if __name__ == "__main__":
    unittest.main()
