import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from advanced_media import build_viseme_events, inspect_media, mix_audio_tracks, viseme_for_phoneme, review_openverse_rights, phonemize_words_with_espeak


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

    def test_espeak_phonemizer_attaches_ipa_tokens_to_timed_words(self):
        fake = type("Result", (), {"returncode": 0, "stdout": "m_æ_p", "stderr": ""})()
        with patch("advanced_media.shutil.which", return_value="/usr/bin/espeak-ng"), \
             patch("advanced_media.subprocess.run", return_value=fake):
            result = phonemize_words_with_espeak([{"text": "map", "start": 0.1, "end": 0.6}])
        self.assertEqual(result[0]["phonemes"], ["m", "æ", "p"])
        self.assertEqual(result[0]["phonemizer"], "espeak-ng")

    def test_audio_mixer_uses_sidechain_ducking_and_limiter(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            video, narration, music = root / "in.mp4", root / "voice.wav", root / "music.wav"
            output = root / "out.mp4"
            for path in (video, narration, music):
                path.write_bytes(b"fixture")
            def fake_run(command, **kwargs):
                output.write_bytes(b"mixed")
                return type("Result", (), {"returncode": 0, "stderr": ""})()
            with patch("advanced_media.shutil.which", return_value="/usr/bin/ffmpeg"), \
                 patch("advanced_media.subprocess.run", side_effect=fake_run) as runner:
                mix_audio_tracks(video, output, narration=narration, music=music, duration=4)
            graph = runner.call_args.args[0][runner.call_args.args[0].index("-filter_complex") + 1]
            self.assertIn("sidechaincompress", graph)
            self.assertIn("alimiter", graph)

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
