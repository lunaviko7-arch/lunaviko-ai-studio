from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))
from render_hyperframes import gsap_timeline_markup


class HyperFramesGsapTests(unittest.TestCase):
    def test_composition_registers_a_paused_seekable_timeline(self):
        markup = gsap_timeline_markup()
        self.assertIn("gsap@3.14.2/dist/gsap.min.js", markup)
        self.assertIn("gsap.timeline({ paused: true })", markup)
        self.assertIn("window.__timelines.main = timeline", markup)
        self.assertIn('data-duration', markup)

    def test_timeline_crossfades_scenes_and_animates_captions(self):
        markup = gsap_timeline_markup()
        self.assertIn('querySelectorAll(".scene")', markup)
        self.assertIn('querySelectorAll(".caption")', markup)
        self.assertIn('ease: "power2.out"', markup)
        self.assertIn('ease: "power3.out"', markup)
        self.assertIn("compositionDuration", markup)
        self.assertNotIn("repeat: -1", markup)

    def test_scene_images_overlap_but_caption_timing_stays_on_story_beats(self):
        source = (STUDIO / "render_hyperframes.py").read_text(encoding="utf-8")
        self.assertIn("transition_overlap = min(0.4, duration * 0.25) if index > 1 else 0.0", source)
        self.assertIn('data-start="{image_start:.3f}" data-duration="{image_duration:.3f}"', source)
        self.assertIn('data-start="{cursor:.3f}" data-duration="{duration:.3f}" data-track-index="2"', source)


if __name__ == "__main__":
    unittest.main()
