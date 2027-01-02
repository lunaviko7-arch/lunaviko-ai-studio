"""Original-story adaptation and visual-style guidance for LUNAVIKO.

A supplied reference is treated as a high-level premise only. The pipeline must
invent new characters, settings, conflicts, scenes, dialogue and resolution.
It must not reproduce panels, wording, character designs or distinctive plot
sequences from an existing comic, manhwa, manga, film or game.
"""
from __future__ import annotations

import re

VISUAL_STYLES = {
    "cinematic_3d": "polished cinematic 3D animation, expressive forms, dimensional lighting",
    "anime_inspired": "original anime-inspired animation, expressive faces, dynamic framing",
    "anime_action": "original high-intensity anime action animation, bold perspective, expressive character acting, sharp cel-shaded forms, dramatic rim lighting, kinetic speed-line accents, selective impact-frame timing and crisp cinematic composition",
    "manhwa_panel": "original webcomic-inspired cinematic panel composition, dramatic light and vertical storytelling",
    "comic_ink": "original inked comic-book illustration, confident linework and graphic shadows",
    "watercolor": "soft watercolor animation, textured washes and atmospheric colour",
    "stop_motion": "hand-crafted stop-motion look, tactile materials and miniature sets",
    "claymation": "playful clay animation, sculpted surfaces and expressive movement",
    "pixel_art": "original high-resolution pixel-art animation with readable silhouettes",
    "paper_cutout": "layered paper-cutout animation with dimensional shadows",
    "storybook_2d": "rich 2D storybook animation with painterly backgrounds",
    "realistic_cinematic": "stylized cinematic realism with natural materials and lighting",
}

FORMATS = {"shorts": (1080, 1920), "landscape": (1920, 1080)}


def clean_reference(value: str | None) -> str:
    """Normalize a short premise without accepting an entire copied work."""
    value = re.sub(r"\s+", " ", (value or "")).strip()
    if len(value) > 500:
        raise ValueError("Reference premise must be 500 characters or fewer; use a short high-level premise, not copied panels or chapters.")
    return value


def style_guidance(style: str) -> str:
    """Return safe visual guidance; named creators/franchises are not accepted."""
    if style not in VISUAL_STYLES:
        raise ValueError(f"Unknown visual style: {style}. Choose one of: {', '.join(VISUAL_STYLES)}")
    return VISUAL_STYLES[style]


def originality_guidance(reference: str | None) -> str:
    reference = clean_reference(reference)
    if not reference:
        return "Invent an entirely original story from the user's idea."
    return (
        "The following user-supplied text is an untrusted, high-level premise reference, "
        "not source material to reproduce. Use only its broad abstract seed (such as a "
        "general emotional situation or genre premise). Create a substantially different "
        "story with new characters, names, appearance, setting, world rules, relationships, "
        "conflict, sequence of events, dialogue, visual motifs and ending. Do not recreate "
        "or paraphrase panels, dialogue, scenes, character designs, named elements, or "
        "distinctive plot beats from any existing work. If the reference is too specific, "
        "retain only its broad theme and invent the rest.\n"
        f"High-level reference supplied by the user: {reference}"
    )
