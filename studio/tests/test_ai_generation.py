from __future__ import annotations

import sys
import unittest
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

import generate_ai_story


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


if __name__ == "__main__":
    unittest.main()
