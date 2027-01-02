#!/usr/bin/env python3
"""Create a structured story draft from an idea using offline templates.

This is a deterministic starter, not a generative AI model. It supports a
five-scene short draft and a twenty-scene longer story draft.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
from story_adaptation import clean_reference, originality_guidance, style_guidance, VISUAL_STYLES


def clean_idea(value: str) -> str:
    value = re.sub(r"\s+", " ", value).strip()
    if len(value) < 5:
        raise ValueError("Please enter a story idea with at least 5 characters.")
    if len(value) > 240:
        raise ValueError("Please keep the story idea under 240 characters.")
    return value.rstrip(".!? ")


def make_story(idea: str, video_format: str = "shorts", story_length: str = "short",
               reference_premise: str | None = None, visual_style: str = "cinematic_3d") -> dict:
    idea = clean_idea(idea)
    reference_premise = clean_reference(reference_premise)
    style_description = style_guidance(visual_style)
    if video_format not in ("shorts", "landscape"):
        raise ValueError("Video format must be 'shorts' or 'landscape'.")
    if story_length not in ("short", "long"):
        raise ValueError("Story length must be 'short' or 'long'.")

    resolution = [1080, 1920] if video_format == "shorts" else [1920, 1080]
    subject = idea[0].lower() + idea[1:]
    short_captions = [
        "A new adventure began in a world full of wonder.",
        "But an unexpected problem changed everything.",
        "Just when things seemed difficult, a kind friend appeared.",
        "Working together, they found a clever way forward.",
        "The adventure ended with a happy discovery: courage and kindness make every journey brighter.",
    ]
    long_captions = [
        "Every great adventure begins with a little spark of curiosity.",
        "Our hero discovered something unusual in a place they knew well.",
        "At first, the discovery seemed like a wonderful surprise.",
        "Then a small problem appeared and changed the plan.",
        "The hero decided not to give up and looked for a solution.",
        "The first attempt did not work, but it revealed an important clue.",
        "A kind new friend arrived and offered to help.",
        "Together, they explored the surroundings and gathered ideas.",
        "They discovered that the problem was bigger than they first imagined.",
        "For a moment, the path forward seemed unclear.",
        "The friends paused, listened, and thought carefully.",
        "A clever idea gave them a fresh plan.",
        "They worked together, each using a different strength.",
        "A final unexpected obstacle tested their teamwork.",
        "They remembered what they had learned along the way.",
        "With patience and courage, they solved the challenge.",
        "The world around them felt brighter after their success.",
        "They thanked everyone who helped during the adventure.",
        "The friends discovered that kindness had made the biggest difference.",
        "And so their journey ended, with another adventure waiting in the future.",
    ]
    captions = short_captions if story_length == "short" else long_captions
    scene_duration_seconds = 4 if story_length == "short" else 11
    scenes = []
    scene_motion = ("scene_push_in", "scene_pan_left", "scene_orbit_soft",
                    "scene_pull_back", "scene_pan_right")
    character_actions = (
        ("walk", "hero", "LunaHero", "walk forward with clear, friendly intent"),
        ("point", "friend", "StoryFriend", "point toward the important clue"),
        ("react", "hero", "LunaHero", "react with a readable surprised expression"),
        ("celebrate", "both", "StoryFriend", "celebrate the teamwork together"),
        ("gentle_idle", "both", "LunaHero", "settle into a warm, relaxed pose"),
    )
    for index, caption in enumerate(captions, start=1):
        visual_prompt = (
            f"Illustrate scene {index} of this original family-friendly story idea: {subject}. "
            "Keep the main characters visually consistent. Use expressive characters, "
            f"clear staging, {style_description}, and a cohesive visual language. " + originality_guidance(reference_premise)
        )
        action, target, speaker, character_motion = character_actions[(index - 1) % len(character_actions)]
        scenes.append({
            "image": f"assets/scenes/scene{index}.png",
            "caption": caption,
            "motion_preset": scene_motion[(index - 1) % len(scene_motion)],
            "character_motion": character_motion,
            "motion_action": action,
            "motion_target": target,
            "speaker_id": speaker,
            "visual_prompt": visual_prompt
        })

    return {
        "title": "A LUNAVIKO Story",
        "idea": idea,
        "story_mode": "inspired_by_premise" if reference_premise else "original",
        "reference_premise": reference_premise,
        "visual_style": visual_style,
        "visual_style_description": style_description,
        "story_length": story_length,
        "video_format": video_format,
        "fps": 24,
        "scene_duration_seconds": scene_duration_seconds,
        "resolution": resolution,
        "scenes": scenes
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Draft a LUNAVIKO story.")
    parser.add_argument("--idea", required=True, help="Your original story idea.")
    parser.add_argument("--format", choices=("shorts", "landscape"), default="shorts",
                        help="Output layout: vertical Shorts or horizontal landscape video.")
    parser.add_argument("--length", choices=("short", "long"), default="short",
                        help="Story length: 5-scene short or 20-scene longer story.")
    parser.add_argument("--output", default=str(ROOT / "story.json"))
    parser.add_argument("--reference-premise", default=None, help="Short high-level premise only; do not paste panels or chapters.")
    parser.add_argument("--visual-style", choices=tuple(VISUAL_STYLES), default="cinematic_3d")
    args = parser.parse_args()
    story = make_story(args.idea, args.format, args.length, args.reference_premise, args.visual_style)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(story, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Story draft saved: {output}")
    print(f"Created {len(story['scenes'])} scenes for a {args.length} story.")
    print("Note: this starter uses templates, not a generative AI model.")


if __name__ == "__main__":
    main()
