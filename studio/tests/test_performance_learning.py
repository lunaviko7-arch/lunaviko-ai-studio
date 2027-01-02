import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from performance_learning import analyse_performance, build_story_guidance, load_performance


def sample_rows():
    return [
        {"video_id": "1", "views": 1000, "likes": 80, "comments": 10,
         "average_percentage_viewed": 85, "hook_type": "mystery", "story_theme": "rescue"},
        {"video_id": "2", "views": 1200, "likes": 90, "comments": 12,
         "average_percentage_viewed": 82, "hook_type": "mystery", "story_theme": "rescue"},
        {"video_id": "3", "views": 500, "likes": 20, "comments": 3,
         "average_percentage_viewed": 45, "hook_type": "slow_intro", "story_theme": "comedy"},
        {"video_id": "4", "views": 600, "likes": 25, "comments": 4,
         "average_percentage_viewed": 48, "hook_type": "slow_intro", "story_theme": "comedy"},
    ]


class PerformanceLearningTests(unittest.TestCase):
    def test_performance_analysis_finds_repeated_patterns(self):
        report = analyse_performance(sample_rows())
        self.assertEqual(report["video_count"], 4)
        self.assertTrue(report["creative_patterns"])
        mystery = next(p for p in report["creative_patterns"]
                       if p["field"] == "hook_type" and p["value"] == "mystery")
        self.assertEqual(mystery["sample_size"], 2)
        self.assertGreater(mystery["median_metrics"]["average_percentage_viewed"], 70)
        self.assertTrue(any("hypothesis" in lesson for lesson in report["lessons"]))

    def test_story_guidance_is_bounded_and_originality_focused(self):
        report = analyse_performance(sample_rows())
        guidance = build_story_guidance(report, max_chars=500)
        self.assertLessEqual(len(guidance), 500)
        self.assertIn("never copy", guidance.lower())

    def test_empty_analytics_does_not_invent_lessons(self):
        report = analyse_performance([])
        self.assertEqual(report["video_count"], 0)
        self.assertFalse(build_story_guidance(report))
        self.assertIn("No analytics", report["caveat"])

    def test_load_json_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "analytics.json"
            path.write_text(json.dumps({"videos": sample_rows()}), encoding="utf-8")
            rows = load_performance(path)
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0]["engagement_rate_percent"], 9.0)

    def test_load_csv_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "analytics.csv"
            path.write_text(
                "video_id,views,likes,hook_type\n1,100,10,mystery\n",
                encoding="utf-8",
            )
            rows = load_performance(path)
        self.assertEqual(rows[0]["views"], 100)
        self.assertEqual(rows[0]["hook_type"], "mystery")

    def test_formatted_youtube_export_values_are_parsed(self):
        row = {
            "views": "1,250",
            "average_view_duration_seconds": "0:00:28",
            "video_duration_seconds": "0:00:35",
            "average_percentage_viewed": "80%",
            "stayed_to_watch_percent": "72.5%",
        }
        report = analyse_performance([row])
        self.assertEqual(report["overall"]["views"], 1250)
        self.assertEqual(report["overall"]["average_percentage_viewed"], 80)
        self.assertEqual(report["overall"]["stayed_to_watch_percent"], 72.5)


if __name__ == "__main__":
    unittest.main()
