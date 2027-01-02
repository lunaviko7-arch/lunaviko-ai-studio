import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from preproduction import build_preproduction, export_preproduction
from test_production_project import sample


class PreproductionTests(unittest.TestCase):
    def test_builds_ordered_shot_storyboard_and_timing(self):
        project = sample()
        scene = project["episodes"][0]["scenes"][0]
        scene["shots"].append({
            "id": "sh02", "description": "Close-up of the signal.",
            "duration_seconds": 2, "character_ids": ["pilot"], "asset_ids": ["rooftop_bg"],
            "audio_cues": ["soft chime"], "camera": "slow push-in"
        })
        data = build_preproduction(project)
        self.assertEqual([x["shot_id"] for x in data["shot_list"]], ["sh01", "sh02"])
        self.assertEqual(data["animatic"]["shots"][0]["start_seconds"], 0.0)
        self.assertEqual(data["animatic"]["shots"][1]["start_seconds"], 3.5)
        self.assertEqual(data["animatic"]["duration_seconds"], 5.5)
        self.assertEqual(data["storyboard"]["panel_count"], 2)
        self.assertEqual(data["shot_list"][0]["speaker_ids"], ["character_1"])

    def test_exports_json_and_csv(self):
        with tempfile.TemporaryDirectory() as temp:
            data = build_preproduction(sample())
            paths = export_preproduction(data, temp)
            self.assertEqual(len(paths), 4)
            self.assertTrue(all(path.exists() for path in paths))
            timeline = json.loads((Path(temp) / "animatic_timeline.json").read_text(encoding="utf-8"))
            self.assertEqual(timeline["shots"][0]["shot_id"], "sh01")
            with (Path(temp) / "shot_list.csv").open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(rows[0]["episode_id"], "ep01")
            self.assertEqual(rows[0]["speaker_ids"], "character_1")


    def test_adapts_generated_story_for_one_prompt_pipeline(self):
        from preproduction import build_story_preproduction
        story = {
            "title": "Pilot",
            "idea": "A young inventor finds a signal.",
            "scene_duration_seconds": 4,
            "scenes": [
                {"caption": "The city wakes.", "motion_preset": "scene_push_in"},
                {"narration": "A signal appears.", "duration_seconds": 5}
            ]
        }
        data = build_story_preproduction(story)
        self.assertEqual(len(data["shot_list"]), 2)
        self.assertEqual(data["animatic"]["duration_seconds"], 9.0)
        self.assertEqual(data["shot_list"][1]["start_seconds"], 4.0)
        self.assertEqual(data["storyboard"]["panels"][0]["camera"], "scene_push_in")

    def test_rejects_invalid_project_before_export(self):
        project = sample()
        project["episodes"][0]["scenes"][0]["shots"][0]["duration_seconds"] = -1
        with self.assertRaises(ValueError):
            build_preproduction(project)


if __name__ == "__main__":
    unittest.main()
