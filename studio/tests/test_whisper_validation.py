"""Regression tests for optional Whisper validation helpers."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validate_narration_whisper import clean, load_story


class WhisperValidationHelpersTests(unittest.TestCase):
    def test_unicode_normalization_preserves_devanagari(self) -> None:
        self.assertEqual(clean("नमस्ते दुनिया!"), clean("नमस्ते, दुनिया"))
        self.assertTrue(clean("नमस्ते दुनिया"))

    def test_latin_and_unicode_text_do_not_collapse_to_empty(self) -> None:
        self.assertNotEqual(clean("नमस्ते"), "")
        self.assertNotEqual(clean("தமிழ் மொழி"), "")

    def test_empty_values_remain_distinguishable(self) -> None:
        self.assertEqual(clean(" !!! "), "")
        self.assertNotEqual(clean("नमस्ते"), clean(""))

    def test_story_requires_object_with_nonempty_scene_list(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "story.json"
            for payload in ("[]", '{"scenes":[]}', '{"scenes":[1]}'):
                path.write_text(payload, encoding="utf-8")
                with self.subTest(payload=payload), self.assertRaises(SystemExit):
                    load_story(path)

    def test_story_loader_accepts_valid_scene_objects(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "story.json"
            expected = {"scenes": [{"caption": "नमस्ते"}]}
            path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
            self.assertEqual(load_story(path), expected)


if __name__ == "__main__":
    unittest.main()
