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

    def test_narration_timing_overrides_scene_durations_and_builds_cumulative_offsets(self):
        story = {"scene_duration_seconds": 2, "scenes": [
            {"caption": "First line", "narration": "Hello"},
            {"caption": "Second line", "narration": "Let's go"},
            {"caption": "Third line"},
        ]}
        plan = build_shot_plan(story, {"scene_durations": [1.25, 2.5, 3.0]})
        self.assertEqual([shot["duration_seconds"] for shot in plan["shots"]], [1.25, 2.5, 3.0])
        self.assertEqual([shot["start_seconds"] for shot in plan["shots"]], [0.0, 1.25, 3.75])
        self.assertEqual([shot["end_seconds"] for shot in plan["shots"]], [1.25, 3.75, 6.75])
        self.assertEqual(plan["total_duration_seconds"], 6.75)

    def test_narration_timing_requires_matching_scene_count_and_valid_durations(self):
        story = {"scenes": [{"caption": "One"}, {"caption": "Two"}]}
        for timing in (
            {"scene_durations": [2]},
            {"scene_durations": [2, 0]},
            {"scene_durations": [2, -1]},
            {"scene_durations": [2, float("nan")]},
            {"scene_durations": [2, True]},
            {"scene_durations": [2, 61]},
        ):
            with self.subTest(timing=timing):
                with self.assertRaises(ValueError):
                    build_shot_plan(story, timing)

    def test_narration_timing_is_optional_and_default_plan_is_unchanged(self):
        story = {"scene_duration_seconds": 2, "scenes": [{"caption": "One"}, {"caption": "Two"}]}
        plan = build_shot_plan(story)
        self.assertEqual([shot["duration_seconds"] for shot in plan["shots"]], [2.0, 2.0])

    def test_timed_multi_line_dialogue_is_preserved(self):
        plan = build_shot_plan({"scene_duration_seconds": 4, "scenes": [{
            "caption": "Luna and Kai talk",
            "dialogue_lines": [
                {"text": "Look!", "speaker_id": "Luna", "start_offset_seconds": 0.5,
                 "duration_seconds": 1.0, "emotion": "surprised"},
                {"text": "What is it?", "speaker_id": "Kai", "start_offset_seconds": 2.0,
                 "duration_seconds": 1.5, "emotion": "curious"},
            ],
        }]})
        lines = plan["shots"][0]["dialogue_lines"]
        self.assertEqual(lines[0]["start_seconds"], 0.5)
        self.assertEqual(lines[0]["end_seconds"], 1.5)
        self.assertEqual(lines[1]["start_seconds"], 2.0)
        self.assertEqual(lines[1]["end_seconds"], 3.5)
        self.assertEqual([line["speaker_id"] for line in lines], ["Luna", "Kai"])

    def test_multi_line_dialogue_defaults_are_evenly_distributed(self):
        plan = build_shot_plan({"scene_duration_seconds": 4, "scenes": [{
            "caption": "Two lines",
            "dialogue_lines": [{"text": "First"}, {"text": "Second"}],
        }]})
        lines = plan["shots"][0]["dialogue_lines"]
        self.assertEqual([(line["start_seconds"], line["end_seconds"]) for line in lines],
                         [(0.0, 2.0), (2.0, 4.0)])

    def test_motion_presets_are_inferred_from_character_motion(self):
        for phrase, expected in (("walks toward the map", "walk"), ("runs away", "run"),
                                 ("points at the glowing door", "point"), ("reacts in surprise", "react")):
            with self.subTest(phrase=phrase):
                plan = build_shot_plan({"scene_duration_seconds": 3, "scenes": [
                    {"caption": "A story beat", "character_motion": phrase}
                ]})
                self.assertEqual(plan["shots"][0]["motion_preset"], expected)

    def test_explicit_wave_and_celebrate_presets_survive_story_conversion(self):
        plan = build_shot_plan({"scenes": [
            {"caption": "Luna greets Kai", "motion_preset": "wave", "motion_target": "hero"},
            {"caption": "They celebrate", "motion_preset": "celebrate", "motion_target": "both"},
        ]})
        self.assertEqual([shot["motion_preset"] for shot in plan["shots"]], ["wave", "celebrate"])

    def test_motion_target_is_preserved_for_character_specific_choreography(self):
        plan = build_shot_plan({"scenes": [
            {"caption": "Kai points ahead", "character_motion": "points at the door",
             "motion_target": "Kai"}
        ]})
        self.assertEqual(plan["shots"][0]["motion_target"], "Kai")
        self.assertEqual(plan["shots"][0]["motion_preset"], "point")

    def test_ai_speaker_id_defaults_to_matching_motion_target(self):
        plan = build_shot_plan({"scene_duration_seconds": 2, "scenes": [
            {"caption": "Hero speaks", "speaker_id": "character_1"},
            {"caption": "Friend replies", "speaker_id": "character_2"},
            {"caption": "Narrator speaks", "speaker_id": None},
        ]})
        self.assertEqual([shot["motion_target"] for shot in plan["shots"]],
                         ["character_1", "character_2", "both"])

    def test_story_intent_camera_selection_avoids_adjacent_repetition(self):
        plan = build_shot_plan({"scene_duration_seconds": 2, "scenes": [
            {"caption": "A calm opening"},
            {"caption": "Another calm moment"},
            {"caption": "A sudden surprise", "emotion": "surprised"},
        ]})
        camera_ids = [shot["camera"]["id"] for shot in plan["shots"]]
        self.assertNotEqual(camera_ids[0], camera_ids[1])
        self.assertEqual(camera_ids[2], "detail")
        self.assertTrue(all(shot["motion_profile"]["deterministic"] for shot in plan["shots"]))

    def test_tracking_camera_direction_selects_tracking_preset(self):
        plan = build_shot_plan({
            "scene_duration_seconds": 2,
            "scenes": [{"caption": "Follow the action.", "camera_direction": "tracking follow shot"}],
        })
        self.assertEqual(plan["shots"][0]["camera"]["id"], "tracking")
        self.assertEqual(plan["shots"][0]["camera"]["movement"], "tracking follow")

    def test_scene_emotion_is_inferred_from_story_cues(self):
        plan = build_shot_plan({"scenes": [
            {"caption": "Luna is curious about the glowing mystery."},
            {"caption": "Kai is worried about the strange noise."},
            {"caption": "They laugh and celebrate together."},
        ]})
        self.assertEqual([shot["emotion"] for shot in plan["shots"]],
                         ["curious", "worried", "happy"])

    def test_explicit_emotion_overrides_inference_and_invalid_line_emotion_falls_back(self):
        plan = build_shot_plan({"scenes": [{
            "caption": "Luna is sad about the lost map.",
            "emotion": "excited",
            "dialogue_lines": [
                {"text": "I found it!", "emotion": "not-a-supported-emotion"},
                {"text": "Really?", "emotion": "surprised"},
            ],
        }]})
        self.assertEqual(plan["shots"][0]["emotion"], "excited")
        self.assertEqual([line["emotion"] for line in plan["shots"][0]["dialogue_lines"]],
                         ["excited", "surprised"])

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
