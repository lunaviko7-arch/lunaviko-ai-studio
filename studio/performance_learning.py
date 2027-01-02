"""Privacy-conscious analysis of LUNAVIKO video performance exports.

Reads only a CSV/JSON file explicitly supplied by the user. It never connects to
YouTube, requests account credentials, uploads analytics, or publishes content.
Metrics show associations, not proof that a creative choice caused performance.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from pathlib import Path
from typing import Any

NUMERIC_FIELDS = (
    "views", "likes", "comments", "shares", "impressions",
    "average_view_duration_seconds", "video_duration_seconds",
    "stayed_to_watch_percent", "average_percentage_viewed",
    "impressions_click_through_rate_percent", "subscribers_gained",
)
CREATIVE_FIELDS = (
    "hook_type", "story_theme", "pacing", "visual_style", "caption_style",
)
MIN_GROUP_SIZE = 2


def _number(value: Any, *, duration: bool = False) -> float | None:
    if value is None or value == "":
        return None
    raw = str(value).strip().replace(",", "")
    if raw.endswith("%"):
        raw = raw[:-1].strip()
    try:
        if duration and ":" in raw:
            parts = [float(part) for part in raw.split(":")]
            if not 2 <= len(parts) <= 3 or any(part < 0 for part in parts):
                return None
            number = 0.0
            for part in parts:
                number = number * 60 + part
        else:
            number = float(raw)
    except (TypeError, ValueError):
        return None
    return number if number >= 0 else None


def normalise_video(row: dict[str, Any]) -> dict[str, Any]:
    item: dict[str, Any] = {}
    for key in NUMERIC_FIELDS:
        item[key] = _number(
            row.get(key),
            duration=key in ("average_view_duration_seconds", "video_duration_seconds"),
        )
    for key in ("video_id", "title", "published_at", *CREATIVE_FIELDS):
        value = row.get(key)
        item[key] = str(value).strip()[:180] if value is not None else ""
    views = item["views"]
    if views and views > 0:
        interactions = sum(item[key] or 0 for key in ("likes", "comments", "shares"))
        item["engagement_rate_percent"] = interactions / views * 100
    else:
        item["engagement_rate_percent"] = None
    avg = item["average_view_duration_seconds"]
    duration = item["video_duration_seconds"]
    supplied_pct = item["average_percentage_viewed"]
    if supplied_pct is not None:
        item["average_percentage_viewed"] = supplied_pct
    elif avg is not None and duration and duration > 0:
        item["average_percentage_viewed"] = avg / duration * 100
    return item


def load_performance(path: str | Path) -> list[dict[str, Any]]:
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"Performance export not found: {source}")
    if source.suffix.lower() == ".csv":
        with source.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
    elif source.suffix.lower() == ".json":
        payload = json.loads(source.read_text(encoding="utf-8"))
        rows = payload if isinstance(payload, list) else payload.get("videos", [])
    else:
        raise ValueError("Use a .csv or .json analytics export.")
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("Analytics export must contain a list of video records.")
    return [normalise_video(row) for row in rows]


def analyse_performance(rows: list[dict[str, Any]]) -> dict[str, Any]:
    videos = [normalise_video(row) for row in rows]
    if not videos:
        return {
            "video_count": 0, "overall": {}, "creative_patterns": [],
            "lessons": ["Add a few video analytics records before drawing conclusions."],
            "caveat": "No analytics were supplied; no performance claims can be made.",
        }

    metrics = ("views", "engagement_rate_percent", "average_percentage_viewed",
               "stayed_to_watch_percent", "impressions_click_through_rate_percent",
               "subscribers_gained")
    overall: dict[str, float] = {}
    for metric in metrics:
        values = [v[metric] for v in videos if v.get(metric) is not None]
        if values:
            overall[metric] = round(statistics.median(values), 2)

    patterns = []
    for field in CREATIVE_FIELDS:
        groups: dict[str, list[dict[str, Any]]] = {}
        for video in videos:
            label = video.get(field, "")
            if label:
                groups.setdefault(label, []).append(video)
        for label, group in groups.items():
            if len(group) < MIN_GROUP_SIZE:
                continue
            group_metrics = {}
            for metric in metrics:
                values = [v[metric] for v in group if v.get(metric) is not None]
                if values:
                    group_metrics[metric] = round(statistics.median(values), 2)
            comparisons = []
            for metric, value in group_metrics.items():
                baseline = overall.get(metric)
                if baseline is not None and baseline > 0:
                    comparisons.append((metric, value / baseline))
            if comparisons:
                strongest_metric, ratio = max(comparisons, key=lambda pair: pair[1])
                patterns.append({
                    "field": field, "value": label, "sample_size": len(group),
                    "median_metrics": group_metrics,
                    "strongest_relative_metric": strongest_metric,
                    "relative_to_channel_median": round(ratio, 2),
                })
    patterns.sort(key=lambda p: p["relative_to_channel_median"], reverse=True)

    lessons = []
    if len(videos) < 3:
        lessons.append("Early sample: collect at least 3 videos before trusting performance patterns.")
    if patterns:
        for pattern in patterns[:5]:
            metric = pattern["strongest_relative_metric"].replace("_", " ")
            ratio = pattern["relative_to_channel_median"]
            direction = "above" if ratio >= 1 else "below"
            lessons.append(
                f"{pattern['field'].replace('_', ' ')}='{pattern['value']}' "
                f"has a median {metric} about {ratio:.2f}x the channel median "
                f"({direction}); sample size {pattern['sample_size']}. Treat as a "
                "creative hypothesis, not proof of causation."
            )
    else:
        lessons.append(
            "No repeated creative labels were supplied. Add hook_type, story_theme, "
            "pacing, visual_style and caption_style to the export to learn which "
            "creative choices are associated with stronger results."
        )
    if "average_percentage_viewed" not in overall and "stayed_to_watch_percent" not in overall:
        lessons.append(
            "Retention metrics are missing. Add average_percentage_viewed and/or "
            "stayed_to_watch_percent from YouTube Studio for better hook and pacing analysis."
        )

    return {
        "video_count": len(videos),
        "overall": overall,
        "creative_patterns": patterns[:20],
        "lessons": lessons,
        "caveat": (
            "Views and engagement are affected by audience size, distribution, topic, "
            "timing and other factors. These descriptive comparisons do not establish "
            "causation. Avoid overfitting one viral result."
        ),
    }


def build_story_guidance(report: dict[str, Any], max_chars: int = 2400) -> str:
    if not report.get("video_count"):
        return ""
    lines = [
        "CREATIVE LEARNING FROM OUR OWN VIDEO ANALYTICS (use as hypotheses, not rules):",
        f"Videos analysed: {report['video_count']}.",
    ]
    for lesson in report.get("lessons", [])[:6]:
        lines.append(f"- {lesson}")
    lines.extend([
        "- Keep the channel's original 3D animated story identity.",
        "- Borrow successful structural principles, never copy another creator's script, characters, footage, or distinctive style.",
        "- Try one or two evidence-backed improvements per new video so results remain interpretable.",
        "- Make a fresh story with a strong first-second visual hook, clear stakes, escalating action, satisfying payoff and a natural loop when it fits.",
        "- Do not promise virality; optimise for audience value and measure the result.",
    ])
    return "\n".join(lines)[:max_chars]


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyse a user-provided LUNAVIKO analytics CSV/JSON export.")
    parser.add_argument("--input", required=True, help="Explicit local CSV or JSON export")
    parser.add_argument("--output", default=str(Path(__file__).resolve().parent / "output" / "performance_insights.json"))
    args = parser.parse_args()
    report = analyse_performance(load_performance(args.input))
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Performance insights saved: {target}")
    print(f"Videos analysed: {report['video_count']}")
    for lesson in report["lessons"]:
        print(f"- {lesson}")


if __name__ == "__main__":
    main()
