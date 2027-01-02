"""Small real-FFmpeg smoke renders for both supported aspect ratios."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
import wave
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import create_video
import package_output


class RenderSmokeTests(unittest.TestCase):
    def test_anime_action_finish_adds_visible_accents_and_selective_impact_flash(self):
        source = Image.new("RGB", (160, 288), (80, 100, 130))
        subtle = create_video.anime_action_frame(source, 0.2, 0, intensity=0.45)
        impact_mid = create_video.anime_action_frame(source, 0.52, 0, intensity=0.9, impact=True)
        impact_outside = create_video.anime_action_frame(source, 0.1, 0, intensity=0.9, impact=True)
        self.assertNotEqual(list(source.getdata()), list(subtle.getdata()))
        self.assertNotEqual(list(impact_mid.getdata()), list(impact_outside.getdata()))
        # Repeated rendering is deterministic, avoiding distracting random shake.
        self.assertEqual(
            list(impact_mid.getdata()),
            list(create_video.anime_action_frame(source, 0.52, 0, intensity=0.9, impact=True).getdata()),
        )
        self.assertEqual(create_video.anime_action_frame(source, 0.5, 0, intensity=0), source)

    def _write_silent_wav(self, path: Path, duration: float = 1.0) -> None:
        sample_rate = 8000
        frames = int(sample_rate * duration)
        with wave.open(str(path), "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(sample_rate)
            audio.writeframes(b"\x00\x00" * frames)

    def test_real_render_audio_mux_and_full_decode_portrait_and_landscape(self):
        cases = {
            "portrait": [160, 288],
            "landscape": [288, 160],
        }
        for label, resolution in cases.items():
            with self.subTest(format=label), tempfile.TemporaryDirectory() as tmp:
                output_dir = Path(tmp) / "output"
                output_dir.mkdir()
                story = Path(tmp) / "story.json"
                story.write_text(json.dumps({
                    "title": "LUNAVIKO smoke test",
                    "resolution": resolution,
                    "fps": 6,
                    "scene_duration_seconds": 0.5,
                    "transition_seconds": 0,
                    "scenes": [{"caption": "Smoke test"}],
                }), encoding="utf-8")
                self._write_silent_wav(output_dir / "narration.wav")

                video = output_dir / "lunaviko_short.mp4"
                create_video.render(story, video)
                self.assertTrue(video.is_file())
                self.assertGreater(video.stat().st_size, 0)

                report = package_output.build_media_report(video, output_dir, story)
                self.assertEqual(report["probe"]["status"], "passed", report)
                self.assertEqual(report["decode"]["status"], "passed", report)
                self.assertTrue(report["probe"]["has_audio"], report)
                self.assertEqual(report["probe"]["width"], resolution[0], report)
                self.assertEqual(report["probe"]["height"], resolution[1], report)
                self.assertEqual(report["review_status"], "checks_passed", report)

                # Deliberately wrong delivery requirements must downgrade the QA result.
                story.write_text(json.dumps({
                    "resolution": [999, 999],
                    "scenes": [{"caption": "Mismatch check"}],
                }), encoding="utf-8")
                (output_dir / "narration_timing.json").write_text(
                    json.dumps({"scene_durations": [4.0]}), encoding="utf-8"
                )
                mismatch = package_output.build_media_report(video, output_dir, story)
                self.assertEqual(mismatch["expectations"]["status"], "failed", mismatch)
                self.assertEqual(mismatch["review_status"], "needs_manual_review", mismatch)


if __name__ == "__main__":
    unittest.main()
