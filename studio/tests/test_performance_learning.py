import json
import sys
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


def test_performance_analysis_finds_repeated_patterns():
    report = analyse_performance(sample_rows())
    assert report["video_count"] == 4
    assert report["creative_patterns"]
    mystery = next(p for p in report["creative_patterns"]
                   if p["field"] == "hook_type" and p["value"] == "mystery")
    assert mystery["sample_size"] == 2
    assert mystery["median_metrics"]["average_percentage_viewed"] > 70
    assert any("hypothesis" in lesson for lesson in report["lessons"])


def test_story_guidance_is_bounded_and_originality_focused():
    report = analyse_performance(sample_rows())
    guidance = build_story_guidance(report, max_chars=500)
    assert len(guidance) <= 500
    assert "never copy" in guidance.lower()


def test_empty_analytics_does_not_invent_lessons():
    report = analyse_performance([])
    assert report["video_count"] == 0
    assert not build_story_guidance(report)
    assert "No analytics" in report["caveat"]


def test_load_json_export(tmp_path):
    path = tmp_path / "analytics.json"
    path.write_text(json.dumps({"videos": sample_rows()}), encoding="utf-8")
    rows = load_performance(path)
    assert len(rows) == 4
    assert rows[0]["engagement_rate_percent"] == 9.0


def test_load_csv_export(tmp_path):
    path = tmp_path / "analytics.csv"
    path.write_text(
        "video_id,views,likes,hook_type\n1,100,10,mystery\n",
        encoding="utf-8",
    )
    rows = load_performance(path)
    assert rows[0]["views"] == 100
    assert rows[0]["hook_type"] == "mystery"

def test_formatted_youtube_export_values_are_parsed():
    row = {
        "views": "1,250",
        "average_view_duration_seconds": "0:00:28",
        "video_duration_seconds": "0:00:35",
        "average_percentage_viewed": "80%",
        "stayed_to_watch_percent": "72.5%",
    }
    report = analyse_performance([row])
    assert report["overall"]["views"] == 1250
    assert report["overall"]["average_percentage_viewed"] == 80
    assert report["overall"]["stayed_to_watch_percent"] == 72.5
