from __future__ import annotations

import sys
import unittest
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

from roblox_3d.story_to_shot_plan import build_shot_plan
from generate_story import make_story


class StoryToShotPlanTests(unittest.TestCase):
    def test_converts_story_scenes_to_ordered_timed_shots(self):
        story = {
            "title": "The Glowing Map",
            "idea": "Two friends discover a map",
            "scene_duration_seconds": 2.5,
            "scenes": [
                {"caption": "A map appears.", "narration": "Look at that!", "speaker_id": "luna"},
                {"caption": "Kai reacts.", "camera_direction": "friend close-up"},
                {"caption": "They run together.", "character_motion": "both characters run forward"},
            ],
        }
        plan = build_shot_plan(story)
        self.assertEqual(plan["shot_count"], 3)
        self.assertEqual(plan["total_duration_seconds"], 7.5)
        self.assertEqual([shot["start_seconds"] for shot in plan["shots"]], [0.0, 2.5, 5.0])
        self.assertEqual(plan["shots"][1]["camera"]["id"], "friend_close")
        self.assertEqual(plan["shots"][0]["speaker_id"], "luna")
        self.assertEqual(plan["shots"][0]["dialogue_text"], "Look at that!")
        self.assertEqual(plan["shots"][2]["character_motion"], "both characters run forward")

    def test_respects_explicit_scene_duration_and_camera_direction(self):
        plan = build_shot_plan({
            "scene_duration_seconds": 2,
            "scenes": [
                {"caption": "Wide opening", "duration_seconds": 3, "camera_direction": "wide establishing shot"},
                {"caption": "Hero reacts", "camera_direction": "low-angle close-up"},
            ],
        })
        self.assertEqual(plan["total_duration_seconds"], 5)
        self.assertEqual(plan["shots"][0]["camera"]["id"], "wide")
        self.assertEqual(plan["shots"][1]["camera"]["angle"], "low-angle")

    def test_existing_offline_story_generator_schema_is_supported(self):
        story = make_story("Two friends discover a glowing map")
        plan = build_shot_plan(story)
        self.assertEqual(plan["shot_count"], 5)
        self.assertEqual(plan["total_duration_seconds"], 20.0)
        self.assertTrue(all(shot["visual_prompt"] for shot in plan["shots"]))

    def test_motion_presets_are_inferred_from_character_motion(self):
        for phrase, expected in (("walks toward the map", "walk"), ("runs away", "run"),
                                 ("points at the glowing door", "point"), ("reacts in surprise", "react")):
            with self.subTest(phrase=phrase):
                plan = build_shot_plan({"scene_duration_seconds": 3, "scenes": [
                    {"caption": "A story beat", "character_motion": phrase}
                ]})
                self.assertEqual(plan["shots"][0]["motion_preset"], expected)

    def test_motion_target_is_preserved_for_character_specific_choreography(self):
        plan = build_shot_plan({"scenes": [
            {"caption": "Kai points ahead", "character_motion": "points at the door",
             "motion_target": "Kai"}
        ]})
        self.assertEqual(plan["shots"][0]["motion_target"], "Kai")
        self.assertEqual(plan["shots"][0]["motion_preset"], "point")

    def test_tracking_camera_direction_selects_tracking_preset(self):
        plan = build_shot_plan({
            "scene_duration_seconds": 2,
            "scenes": [{"caption": "Follow the action.", "camera_direction": "tracking follow shot"}],
        })
        self.assertEqual(plan["shots"][0]["camera"]["id"], "tracking")
        self.assertEqual(plan["shots"][0]["camera"]["movement"], "tracking follow")

    def test_rejects_missing_scenes_or_invalid_duration(self):
        with self.assertRaises(ValueError):
            build_shot_plan({"scenes": []})
        with self.assertRaises(ValueError):
            build_shot_plan({"scene_duration_seconds": 0, "scenes": [{"caption": "Hello"}]})
        with self.assertRaises(ValueError):
            build_shot_plan({"scenes": [{"caption": "Hello", "duration_seconds": -1}]})

    def test_rejects_scene_without_caption(self):
        with self.assertRaises(ValueError):
            build_shot_plan({"scenes": [{"visual_prompt": "A forest"}]})


if __name__ == "__main__":
    unittest.main()
