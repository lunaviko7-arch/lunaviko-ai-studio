import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from production_contract import (
    adapt_existing_pipeline,
    production_project_to_shot_plan,
    validate_production_project,
    write_production_project,
)


def inputs():
    story = {"title": "The Glowing Map", "video_format": "shorts"}
    characters = {
        "hero": {"id": "LunaHero", "display_name": "Luna", "body_color": [0.1, 0.2, 0.3]},
        "friend": {"id": "StoryFriend", "display_name": "Kai", "body_color": [0.3, 0.2, 0.1]},
    }
    shot_plan = {
        "title": "The Glowing Map",
        "video_format": "shorts",
        "fps": 24,
        "shots": [
            {
                "shot_id": "shot_001", "start_seconds": 0, "duration_seconds": 3,
                "caption": "Luna finds a map.", "dialogue_text": "Look at this map!",
                "speaker_id": "LunaHero", "motion_target": "hero",
                "camera": {"id": "wide"}, "motion_preset": "react",
            },
            {
                "shot_id": "shot_002", "start_seconds": 3, "duration_seconds": 4,
                "caption": "Kai joins Luna.", "dialogue_text": "Let's explore!",
                "speaker_id": "StoryFriend", "motion_target": "both",
                "camera": {"id": "tracking"}, "motion_preset": "walk",
            },
        ],
    }
    return story, characters, shot_plan


