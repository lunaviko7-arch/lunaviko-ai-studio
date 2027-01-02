import sys
import tempfile
import unittest
import wave
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

from creative_director import (
    build_audio_timeline, build_editable_timeline, creative_review,
    ease_value, frame_to_seconds, generate_tone_sfx, motion_profile,
    rank_media_candidates, validate_environment_profile, build_environment_keyframes,
    detect_canon_conflicts, apply_canon_update, search_openverse,
)


class CreativeDirectorFoundationTests(unittest.TestCase):
    def test_easing_is_bounded_and_monotonic(self):
        values = [ease_value(i / 20) for i in range(21)]
        self.assertEqual(values[0], 0)
        self.assertEqual(values[-1], 1)
        self.assertEqual(values, sorted(values))

    def test_motion_profile_is_deterministic_metadata(self):
        profile = motion_profile("run", 48, 24)
        self.assertEqual(profile["duration_seconds"], 2)
        self.assertEqual(profile["interpolation"], "smoothstep")
        with self.assertRaises(ValueError):
            motion_profile("teleport", 24)

    def test_frame_accurate_audio_timeline_orders_same_frame_deterministically(self):
        timeline = build_audio_timeline([
            {"frame": 24, "asset": "step.wav", "id": "z"},
            {"frame": 12, "asset": "whoosh.wav", "id": "a"},
            {"frame": 24, "asset": "hit.wav", "id": "b"},
        ], 24)
        self.assertEqual([x["id"] for x in timeline["events"]], ["a", "b", "z"])
        self.assertEqual(timeline["events"][0]["start_seconds"], 0.5)
        self.assertEqual(frame_to_seconds(48, 24), 2.0)

    def test_audio_timeline_rejects_invalid_frame(self):
        with self.assertRaises(ValueError):
            build_audio_timeline([{"frame": -1, "asset": "x.wav"}], 24)

    def test_audio_timeline_validates_frame_rate_even_without_events(self):
        with self.assertRaises(ValueError):
            build_audio_timeline([], 0)

    def test_audio_timeline_rejects_non_finite_gain(self):
        with self.assertRaises(ValueError):
            build_audio_timeline([{"frame": 0, "asset": "hit.wav", "gain_db": float("nan")}], 24)

    def test_procedural_sfx_is_valid_wav(self):
        with tempfile.TemporaryDirectory() as temp:
            path = generate_tone_sfx(Path(temp) / "impact.wav", kind="stylized_impact")
            with wave.open(str(path), "rb") as wav:
                self.assertEqual(wav.getnchannels(), 1)
                self.assertEqual(wav.getframerate(), 44100)
                self.assertGreater(wav.getnframes(), 0)

    def test_procedural_sfx_rejects_invalid_parameters(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                generate_tone_sfx(Path(temp) / "bad.wav", duration=float("nan"))
            with self.assertRaises(ValueError):
                generate_tone_sfx(Path(temp) / "bad-rate.wav", sample_rate=44100.5)

    def test_openverse_media_type_is_validated_before_network_access(self):
        with self.assertRaisesRegex(ValueError, "media_type"):
            search_openverse("forest", media_type="video")

    def test_media_picker_ranks_licensed_relevant_candidates(self):
        results = rank_media_candidates({"caption": "magical forest mystery"}, [
            {"id": "weak", "title": "city traffic", "tags": [], "quality": 0.4},
            {"id": "strong", "title": "forest magic", "tags": ["mystery"],
             "quality": 0.9, "resolution_score": 0.9,
             "license": "CC-BY", "source_url": "https://example.org/asset",
             "rights_verified": True},
        ])
        self.assertEqual(results[0]["id"], "strong")
        self.assertTrue(results[0]["approved_for_use"])
        self.assertFalse(results[1]["approved_for_use"])

    def test_editable_timeline_has_separate_tracks(self):
        with tempfile.TemporaryDirectory() as temp:
            path = build_editable_timeline({
                "name": "Test Short", "fps": 24, "duration_seconds": 5,
                "picture": [{"path": "scene.mp4", "start_seconds": 0, "duration_seconds": 5}],
                "dialogue": [{"path": "voice.wav", "start_seconds": 0, "duration_seconds": 4}],
                "foley": [{"path": "step.wav", "start_seconds": 1, "duration_seconds": 0.2}],
            }, Path(temp) / "project.otio")
            import json
            data = json.loads(path.read_text())
            tracks = data["tracks"]["children"]
            self.assertEqual([x["name"] for x in tracks],
                             ["picture", "dialogue", "music", "ambience", "foley", "captions", "effects"])
            self.assertEqual(tracks[0]["children"][0]["media_reference"]["target_url"], "scene.mp4")

    def test_environment_profile_is_bounded_and_keyframes_are_ordered(self):
        profile = validate_environment_profile({"preset": "night_mist", "fog_density": 0.3})
        self.assertEqual(profile["weather"], "mist")
        frames = build_environment_keyframes([
            {"at_seconds": 2, "profile": {"preset": "golden_hour"}},
            {"at_seconds": 1, "profile": {"preset": "night_mist"}},
        ], fps=24, duration_seconds=5)
        self.assertEqual([item["frame"] for item in frames], [24, 48])

    def test_environment_profile_rejects_out_of_range_values(self):
        with self.assertRaises(ValueError):
            validate_environment_profile({"preset": "clear_day", "fog_density": 1.5})

    def test_story_canon_conflicts_require_explicit_approval(self):
        canon = {"hero_outfit": "blue jacket", "open_mystery": "glowing map"}
        update = {"hero_outfit": "red jacket", "new_event": "found a key"}
        self.assertEqual(detect_canon_conflicts(canon, update)[0]["field"], "hero_outfit")
        with self.assertRaisesRegex(ValueError, "require approval"):
            apply_canon_update(canon, update)
        merged = apply_canon_update(canon, update, approve_conflicts=True)
        self.assertEqual(merged["hero_outfit"], "red jacket")
        self.assertEqual(canon["hero_outfit"], "blue jacket")
        self.assertEqual(merged["_change_log"][-1]["conflicts"], ["hero_outfit"])
        self.assertTrue(merged["_change_log"][-1]["conflicts_approved"])

    def test_creative_review_is_advisory_and_never_approves_publish(self):
        report = creative_review({"shots": [
            {"caption": "A", "camera": {"id": "wide"}, "motion_preset": "idle"},
            {"caption": "B", "camera": {"id": "wide"}, "motion_preset": "idle"},
        ]}, audio_events=[])
        self.assertFalse(report["automated_publish_approval"])
        self.assertTrue(report["issues"])


if __name__ == "__main__":
    unittest.main()
