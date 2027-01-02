from __future__ import annotations

import json
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

import generate_ai_story
import generate_ai_art
import generate_ai_animation
import generate_narration
import discover_trends
import run_studio


class AIGenerationUnitTests(unittest.TestCase):

    def test_pipeline_stage_report_records_and_updates_stages(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            status_path = output / "pipeline_status.json"
            with unittest.mock.patch.object(run_studio, "OUTPUT", output), unittest.mock.patch.object(
                run_studio, "PIPELINE_STATUS", status_path
            ):
                run_studio.record_stage("generate_story", "running")
                report = run_studio.record_stage("generate_story", "completed")
                run_studio.record_stage("generate_narration", "skipped", "No audio file.")
            saved = json.loads(status_path.read_text(encoding="utf-8"))
            self.assertEqual(report["stages"]["generate_story"]["status"], "completed")
            self.assertEqual(saved["stages"]["generate_narration"]["status"], "skipped")
            self.assertIn("updated_at", saved["stages"]["generate_story"])
            self.assertEqual(saved["stages"]["generate_narration"]["detail"], "No audio file.")

    def test_animation_status_reports_fallback_and_disabled_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            fallback = run_studio.write_animation_status(output, animation_ok=False)
            self.assertEqual(fallback["backend"], "AnimateDiff")
            self.assertFalse(fallback["stage_completed"])
            self.assertIn("still artwork", fallback["failed"][0]["reason"])
            saved = json.loads((output / "animation_status.json").read_text(encoding="utf-8"))
            self.assertEqual(saved, fallback)

            disabled = run_studio.write_animation_status(
                output, animation_ok=False, disabled=True
            )
            self.assertEqual(disabled["backend"], "disabled")
            self.assertTrue(disabled["stage_completed"])
            self.assertIn("--no-animation", disabled["note"])

    def test_animation_status_preserves_detailed_generator_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            output.mkdir(exist_ok=True)
            expected = {
                "backend": "AnimateDiff",
                "generated": ["assets/animations/scene1.mp4"],
                "failed": [{"scene": 2, "reason": "out of memory"}],
            }
            (output / "animation_status.json").write_text(
                json.dumps(expected), encoding="utf-8"
            )
            actual = run_studio.write_animation_status(output, animation_ok=False)
            self.assertEqual(actual, expected)

    def test_extract_json_with_surrounding_text_and_fence(self):
        parsed = generate_ai_story.extract_json(
            'Here is the result:\n```json\n{"title":"A Star","scenes":[]}\n```'
        )
        self.assertEqual(parsed["title"], "A Star")
        self.assertEqual(parsed["scenes"], [])

    def test_extract_json_rejects_invalid_output(self):
        with self.assertRaises(ValueError):
            generate_ai_story.extract_json("I cannot provide JSON")

    def test_prompt_requests_scene_count_and_character_consistency(self):
        prompt = generate_ai_story.build_prompt(
            "A little owl finds a glowing seed", "shorts", "short"
        )
        self.assertIn("Exactly 10 scenes", prompt)
        self.assertIn("3-7 words", prompt)
        self.assertIn("character", prompt.lower())
        long_prompt = generate_ai_story.build_prompt(
            "A little owl finds a glowing seed", "landscape", "long"
        )
        self.assertIn("Exactly 20 scenes", long_prompt)
        self.assertIn("landscape", long_prompt)
        self.assertIn("wide horizontal 16:9 composition", long_prompt)
        self.assertIn("vertical 9:16 composition", prompt)
        trend_prompt = generate_ai_story.build_prompt(
            "A little owl finds a glowing seed", "shorts", "short", ["friendship stories", "cute pet videos"]
        )
        self.assertIn("friendship stories", trend_prompt)
        self.assertIn("never copy a trend title", trend_prompt)


    def test_anime_action_prompt_requests_sparse_impact_beats(self):
        prompt = generate_ai_story.build_prompt(
            "A young runner faces a final challenge",
            "shorts",
            "short",
            visual_style="anime_action",
        )
        self.assertIn("high-intensity anime action animation", prompt)
        self.assertIn('"action_beat": false', prompt)
        self.assertIn("2-3 decisive action_beat scenes", prompt)
        self.assertIn("expressive close-ups", prompt)

    def test_ai_story_prompt_honours_selected_visual_style(self):
        watercolor = generate_ai_story.build_prompt(
            "A clockmaker finds a hidden moon",
            "shorts",
            "short",
            visual_style="watercolor",
        )
        self.assertIn("soft watercolor animation", watercolor)
        self.assertIn("characters that fit the selected visual style", watercolor)
        self.assertNotIn("blocky 3D game-avatar", watercolor)
        self.assertNotIn("Do not make flat 2D storybook art", watercolor)

        pixel = generate_ai_story.build_prompt(
            "A clockmaker finds a hidden moon",
            "landscape",
            "long",
            visual_style="pixel_art",
        )
        self.assertIn("original high-resolution pixel-art animation", pixel)
        self.assertIn("landscape", pixel)

    def test_scene_art_prompt_repeats_character_identity_guide(self):
        story = {
            "character_bible": [
                "Milo is a small blue owl with amber eyes and a red scarf."
            ],
            "visual_style": "watercolor",
            "visual_style_description": "soft watercolor animation with textured washes",
        }
        scene = {
            "visual_prompt": "Milo discovers a glowing seed in a forest."
        }
        prompt = generate_ai_art.build_prompt(story, scene)
        self.assertIn("Milo is a small blue owl", prompt)
        self.assertIn("amber eyes and a red scarf", prompt)
        self.assertIn("do not redesign", prompt)
        self.assertIn("glowing seed", prompt)
        self.assertIn("soft watercolor animation", prompt)
        self.assertNotIn("blocky game-avatar", prompt)

    def test_animation_story_validation_rejects_malformed_scenes_before_gpu(self):
        with self.assertRaisesRegex(ValueError, "JSON object"):
            generate_ai_animation.validate_story_data({"scenes": ["not a scene"]})
        with self.assertRaisesRegex(ValueError, "visual_prompt"):
            generate_ai_animation.validate_story_data({"scenes": [{"caption": "Missing art"}]})
        with self.assertRaisesRegex(ValueError, "non-empty"):
            generate_ai_animation.validate_story_data({"scenes": []})

    def test_animation_story_validation_extracts_only_string_character_details(self):
        scenes, identity = generate_ai_animation.validate_story_data({
            "character_bible": ["Milo is a blue owl.", {"unexpected": "value"}, "Nori is a fox."],
            "scenes": [{"visual_prompt": "Milo meets Nori."}]
        })
        self.assertEqual(len(scenes), 1)
        self.assertEqual(identity, "Milo is a blue owl.; Nori is a fox.")

    def test_atomic_scene_image_save_preserves_previous_image_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "scene1.png"
            target.write_bytes(b"previous-good-image")
            temporary = target.with_name("scene1_generating.png")
            image = generate_ai_art.Image.new("RGB", (8, 8), "red")
            with unittest.mock.patch.object(
                generate_ai_art.Image.Image, "save",
                side_effect=OSError("simulated image encoder failure")
            ):
                with self.assertRaisesRegex(OSError, "encoder failure"):
                    generate_ai_art.save_scene_image_atomic(image, target)
            self.assertEqual(target.read_bytes(), b"previous-good-image")
            self.assertFalse(temporary.exists())

    def test_atomic_scene_image_save_replaces_target_only_after_complete_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "scene1.png"
            target.write_bytes(b"previous-image")
            image = generate_ai_art.Image.new("RGB", (8, 8), "blue")
            generate_ai_art.save_scene_image_atomic(image, target)
            with generate_ai_art.Image.open(target) as saved:
                self.assertEqual(saved.size, (8, 8))
                self.assertEqual(saved.getpixel((0, 0)), (0, 0, 255))
            self.assertFalse(target.with_name("scene1_generating.png").exists())

    def test_narration_write_failure_preserves_previous_valid_wav(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            target = output / "narration.wav"
            target.write_bytes(b"previous-valid-narration")
            samples = generate_narration.array("h", [0, 100, -100, 0])
            with unittest.mock.patch.object(
                generate_narration.wave, "open",
                side_effect=OSError("simulated WAV encoder failure")
            ):
                with self.assertRaisesRegex(OSError, "encoder failure"):
                    generate_narration.write_narration_outputs(
                        output, samples, 22050, {"scene_durations": [1.0]}
                    )
            self.assertEqual(target.read_bytes(), b"previous-valid-narration")
            self.assertFalse((output / "narration_generating.wav").exists())
            self.assertFalse((output / "narration_timing_generating.json").exists())

    def test_narration_outputs_are_validated_and_written_atomically(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            samples = generate_narration.array("h", [0, 100, -100, 0])
            timing = {"scene_durations": [1.0], "total_duration_seconds": 1.0}
            audio_path, timing_path = generate_narration.write_narration_outputs(
                output, samples, 22050, timing
            )
            channels, width, rate, frames = generate_narration.wav_info(audio_path)
            self.assertEqual((channels, width, rate), (1, 2, 22050))
            self.assertEqual(len(frames), 8)
            self.assertEqual(json.loads(timing_path.read_text()), timing)
            self.assertFalse((output / "narration_generating.wav").exists())

    def test_narration_output_rejects_invalid_scene_timing(self):
        with tempfile.TemporaryDirectory() as tmp:
            for invalid in (float("inf"), True, False, 0, 61):
                with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "scene durations"):
                    generate_narration.write_narration_outputs(
                        Path(tmp), generate_narration.array("h", [0, 1]), 22050,
                        {"scene_durations": [invalid]}
                    )

    def test_atomic_animation_clip_preserves_previous_output_on_writer_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "scene1.mp4"
            destination.write_bytes(b"previous-good-clip")
            temporary = destination.with_name("scene1_generating.mp4")

            class BrokenWriter:
                def append_data(self, frame):
                    temporary.write_bytes(b"partial-clip")
                    raise OSError("simulated animation writer failure")

                def close(self):
                    pass

            with unittest.mock.patch.object(
                generate_ai_animation.imageio, "get_writer", return_value=BrokenWriter()
            ):
                with self.assertRaisesRegex(OSError, "writer failure"):
                    generate_ai_animation.save_clip(
                        [generate_ai_art.Image.new("RGB", (8, 8), "red")],
                        destination, 8, (8, 8)
                    )
            self.assertEqual(destination.read_bytes(), b"previous-good-clip")
            self.assertFalse(temporary.exists())

    def test_atomic_animation_clip_replaces_target_only_after_valid_encoding(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "scene1.mp4"
            destination.write_bytes(b"previous-clip")
            temporary = destination.with_name("scene1_generating.mp4")

            class FakeWriter:
                def append_data(self, frame):
                    temporary.write_bytes(b"encoded-clip")

                def close(self):
                    pass

            class FakeReader:
                def __iter__(self):
                    return iter([[[0, 0, 0]]])

                def close(self):
                    pass

            with (
                unittest.mock.patch.object(
                    generate_ai_animation.imageio, "get_writer", return_value=FakeWriter()
                ),
                unittest.mock.patch.object(
                    generate_ai_animation.imageio, "get_reader", return_value=FakeReader()
                ),
            ):
                generate_ai_animation.save_clip(
                    [generate_ai_art.Image.new("RGB", (8, 8), "blue")],
                    destination, 8, (8, 8)
                )
            self.assertEqual(destination.read_bytes(), b"encoded-clip")
            self.assertFalse(temporary.exists())

    def test_save_clip_rejects_empty_animation_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "empty.mp4"
            with unittest.mock.patch.object(
                generate_ai_animation.imageio, "get_writer"
            ) as get_writer:
                with self.assertRaisesRegex(ValueError, "no frames"):
                    generate_ai_animation.save_clip([], destination, 8, (384, 672))
                get_writer.assert_not_called()
            self.assertFalse(destination.exists())

    def test_animation_options_validate_before_gpu_loading(self):
        generate_ai_animation.validate_options(16, 10, 8, "shorts")
        generate_ai_animation.validate_options(24, 50, 24, "landscape")
        for options in (
            (7, 10, 8, "shorts"),
            (25, 10, 8, "shorts"),
            (16, 0, 8, "shorts"),
            (16, 51, 8, "shorts"),
            (16, 10, 0, "shorts"),
            (16, 10, 25, "shorts"),
            (16, 10, 8, "square"),
        ):
            with self.subTest(options=options), self.assertRaises(ValueError):
                generate_ai_animation.validate_options(*options)

    def test_animation_prompt_includes_identity_camera_and_motion(self):
        story = {
            "character_bible": [
                "Milo is a small blue owl with amber eyes and a red scarf."
            ]
        }
        scene = {
            "visual_prompt": "Milo flies above a moonlit forest.",
            "camera_direction": "low-angle tracking shot with a gentle push-in",
            "character_motion": "Milo flaps his wings and turns toward the glowing moon."
        }
        prompt = generate_ai_animation.build_prompt(story, scene)
        self.assertIn("Milo is a small blue owl", prompt)
        self.assertIn("do not redesign", prompt)
        self.assertIn("low-angle tracking shot", prompt)
        self.assertIn("flaps his wings", prompt)
        self.assertIn("smooth continuous motion", prompt)

    def test_animation_prompt_respects_selected_visual_style_and_action_beats(self):
        story = {
            "visual_style": "anime_action",
            "visual_style_description": "original high-intensity anime action animation",
            "character_bible": ["Rin is an original runner with a teal jacket and silver shoes."],
        }
        scene = {
            "visual_prompt": "Rin sprints through a rain-lit arena.",
            "camera_direction": "low-angle tracking shot with a fast push-in",
            "character_motion": "Rin accelerates and plants one foot before a sharp turn.",
            "action_beat": True,
        }
        prompt = generate_ai_animation.build_prompt(story, scene)
        self.assertIn("original high-intensity anime action animation", prompt)
        self.assertIn("Key action beat", prompt)
        self.assertIn("strong foreshortening", prompt)
        self.assertNotIn("blocky 3D game-cinematic", prompt)
        self.assertIn("Rin is an original runner", prompt)

    def test_ai_art_prompt_handles_string_character_bible(self):
        prompt = generate_ai_art.build_prompt(
            {"character_bible": "Nori is a tiny orange fox with a green scarf."},
            {"visual_prompt": "Nori runs through a sunny meadow."}
        )
        self.assertIn("Nori is a tiny orange fox", prompt)
        self.assertIn("green scarf", prompt)
        self.assertIn("sunny meadow", prompt)

    def test_trend_brief_uses_available_public_sources_and_records_limits(self):
        with unittest.mock.patch.object(discover_trends, "google_trends", return_value=[
            {"title": "Friendship stories", "source": "Google Trends"}
        ]), unittest.mock.patch.object(discover_trends, "youtube_trends", return_value=[
            {"title": "Popular animation videos", "source": "YouTube Data API mostPopular"}
        ]):
            brief = discover_trends.build_brief("IN", "fake-test-key")
        self.assertEqual(len(brief["signals"]), 2)
        self.assertIn("Google Trends", brief["sources"])
        self.assertIn("YouTube Data API mostPopular", brief["sources"])
        self.assertIn("do not copy", brief["note"])


if __name__ == "__main__":
    unittest.main()
