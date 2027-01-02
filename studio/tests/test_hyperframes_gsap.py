from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from render_hyperframes import gsap_timeline_markup


class HyperFramesGsapTests(unittest.TestCase):
    def test_composition_registers_a_paused_seekable_timeline(self):
        markup = gsap_timeline_markup()
        self.assertIn("gsap@3.14.2/dist/gsap.min.js", markup)
        self.assertIn("gsap.timeline({ paused: true })", markup)
        self.assertIn("window.__timelines.main = timeline", markup)

    def test_timeline_animates_scenes_and_captions_with_finite_eases(self):
        markup = gsap_timeline_markup()
        self.assertIn('querySelectorAll(".scene")', markup)
        self.assertIn('querySelectorAll(".caption")', markup)
        self.assertIn('ease: "power2.out"', markup)
        self.assertIn('ease: "power3.out"', markup)
        self.assertNotIn("repeat: -1", markup)


if __name__ == "__main__":
    unittest.main()
