"""Duration regression tests for the Shorts and long-form story builders."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

import generate_ai_story
from generate_story import make_story


class StoryDurationTests(unittest.TestCase):
    def test_offline_long_form_targets_about_three_minutes_forty_seconds(self):
        story = make_story("A small lighthouse guides a lost boat", "landscape", "long")
        self.assertEqual(len(story["scenes"]), 20)
        self.assertEqual(story["scene_duration_seconds"], 11)
        self.assertEqual(
            len(story["scenes"]) * story["scene_duration_seconds"], 220
        )

    def test_offline_shorts_keep_the_short_duration(self):
        story = make_story("A small lighthouse guides a lost boat", "shorts", "short")
        self.assertEqual(story["scene_duration_seconds"], 4)

    def test_ai_long_form_target_duration(self):
        self.assertEqual(generate_ai_story.scene_duration_for_length("long"), 11.0)
        self.assertEqual(generate_ai_story.scene_duration_for_length("short"), 2.2)
        with self.assertRaises(ValueError):
            generate_ai_story.scene_duration_for_length("medium")


if __name__ == "__main__":
    unittest.main()
