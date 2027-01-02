from __future__ import annotations

import sys
import unittest
import unittest.mock
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

import generate_ai_story
import discover_trends


class AIGenerationUnitTests(unittest.TestCase):
    def test_extract_json_with_surrounding_text_and_fence(self):
        parsed = generate_ai_story.extract_json(
            'Here is the result:\n```json\n{"title":"A Star","scenes":[]}\n```'
        )
        self.assertEqual(parsed["title"], "A Star")
        self.assertEqual(parsed["scenes"], [])

    def test_extract_json_rejects_invalid_output(self):
        with self.assertRaises(ValueError):
            generate_ai_story.extract_json("I cannot provide JSON")

    def test_prompt_requests_scene_count_and_character_consistency(self):
        prompt = generate_ai_story.build_prompt(
            "A little owl finds a glowing seed", "shorts", "short"
        )
        self.assertIn("Exactly 5 scenes", prompt)
        self.assertIn("character", prompt.lower())
        long_prompt = generate_ai_story.build_prompt(
            "A little owl finds a glowing seed", "landscape", "long"
        )
        self.assertIn("Exactly 20 scenes", long_prompt)
        self.assertIn("landscape", long_prompt)
        self.assertIn("wide horizontal 16:9 composition", long_prompt)
        self.assertIn("vertical 9:16 composition", prompt)
        trend_prompt = generate_ai_story.build_prompt(
            "A little owl finds a glowing seed", "shorts", "short", ["friendship stories", "cute pet videos"]
        )
        self.assertIn("friendship stories", trend_prompt)
        self.assertIn("never copy a trend title", trend_prompt)


    def test_prompt_uses_performance_lessons_without_copying(self):
        prompt = generate_ai_story.build_prompt(
            "A little owl finds a glowing seed", "shorts", "short",
            performance_guidance="Our mystery hooks had stronger retention; test a fresh mystery opening."
        )
        self.assertIn("stronger retention", prompt)
        self.assertIn("instantly understandable visual hook", prompt)
        self.assertIn("Treat performance lessons as experiments", prompt)

    def test_trend_brief_uses_available_public_sources_and_records_limits(self):
        with unittest.mock.patch.object(discover_trends, "google_trends", return_value=[
            {"title": "Friendship stories", "source": "Google Trends"}
        ]), unittest.mock.patch.object(discover_trends, "youtube_trends", return_value=[
            {"title": "Popular animation videos", "source": "YouTube Data API mostPopular"}
        ]):
            brief = discover_trends.build_brief("IN", "fake-test-key")
        self.assertEqual(len(brief["signals"]), 2)
        self.assertIn("Google Trends", brief["sources"])
        self.assertIn("YouTube Data API mostPopular", brief["sources"])
        self.assertIn("do not copy", brief["note"])


if __name__ == "__main__":
    unittest.main()
