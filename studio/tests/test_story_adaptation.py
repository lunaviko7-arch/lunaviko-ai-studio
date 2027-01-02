import unittest

from story_adaptation import (
    VISUAL_STYLES, clean_reference, originality_guidance, style_guidance,
)
import generate_story


class StoryAdaptationTests(unittest.TestCase):
    def test_visual_style_catalogue_is_selectable(self):
        self.assertGreaterEqual(len(VISUAL_STYLES), 10)
        for name in VISUAL_STYLES:
            self.assertTrue(style_guidance(name))

    def test_reference_is_limited_to_short_premise(self):
        self.assertEqual(clean_reference("  A hero finds a hidden city.  "), "A hero finds a hidden city.")
        with self.assertRaises(ValueError):
            clean_reference("x" * 501)

    def test_reference_guidance_requires_new_story_elements(self):
        guidance = originality_guidance("A student discovers a mysterious door")
        for phrase in ("new characters", "setting", "dialogue", "ending", "Do not recreate"):
            self.assertIn(phrase, guidance)

    def test_offline_story_records_style_and_inspiration_mode(self):
        story = generate_story.make_story(
            "A clockmaker finds a lost moon",
            reference_premise="A child finds a secret doorway",
            visual_style="watercolor",
        )
        self.assertEqual(story["story_mode"], "inspired_by_premise")
        self.assertEqual(story["visual_style"], "watercolor")
        self.assertEqual(len(story["scenes"]), 5)
        self.assertIn("watercolor", story["scenes"][0]["visual_prompt"].lower())

    def test_unknown_visual_style_is_rejected(self):
        with self.assertRaises(ValueError):
            style_guidance("copy-a-famous-studio")


if __name__ == "__main__":
    unittest.main()
