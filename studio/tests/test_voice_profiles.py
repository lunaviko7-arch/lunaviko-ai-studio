from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from voice_profiles import (
    delivery_for_profile, edge_delivery_for_profile, edge_voice_for_profile,
    index_voice_profiles, profile_for_scene,
)


class VoiceProfileTests(unittest.TestCase):
    def test_character_profile_selects_edge_voice_by_age_and_gender(self):
        story = {"character_voice_profiles": [
            {"speaker_id": "hero", "age_group": "teen", "voice_gender": "male"}
        ]}
        profiles = index_voice_profiles(story)
        profile = profile_for_scene({"speaker_id": "hero"}, profiles)
        self.assertEqual(edge_voice_for_profile(profile, "en-US-AriaNeural"), "en-US-DavisNeural")

    def test_distinct_profiles_produce_distinct_delivery(self):
        child = {"age_group": "child", "voice_gender": "neutral", "vocal_quality": "bright",
                 "vocal_condition": "natural", "energy": "high"}
        older = {"age_group": "older_adult", "voice_gender": "male", "vocal_quality": "deep",
                 "vocal_condition": "tired", "energy": "low"}
        self.assertNotEqual(delivery_for_profile(child), delivery_for_profile(older))
        self.assertNotEqual(edge_delivery_for_profile(child), edge_delivery_for_profile(older))

    def test_invalid_profiles_are_safely_normalized(self):
        profiles = index_voice_profiles({"character_voice_profiles": [
            {"speaker_id": "villain", "age_group": "unknown", "voice_gender": "alien",
             "vocal_condition": "diagnosis"}
        ]})
        profile = profiles["villain"]
        self.assertEqual(profile["age_group"], "adult")
        self.assertEqual(profile["voice_gender"], "neutral")
        self.assertEqual(profile["vocal_condition"], "natural")

    def test_unknown_speaker_uses_narrator_fallback(self):
        profiles = index_voice_profiles({"character_voice_profiles": []})
        self.assertIsNone(profile_for_scene({"speaker_id": "missing"}, profiles))
        self.assertEqual(edge_voice_for_profile(None, "en-US-AriaNeural"), "en-US-AriaNeural")


if __name__ == "__main__":
    unittest.main()
