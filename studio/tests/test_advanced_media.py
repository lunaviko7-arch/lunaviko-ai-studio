import json
import tempfile
import unittest
from pathlib import Path

from advanced_media import build_viseme_events, inspect_media, mix_audio_tracks, viseme_for_phoneme, review_openverse_rights


class AdvancedMediaTests(unittest.TestCase):
    def test_phoneme_to_viseme_mapping(self):
        self.assertEqual(viseme_for_phoneme("P"), "closed")
        self.assertEqual(viseme_for_phoneme("F"), "teeth_lip")
        self.assertEqual(viseme_for_phoneme("AA1"), "open")

    def test_viseme_timing_uses_phoneme_estimates_when_available(self):
        events = build_viseme_events([{"text": "map", "start": 0.2, "end": 0.8,
                                       "phonemes": ["M", "AE", "P"]}],
                                     fps=24, duration_seconds=1)
        self.assertEqual([e["viseme"] for e in events], ["closed", "open", "closed"])
        self.assertTrue(all(e["end_frame"] > e["frame"] for e in events))

    def test_word_fallback_is_labelled(self):
        events = build_viseme_events([{"text": "hello", "start": 0, "end": 0.4}],
                                     fps=24, duration_seconds=1)
        self.assertEqual(events[0]["alignment"], "word_fallback")

    def test_viseme_rejects_out_of_bounds_timestamps(self):
        with self.assertRaises(ValueError):
            build_viseme_events([{"text": "bad", "start": 0.8, "end": 1.2}],
                                fps=24, duration_seconds=1)

    def test_ipa_viseme_mapping(self):
        self.assertEqual(viseme_for_phoneme("æ"), "open")
        self.assertEqual(viseme_for_phoneme("m"), "closed")
        self.assertEqual(viseme_for_phoneme("θ"), "tongue")

    def test_noncommercial_licence_blocked_for_commercial_project(self):
        report = review_openverse_rights({
            "license": "by-nc", "source_url": "https://example.org/source",
            "attribution": "Creator name",
        }, commercial_use=True, modifications=True, creator_approved=True)
        self.assertFalse(report["eligible_for_requested_use"])
        self.assertTrue(report["manual_source_review_required"])

    def test_attribution_and_creator_approval_are_required(self):
        candidate = {"license": "by", "source_url": "https://example.org/source"}
        report = review_openverse_rights(candidate)
        self.assertFalse(report["eligible_for_requested_use"])
        self.assertFalse(report["creator_approved"])

    def test_inspector_handles_missing_media(self):
        report = inspect_media("not-a-real-video.mp4")
        self.assertEqual(report["checks"]["file"]["status"], "failed")


if __name__ == "__main__":
    unittest.main()
