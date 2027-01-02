from __future__ import annotations
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import validate_narration_whisper as whisper
import render_hyperframes
import package_output

class WhisperValidationTests(unittest.TestCase):
    def test_unicode_normalization_keeps_non_latin_letters(self):
        self.assertEqual(whisper.clean("नमस्ते, दुनिया!"), whisper.clean("नमस्ते दुनिया"))
        self.assertEqual(whisper.clean("HELLO—World 3"), "hello world 3")
        self.assertNotEqual(whisper.clean(""), whisper.clean("नमस्ते"))

    def test_story_schema_rejects_non_object_and_non_object_scenes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "story.json"
            for payload in ([], {"scenes": [{} , "bad"]}, {"scenes": []}):
                path.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaises(SystemExit):
                    whisper.load_story(path)

    def test_story_json_error_is_friendly(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "story.json"
            path.write_text("{", encoding="utf-8")
            with self.assertRaisesRegex(SystemExit, "Cannot read story JSON"):
                whisper.load_story(path)

    def test_report_is_atomic_and_out_dir_is_independent_of_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "reports"
            target = out / "whisper_validation.json"
            whisper.atomic_json(target, {"text": "தமிழ்"})
            self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["text"], "தமிழ்")
            self.assertEqual(list(out.iterdir()), [target])

