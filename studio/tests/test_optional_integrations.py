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

class HyperFramesValidationTests(unittest.TestCase):
    def test_node_prerelease_and_minimum_version_parser(self):
        self.assertTrue(render_hyperframes.node_version_supported("v22.19.0"))
        self.assertFalse(render_hyperframes.node_version_supported("v20.12.0"))
        self.assertFalse(render_hyperframes.node_version_supported("not-a-version"))

    def test_timing_rejects_bool_nan_and_infinity(self):
        self.assertIsNone(render_hyperframes.validate_scene_durations([True], 1))
        self.assertIsNone(render_hyperframes.validate_scene_durations([float("nan")], 1))
        self.assertIsNone(render_hyperframes.validate_scene_durations([float("inf")], 1))
        self.assertEqual(render_hyperframes.validate_scene_durations([2.5], 1), [2.5])

if __name__ == "__main__":
    unittest.main()