class ProductionContractTests(unittest.TestCase):
    def test_adapts_existing_pipeline_and_validates_references(self):
        project = adapt_existing_pipeline(*inputs())
        summary = validate_production_project(project)
        self.assertEqual(summary["characters"], 2)
        self.assertEqual(summary["scenes"], 2)
        self.assertEqual(summary["duration_seconds"], 7)
        self.assertEqual(project["scenes"][0]["character_ids"], ["LunaHero"])
        self.assertEqual(project["scenes"][1]["character_ids"], ["LunaHero", "StoryFriend"])
        self.assertEqual(project["scenes"][0]["dialogue"][0]["speaker_id"], "LunaHero")


    def test_converts_canonical_project_back_to_renderer_shot_plan(self):
        project = adapt_existing_pipeline(*inputs())
        renderer_plan = production_project_to_shot_plan(project)
        self.assertEqual(renderer_plan["shot_count"], 2)
        self.assertEqual(renderer_plan["shots"][0]["camera"]["id"], "wide")
        self.assertEqual(renderer_plan["shots"][0]["speaker_id"], "LunaHero")
        self.assertEqual(renderer_plan["shots"][0]["narration"], "Look at this map!")
        self.assertEqual(renderer_plan["shots"][1]["motion_preset"], "walk")
        self.assertEqual(renderer_plan["shots"][1]["end_seconds"], 7.0)

    def test_maps_display_name_and_role_speaker_aliases(self):
        story, characters, plan = inputs()
        plan["shots"][0]["speaker_id"] = "Luna"
        plan["shots"][0]["motion_target"] = "Luna"
        plan["shots"][0]["visual_prompt"] = "Warm sunset close-up"
        plan["shots"][0]["action_beat"] = True
        plan["shots"][1]["speaker_id"] = "friend"
        project = adapt_existing_pipeline(story, characters, plan)
        self.assertEqual(project["scenes"][0]["dialogue"][0]["speaker_id"], "LunaHero")
        self.assertEqual(project["scenes"][1]["dialogue"][0]["speaker_id"], "StoryFriend")
        self.assertEqual(project["scenes"][0]["character_ids"], ["LunaHero"])
        self.assertEqual(project["scenes"][0]["action"]["target"], "LunaHero")
        renderer_plan = production_project_to_shot_plan(project)
        self.assertEqual(renderer_plan["shots"][0]["visual_prompt"], "Warm sunset close-up")
        self.assertTrue(renderer_plan["shots"][0]["action_beat"])

    def test_ai_speaker_defaults_to_the_matching_character_action_target(self):
        story, characters, plan = inputs()
        plan["shots"][0]["speaker_id"] = "character_1"
        plan["shots"][0]["motion_target"] = "character_1"
        plan["shots"][1]["speaker_id"] = "character_2"
        plan["shots"][1]["motion_target"] = "character_2"
        project = adapt_existing_pipeline(story, characters, plan)
        self.assertEqual(project["scenes"][0]["action"]["target"], "LunaHero")
        self.assertEqual(project["scenes"][1]["action"]["target"], "StoryFriend")
        self.assertEqual(project["scenes"][0]["character_ids"], ["LunaHero"])
        self.assertEqual(project["scenes"][1]["character_ids"], ["StoryFriend"])

    def test_maps_ai_character_speakers_and_fallback_scene_narration(self):
        story, characters, plan = inputs()
        plan["shots"][0]["speaker_id"] = "character_1"
        plan["shots"][1]["speaker_id"] = "character_2"
        # The shot-plan builder supplies an empty dialogue_lines list when the
        # AI story only has scene-level narration and a speaker_id.
        plan["shots"][0]["dialogue_lines"] = []
        plan["shots"][1]["dialogue_lines"] = []
        project = adapt_existing_pipeline(story, characters, plan)
        self.assertEqual(project["scenes"][0]["dialogue"][0]["speaker_id"], "LunaHero")
        self.assertEqual(project["scenes"][1]["dialogue"][0]["speaker_id"], "StoryFriend")
        renderer_plan = production_project_to_shot_plan(project)
        self.assertEqual(renderer_plan["shots"][0]["speaker_id"], "LunaHero")
        self.assertEqual(renderer_plan["shots"][1]["speaker_id"], "StoryFriend")
        self.assertEqual(renderer_plan["shots"][0]["narration"], "Look at this map!")
        self.assertEqual(renderer_plan["shots"][1]["narration"], "Let's explore!")

    def test_adapts_multiple_timed_dialogue_lines_and_emotions(self):
        story, characters, plan = inputs()
        plan["shots"][0]["dialogue_lines"] = [
            {"text": "Look at this map!", "speaker_id": "Luna", "emotion": "surprised"},
            {"text": "What does it show?", "speaker_id": "Kai", "emotion": "curious"},
        ]
        project = adapt_existing_pipeline(story, characters, plan)
        self.assertEqual(len(project["scenes"][0]["dialogue"]), 2)
        self.assertEqual(project["scenes"][0]["dialogue"][0]["speaker_id"], "LunaHero")
        self.assertEqual(project["scenes"][0]["dialogue"][1]["speaker_id"], "StoryFriend")
        renderer_plan = production_project_to_shot_plan(project)
        lines = renderer_plan["shots"][0]["dialogue_lines"]
        self.assertEqual([line["emotion"] for line in lines], ["surprised", "curious"])
        self.assertEqual(lines[0]["start_seconds"], 0.0)
        self.assertEqual(lines[0]["end_seconds"], 1.5)
        self.assertEqual(lines[1]["start_seconds"], 1.5)
        self.assertEqual(lines[1]["end_seconds"], 3.0)

    def test_rejects_dialogue_outside_scene_timing(self):
        project = adapt_existing_pipeline(*inputs())
        project["scenes"][0]["dialogue"][0]["start_offset_seconds"] = 3.0
        with self.assertRaisesRegex(ValueError, "start_offset_seconds"):
            validate_production_project(project)

    def test_rejects_non_string_dialogue_emotion(self):
        project = adapt_existing_pipeline(*inputs())
        project["scenes"][0]["dialogue"][0]["emotion"] = ["happy"]
        with self.assertRaisesRegex(ValueError, "emotion is unsupported"):
            validate_production_project(project)

    def test_rejects_unsupported_dialogue_emotion(self):
        project = adapt_existing_pipeline(*inputs())
        project["scenes"][0]["dialogue"][0]["emotion"] = "telepathy"
        with self.assertRaisesRegex(ValueError, "emotion is unsupported"):
            validate_production_project(project)

    def test_rejects_unknown_dialogue_speaker(self):
        project = adapt_existing_pipeline(*inputs())
        project["scenes"][0]["dialogue"][0]["speaker_id"] = "unknown"
        with self.assertRaisesRegex(ValueError, "unknown speaker"):
            validate_production_project(project)

    def test_rejects_unsupported_animation_preset(self):
        project = adapt_existing_pipeline(*inputs())
        project["scenes"][0]["action"]["preset"] = "teleport"
        with self.assertRaisesRegex(ValueError, "preset is unsupported"):
            validate_production_project(project)

    def test_rejects_unknown_environment(self):
        project = adapt_existing_pipeline(*inputs())
        project["scenes"][0]["environment_id"] = "missing"
        with self.assertRaisesRegex(ValueError, "unknown environment"):
            validate_production_project(project)

    def test_rejects_non_finite_duration(self):
        project = adapt_existing_pipeline(*inputs())
        project["scenes"][0]["duration_seconds"] = float("nan")
        with self.assertRaisesRegex(ValueError, "positive and finite"):
            validate_production_project(project)

    def test_writes_validated_project_atomically(self):
        project = adapt_existing_pipeline(*inputs())
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "project.json"
            write_production_project(project, target)
            self.assertTrue(target.is_file())
            self.assertFalse(target.with_suffix(".json.tmp").exists())
            self.assertEqual(validate_production_project(__import__("json").loads(target.read_text()))["shots"], 2)


if __name__ == "__main__":
    unittest.main()