class HyperFramesAudioTests(unittest.TestCase):
    def test_audio_mux_mixes_narration_and_music_atomically(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video, output = root / 'silent.mp4', root / 'final.mp4'
            narration, music = root / 'narration.wav', root / 'background_music.wav'
            for path in (video, narration, music): path.write_bytes(b'input')
            calls = []
            def fake_run(command, **kwargs):
                calls.append(command)
                Path(command[-1]).write_bytes(b'muxed')
                return SimpleNamespace(returncode=0)
            with patch.object(render_hyperframes.subprocess, 'run', side_effect=fake_run):
                render_hyperframes.mux_audio(video, output, 'ffmpeg', narration, music)
            self.assertEqual(output.read_bytes(), b'muxed')
            self.assertTrue(any('amix=inputs=2' in argument for argument in calls[0]))
            self.assertTrue(any('apad' in argument for argument in calls[0]))
            self.assertIn('-shortest', calls[0])
            self.assertFalse((root / 'final.audio.tmp.mp4').exists())

    def test_music_only_audio_is_background_level_and_padded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video, output = root / 'silent.mp4', root / 'final.mp4'
            music = root / 'background_music.wav'
            video.write_bytes(b'input')
            music.write_bytes(b'input')
            calls = []
            def fake_run(command, **kwargs):
                calls.append(command)
                Path(command[-1]).write_bytes(b'muxed')
                return SimpleNamespace(returncode=0)
            with patch.object(render_hyperframes.subprocess, 'run', side_effect=fake_run):
                render_hyperframes.mux_audio(video, output, 'ffmpeg', root / 'missing.wav', music)
            filters = next(argument for argument in calls[0] if 'apad' in argument)
            self.assertIn('volume=0.16', filters)
            self.assertIn('apad', filters)

    def test_audio_mux_rejects_missing_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / 'silent.mp4'
            video.write_bytes(b'input')
            with self.assertRaisesRegex(RuntimeError, 'No narration or music'):
                render_hyperframes.mux_audio(video, root / 'final.mp4', 'ffmpeg',
                    root / 'missing.wav', root / 'missing-music.wav')

class HyperFramesValidationTests(unittest.TestCase):
    def test_final_export_validation_checks_dimensions_audio_and_duration(self):
        metadata = {
            "streams": [
                {"codec_type": "video", "width": 720, "height": 1280},
                {"codec_type": "audio"},
            ],
            "format": {"duration": "12.0"},
        }
        render_hyperframes.validate_output_metadata(
            metadata, 720, 1280, expected_duration=12.0, expect_audio=True
        )
        for invalid, message in (
            ({**metadata, "streams": [{"codec_type": "video", "width": 720, "height": 1280}]},
             "missing its expected audio"),
            ({**metadata, "streams": [{"codec_type": "video", "width": 640, "height": 1280},
                                      {"codec_type": "audio"}]},
             "dimensions do not match"),
            ({**metadata, "format": {"duration": "2.0"}}, "duration changed unexpectedly"),
            ({**metadata, "format": {"duration": "nan"}}, "invalid duration"),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(RuntimeError, message):
                render_hyperframes.validate_output_metadata(
                    invalid, 720, 1280, expected_duration=12.0, expect_audio=True
                )

    def test_node_prerelease_and_minimum_version_parser(self):
        self.assertTrue(render_hyperframes.node_version_supported("v22.19.0"))
        self.assertFalse(render_hyperframes.node_version_supported("v20.12.0"))
        self.assertFalse(render_hyperframes.node_version_supported("not-a-version"))
        self.assertFalse(render_hyperframes.node_version_supported("v22.19.0-rc.1"))

    def test_timing_rejects_bool_nan_and_infinity(self):
        self.assertIsNone(render_hyperframes.validate_scene_durations([True], 1))
        self.assertIsNone(render_hyperframes.validate_scene_durations([float("nan")], 1))
        self.assertIsNone(render_hyperframes.validate_scene_durations([float("inf")], 1))
        self.assertEqual(render_hyperframes.validate_scene_durations([2.5], 1), [2.5])

    def test_resolution_and_fps_validation(self):
        self.assertEqual(render_hyperframes.validate_resolution([720, 1280]), (720, 1280))
        for value in ([721, 1280], [720, 0], [720.0, 1280], [720]):
            with self.assertRaises(SystemExit):
                render_hyperframes.validate_resolution(value)
        self.assertEqual(render_hyperframes.validate_fps(30), 30)
        for value in (0, 121, True, 24.0):
            with self.assertRaises(SystemExit):
                render_hyperframes.validate_fps(value)

class PackageOptionalArtifactsTests(unittest.TestCase):
    def test_optional_hyperframes_and_whisper_artifacts_are_packaged(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "output"
            project = out / "hyperframes_project"
            (project / "assets").mkdir(parents=True)
            (out / "lunaviko_short.mp4").write_bytes(b"fake")
            (out / "whisper_validation.json").write_text("{}", encoding="utf-8")
            (out / "creative_review.json").write_text('{"checks": []}', encoding="utf-8")
            (out / "lunaviko_hyperframes.mp4").write_bytes(b"fake-hf")
            (project / "index.html").write_text("<html/>", encoding="utf-8")
            (project / "assets" / "scene.png").write_bytes(b"image")
            story = Path(tmp) / "story.json"
            story.write_text(json.dumps({"scenes": []}), encoding="utf-8")
            with patch.object(package_output, "build_media_report", return_value={"assets": {}}):
                with patch("sys.argv", ["package_output.py", "--output-dir", str(out), "--story", str(story)]):
                    package_output.main()
            import zipfile
            with zipfile.ZipFile(out / "lunaviko_review_package.zip") as archive:
                names = set(archive.namelist())
            self.assertIn("whisper_validation.json", names)
            self.assertIn("creative_review.json", names)
            self.assertIn("lunaviko_hyperframes.mp4", names)
            self.assertIn("hyperframes_project/index.html", names)
            self.assertIn("hyperframes_project/assets/scene.png", names)

    def test_media_report_lists_optional_artifact_presence(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for name in ("whisper_validation.json", "creative_review.json", "lunaviko_hyperframes.mp4"):
                (out / name).write_bytes(b"x")
            (out / "hyperframes_project").mkdir()
            (out / "hyperframes_project" / "index.html").write_text("x")
            with patch.object(package_output.subprocess, "run", side_effect=FileNotFoundError()):
                report = package_output.build_media_report(out / "missing.mp4", out)
            self.assertTrue(report["assets"]["whisper_validation.json"]["present"])
            self.assertTrue(report["assets"]["creative_review.json"]["present"])
            self.assertTrue(report["assets"]["lunaviko_hyperframes.mp4"]["present"])
            self.assertTrue(report["assets"]["hyperframes_project"]["present"])

if __name__ == "__main__":
    unittest.main()
