#!/usr/bin/env python3
"""Create a structured, original five-scene story draft from a user's idea.

This is a deterministic, template-based starter, not an online AI model.
It needs no API key, paid service, or network access.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def clean_idea(value: str) -> str:
    value = re.sub(r"\s+", " ", value).strip()
    if len(value) < 5:
        raise ValueError("Please enter a story idea with at least 5 characters.")
    if len(value) > 240:
        raise ValueError("Please keep the story idea under 240 characters.")
    return value.rstrip(".!? ")


def make_story(idea: str, video_format: str = "shorts") -> dict:
    idea = clean_idea(idea)
    if video_format not in ("shorts", "landscape"):
        raise ValueError("Video format must be 'shorts' or 'landscape'.")
    resolution = [1080, 1920] if video_format == "shorts" else [1920, 1080]
    subject = idea[0].lower() + idea[1:]
    beats = [
        (
            "A new adventure began in a world full of wonder, with a surprising discovery waiting ahead.",
            f"Wide establishing shot showing the story idea: {subject}. Colourful original family-cartoon illustration, warm cinematic lighting."
        ),
        (
            "But an unexpected problem changed everything.",
            f"Show the main subject from this story: {subject}. A surprising but gentle challenge appears, expressive original 3D cartoon scene."
        ),
        (
            "Just when things seemed difficult, a kind friend appeared.",
            f"Show the main character from this idea: {subject}, meeting a friendly helper. Keep character designs visually consistent; expressive original cartoon scene."
        ),
        (
            "Working together, they found a clever way forward.",
            f"The characters from this idea work together to solve the problem: {subject}. Dynamic cheerful original cartoon scene."
        ),
        (
            "The adventure ended with a happy discovery: courage and kindness make every journey brighter.",
            f"Joyful ending inspired by this story idea: {subject}. Uplifting magical atmosphere and original cartoon style."
        ),
    ]
    scenes = []
    for index, (caption, visual_prompt) in enumerate(beats, start=1):
        scenes.append({
            "image": f"assets/scenes/scene{index}.png",
            "caption": caption,
            "visual_prompt": visual_prompt
        })
    return {
        "title": "A LUNAVIKO Story",
        "idea": idea,
        "fps": 24,
        "scene_duration_seconds": 4,
        "resolution": resolution,
        "scenes": scenes
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Draft a five-scene LUNAVIKO story.")
    parser.add_argument("--idea", required=True, help="Your original story idea.")
    parser.add_argument("--format", choices=("shorts", "landscape"), default="shorts",
                        help="Output layout: vertical Shorts or horizontal landscape video.")
    parser.add_argument("--output", default=str(ROOT / "story.json"))
    args = parser.parse_args()
    story = make_story(args.idea, args.format)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Story draft saved: {output}")
    print("Note: this starter uses templates, not a generative AI model.")


if __name__ == "__main__":
    main()
