#!/usr/bin/env python3
"""Collect public trend signals for LUNAVIKO story inspiration.

Sources:
- Google Trends public RSS feed for India.
- Optional YouTube Data API most-popular video metadata when
  YOUTUBE_DATA_API_KEY is configured.

This is a lightweight inspiration signal, not a full social-listening product.
It does not scrape private accounts, comments, or restricted platform endpoints.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GOOGLE_TRENDS_URL = "https://trends.google.com/trending/rss?geo={region}"
YOUTUBE_API_URL = "https://www.googleapis.com/youtube/v3/videos"
USER_AGENT = "LUNAVIKO-TrendScout/1.0 (public trend metadata)"


def fetch_bytes(url: str, timeout: int = 12) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def google_trends(region: str) -> list[dict]:
    url = GOOGLE_TRENDS_URL.format(region=urllib.parse.quote(region))
    root = ET.fromstring(fetch_bytes(url))
    items = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        traffic = (item.findtext("{https://trends.google.com/trending/rss}approx_traffic") or "").strip()
        if title:
            items.append({"title": title[:180], "traffic": traffic, "source": "Google Trends"})
    return items[:30]


def youtube_trends(region: str, api_key: str) -> list[dict]:
    params = urllib.parse.urlencode({
        "part": "snippet,statistics", "chart": "mostPopular",
        "regionCode": region, "maxResults": 20, "key": api_key,
    })
    payload = json.loads(fetch_bytes(f"{YOUTUBE_API_URL}?{params}").decode("utf-8"))
    items = []
    for video in payload.get("items", []):
        snippet = video.get("snippet", {})
        title = re.sub(r"\s+", " ", snippet.get("title", "")).strip()
        if title:
            items.append({
                "title": title[:180],
                "category_id": snippet.get("categoryId"),
                "channel": snippet.get("channelTitle", "")[:100],
                "views": video.get("statistics", {}).get("viewCount"),
                "source": "YouTube Data API mostPopular",
            })
    return items


def build_brief(region: str = "IN", youtube_key: str | None = None) -> dict:
    region = str(region).strip().upper()
    if not re.fullmatch(r"[A-Z]{2}", region):
        raise ValueError("Region must be a two-letter country code.")
    sources = []
    errors = []
    try:
        sources.extend(google_trends(region))
    except Exception as exc:
        errors.append(f"Google Trends unavailable ({type(exc).__name__}).")
    key = youtube_key or os.environ.get("YOUTUBE_DATA_API_KEY")
    if key:
        try:
            sources.extend(youtube_trends(region, key))
        except Exception as exc:
            errors.append(f"YouTube Data API unavailable ({type(exc).__name__}).")
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "region": region,
        "sources": sorted({item["source"] for item in sources}),
        "signals": sources[:40],
        "errors": errors,
        "note": (
            "Trend signals are inspiration only. Create original, family-friendly "
            "stories; do not copy titles, scripts, characters, audio, or distinctive "
            "creative expression. Search popularity is not a guarantee of views."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect public trend signals for story inspiration.")
    parser.add_argument("--region", default="IN", help="Two-letter region code (default: IN)")
    parser.add_argument("--output", default=str(ROOT / "output" / "trend_brief.json"))
    args = parser.parse_args()
    brief = build_brief(args.region.upper())
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Trend brief saved: {target}")
    print(f"Collected {len(brief['signals'])} public signals from: {', '.join(brief['sources']) or 'no sources'}")
    for error in brief["errors"]:
        print(f"Warning: {error}")
    if not brief["signals"]:
        print("No live trend signals available; continue with the user's original idea.")


if __name__ == "__main__":
    main()
