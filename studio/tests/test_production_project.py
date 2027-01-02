import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from production_project import validate_project


def sample():
    return {
        "schema_version": 1,
        "series": {"title": "The Glass Comet", "logline": "An original adventure."},
        "characters": [{
            "id": "pilot", "name": "Ari", "visual_bible": "Silver jacket, star-shaped pin.",
            "voice": {"speaker_id": "character_1"}
        }],
        "assets": [{"id": "rooftop_bg", "kind": "background", "path": "assets/rooftop.png"}],
        "episodes": [{
            "id": "ep01", "title": "First Light",
            "scenes": [{
                "id": "sc01", "summary": "Ari discovers a signal.",
                "shots": [{
                    "id": "sh01", "description": "Wide rooftop establishing shot.",
                    "duration_seconds": 3.5, "character_ids": ["pilot"], "asset_ids": ["rooftop_bg"]
                }]
            }]
        }]
    }


class ProductionProjectTests(unittest.TestCase):
    def test_valid_project_summary(self):
        result = validate_project(sample())
        self.assertEqual(result["shots"], 1)
        self.assertEqual(result["characters"], 1)
        self.assertEqual(result["series_title"], "The Glass Comet")

    def test_rejects_unknown_character_reference(self):
        project = sample()
        project["episodes"][0]["scenes"][0]["shots"][0]["character_ids"] = ["missing"]
        with self.assertRaisesRegex(ValueError, "unknown character"):
            validate_project(project)

    def test_rejects_unknown_asset_reference(self):
        project = sample()
        project["episodes"][0]["scenes"][0]["shots"][0]["asset_ids"] = ["missing"]
        with self.assertRaisesRegex(ValueError, "unknown asset"):
            validate_project(project)

    def test_rejects_duplicate_shot_ids(self):
        project = sample()
        scene = project["episodes"][0]["scenes"][0]
        scene["shots"].append(dict(scene["shots"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate_project(project)

    def test_rejects_zero_duration(self):
        project = sample()
        project["episodes"][0]["scenes"][0]["shots"][0]["duration_seconds"] = 0
        with self.assertRaisesRegex(ValueError, "positive"):
            validate_project(project)


if __name__ == "__main__":
    unittest.main()
