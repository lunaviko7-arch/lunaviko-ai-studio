from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
import wave
from unittest.mock import patch
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageChops, ImageDraw

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

import create_video
import generate_story
import generate_ai_story
import generate_art
import prepare_publish
import package_output
import discover_trends
import generate_subtitles
from generate_subtitles import timestamp


class PipelineTests(unittest.TestCase):

    def test_review_package_includes_optional_blender_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "lunaviko_short.mp4").write_bytes(b"standard-draft")
            (folder / "lunaviko_3d_short.mp4").write_bytes(b"3d-draft")
            (folder / "lunaviko_3d_short.production_project.json").write_text('{"schema_version": 1}', encoding="utf-8")
            (folder / "lunaviko_3d_short.shot_plan.json").write_text('{"shots": []}', encoding="utf-8")
            story = folder / "story.json"
            story.write_text(json.dumps({"scenes": []}), encoding="utf-8")
            with patch.object(sys, "argv", [
                "package_output.py", "--output-dir", str(folder), "--story", str(story)
            ]):
                package_output.main()
            with zipfile.ZipFile(folder / "lunaviko_review_package.zip") as archive:
                self.assertIn("lunaviko_3d_short.mp4", archive.namelist())
                self.assertIn("lunaviko_3d_short.production_project.json", archive.namelist())
                self.assertIn("lunaviko_3d_short.shot_plan.json", archive.namelist())

    def test_offline_art_varies_between_repeated_story_beats(self):
        first = generate_art.make_scene(0, "LUNAVIKO", "A robot finds a river")
        later = generate_art.make_scene(5, "LUNAVIKO", "A robot finds a river")
        self.assertNotEqual(list(first.getdata()), list(later.getdata()))

    def test_ai_story_prompt_receives_previous_series_canon(self):
        prompt = generate_ai_story.build_prompt(
            "A friend finds a glowing map", "shorts", "short",
            continuity_context={
                "characters": {"Luna": {"appearance": "blue jacket"}},
                "open_threads": ["Who sent the map?"],
                "recent_episodes": [{"summary": "Luna found a map."}],
            },
        )
        self.assertIn("blue jacket", prompt)
        self.assertIn("Who sent the map?", prompt)
        self.assertIn("Luna found a map.", prompt)

    def test_ai_story_json_write_is_atomic_and_keeps_unicode(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "story.json"
            target.parent.mkdir()
            target.write_text('{"previous": true}\\n', encoding="utf-8")
            payload = {"title": "தமிழ் கதை", "scenes": [{"caption": "नमस्ते"}]}
            generate_ai_story.atomic_write_json(target, payload)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), payload)
            self.assertEqual([p.name for p in target.parent.iterdir()], ["story.json"])
    def test_failed_video_render_preserves_previous_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            artwork = folder / "scene.png"
            Image.new("RGB", (96, 160), (90, 120, 170)).save(artwork)
            story_path = folder / "story.json"
            story_path.write_text(json.dumps({
                "fps": 4,
                "scene_duration_seconds": 0.5,
                "transition_seconds": 0,
                "resolution": [96, 160],
                "scenes": [{"image": str(artwork), "caption": "Failure test"}],
            }), encoding="utf-8")
            output = folder / "existing.mp4"
            output.write_bytes(b"previous-good-video")

            class BrokenWriter:
                def append_data(self, frame):
                    raise OSError("simulated disk write failure")

                def close(self):
                    # Simulate an encoder flushing a partial file during shutdown.
                    (folder / "existing_rendering.mp4").write_bytes(b"partial-render")

            with patch.object(create_video.imageio, "get_writer", return_value=BrokenWriter()):
                with self.assertRaises(OSError):
                    create_video.render(story_path, output)

            self.assertEqual(output.read_bytes(), b"previous-good-video")
            self.assertFalse((folder / "existing_rendering.mp4").exists())
            self.assertFalse((folder / "existing_audio.mp4").exists())

    def test_animation_reader_close_failure_falls_back_to_still_art(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "broken.mp4"
            clip.write_bytes(b"placeholder")

            class BrokenReader:
                def __iter__(self):
                    return iter([])

                def close(self):
                    raise RuntimeError("decoder cleanup failed")

            with patch.object(create_video.imageio, "get_reader", return_value=BrokenReader()):
                self.assertEqual(create_video.load_animation_frames(clip), [])

    def test_animation_reader_with_zero_frames_falls_back_to_still_art(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "empty.mp4"
            clip.write_bytes(b"placeholder")

            class EmptyReader:
                def __iter__(self):
                    return iter([])

                def close(self):
                    pass

            with patch.object(create_video.imageio, "get_reader", return_value=EmptyReader()):
                self.assertEqual(create_video.load_animation_frames(clip), [])

    def test_animation_reader_unexpected_decode_error_falls_back_to_still_art(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "decoder-error.mp4"
            clip.write_bytes(b"placeholder")

            class ErrorReader:
                def __iter__(self):
                    raise EOFError("decoder ended unexpectedly")

                def close(self):
                    pass

            with patch.object(create_video.imageio, "get_reader", return_value=ErrorReader()):
                self.assertEqual(create_video.load_animation_frames(clip), [])

    def test_animation_reader_unexpected_close_error_falls_back_to_still_art(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "close-error.mp4"
            clip.write_bytes(b"placeholder")

            class CloseErrorReader:
                def __iter__(self):
                    return iter([])

                def close(self):
                    raise EOFError("decoder cleanup ended unexpectedly")

            with patch.object(create_video.imageio, "get_reader", return_value=CloseErrorReader()):
                self.assertEqual(create_video.load_animation_frames(clip), [])

    def test_media_report_records_duration_dimensions_and_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            video = folder / "sample.mp4"
            video.write_bytes(b"mock-video")
            (folder / "asset_rights_manifest.json").write_text(
                json.dumps({"assets": []}), encoding="utf-8"
            )
            details = (
                "Duration: 00:00:02.50, start: 0.000000, bitrate: 1200 kb/s\\n"
                "Stream #0:0: Video: h264, yuv420p, 1080x1920\n"
                "Stream #0:1: Audio: aac, 44100 Hz, stereo"
            )
            fake_result = type("ProbeResult", (), {"stderr": details, "stdout": ""})()
            with (
                patch.object(package_output.imageio_ffmpeg, "get_ffmpeg_exe", return_value="ffmpeg"),
                patch.object(package_output.subprocess, "run", return_value=fake_result),
            ):
                report = package_output.build_media_report(video, folder)
            self.assertEqual(report["probe"]["status"], "passed")
            self.assertEqual(report["probe"]["duration_seconds"], 2.5)
            self.assertEqual(report["probe"]["width"], 1080)
            self.assertEqual(report["probe"]["height"], 1920)
            self.assertTrue(report["probe"]["has_audio"])
            self.assertEqual(report["review_status"], "checks_passed")
            self.assertFalse(report["assets"]["subtitles.srt"]["present"])

    def test_media_report_requires_full_video_decode_to_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            video = folder / "decode-error.mp4"
            video.write_bytes(b"mock-video")
            details = (
                "Duration: 00:00:02.50, start: 0.000000, bitrate: 1200 kb/s\\n"
                "Stream #0:0: Video: h264, yuv420p, 1080x1920\\n"
                "Stream #0:1: Audio: aac, 44100 Hz, stereo"
            )
            probe_result = type("ProbeResult", (), {"stderr": details, "stdout": "", "returncode": 1})()
            decode_result = type("DecodeResult", (), {"stderr": "corrupt frame", "stdout": "", "returncode": 1})()
            with (
                patch.object(package_output.imageio_ffmpeg, "get_ffmpeg_exe", return_value="ffmpeg"),
                patch.object(package_output.subprocess, "run", side_effect=[probe_result, decode_result]),
            ):
                report = package_output.build_media_report(video, folder)
            self.assertEqual(report["probe"]["status"], "passed")
            self.assertEqual(report["decode"]["status"], "failed")
            self.assertEqual(report["review_status"], "needs_manual_review")
            self.assertTrue(any("decode errors" in warning for warning in report["warnings"]))

    def test_media_report_flags_missing_or_empty_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            missing = package_output.build_media_report(folder / "missing.mp4", folder)
            self.assertEqual(missing["probe"]["status"], "failed")
            self.assertEqual(missing["review_status"], "needs_manual_review")
            empty = folder / "empty.mp4"
            empty.write_bytes(b"")
            report = package_output.build_media_report(empty, folder)
            self.assertEqual(report["video"]["size_bytes"], 0)
            self.assertEqual(report["probe"]["status"], "failed")
            self.assertTrue(any("missing or empty" in warning for warning in report["warnings"]))

    def test_media_report_blocks_when_asset_rights_manifest_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            video = folder / "sample.mp4"
            video.write_bytes(b"mock-video")
            details = (
                "Duration: 00:00:02.50, start: 0.000000, bitrate: 1200 kb/s\\n"
                "Stream #0:0: Video: h264, yuv420p, 720x1280\\n"
                "Stream #0:1: Audio: aac, 44100 Hz, stereo"
            )
            probe_result = type("ProbeResult", (), {"stderr": details, "stdout": ""})()
            decode_result = type("DecodeResult", (), {"returncode": 0})()
            with (
                patch.object(package_output.imageio_ffmpeg, "get_ffmpeg_exe", return_value="ffmpeg"),
                patch.object(package_output.subprocess, "run", side_effect=[probe_result, decode_result]),
            ):
                report = package_output.build_media_report(video, folder)
            self.assertFalse(report["asset_rights"]["publish_allowed"])
            self.assertEqual(report["review_status"], "needs_manual_review")
            self.assertTrue(any("manifest is missing" in warning for warning in report["warnings"]))

    def test_media_report_flags_missing_audio_for_manual_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            video = folder / "silent.mp4"
            video.write_bytes(b"mock-video")
            details = (
                "Duration: 00:00:02.50, start: 0.000000, bitrate: 1200 kb/s\\n"
                "Stream #0:0: Video: h264, yuv420p, 1080x1920"
            )
            fake_result = type("ProbeResult", (), {"stderr": details, "stdout": ""})()
            with (
                patch.object(package_output.imageio_ffmpeg, "get_ffmpeg_exe", return_value="ffmpeg"),
                patch.object(package_output.subprocess, "run", return_value=fake_result),
            ):
                report = package_output.build_media_report(video, folder)
            self.assertEqual(report["probe"]["status"], "passed")
            self.assertFalse(report["probe"]["has_audio"])
            self.assertEqual(report["review_status"], "needs_manual_review")
            self.assertTrue(any("No audio stream" in warning for warning in report["warnings"]))

    def test_media_report_handles_probe_timeout_without_hanging_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            video = folder / "slow-probe.mp4"
            video.write_bytes(b"mock-video")
            with (
                patch.object(package_output.imageio_ffmpeg, "get_ffmpeg_exe", return_value="ffmpeg"),
                patch.object(
                    package_output.subprocess, "run",
                    side_effect=subprocess.TimeoutExpired("ffmpeg", 30),
                ) as run_probe,
            ):
                report = package_output.build_media_report(video, folder)
            self.assertEqual(report["probe"]["status"], "failed")
            self.assertEqual(report["review_status"], "needs_manual_review")
            self.assertTrue(any("TimeoutExpired" in warning for warning in report["warnings"]))
            self.assertEqual(run_probe.call_args.kwargs["timeout"], 30)

    def test_media_report_marks_unreadable_video_for_manual_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            video = folder / "unreadable.mp4"
            video.write_bytes(b"not-a-real-video")
            fake_result = type("ProbeResult", (), {"stderr": "Invalid data found", "stdout": ""})()
            with (
                patch.object(package_output.imageio_ffmpeg, "get_ffmpeg_exe", return_value="ffmpeg"),
                patch.object(package_output.subprocess, "run", return_value=fake_result),
            ):
                report = package_output.build_media_report(video, folder)
            self.assertEqual(report["probe"]["status"], "needs_review")
            self.assertEqual(report["review_status"], "needs_manual_review")
            self.assertTrue(report["warnings"])

    def test_trend_brief_never_leaks_api_keys_in_error_messages(self):
        secret = "test-secret-key-should-not-appear"
        with patch.object(discover_trends, "google_trends", side_effect=RuntimeError("request failed")):
            with patch.object(discover_trends, "youtube_trends", side_effect=RuntimeError("URL included " + secret)):
                brief = discover_trends.build_brief("in", youtube_key=secret)
        serialized = json.dumps(brief)
        self.assertNotIn(secret, serialized)
        self.assertIn("RuntimeError", serialized)
        self.assertEqual(brief["region"], "IN")
        self.assertEqual(brief["signals"], [])

    def test_trend_brief_rejects_invalid_region_code(self):
        for region in ("", "IND", "../", "I1"):
            with self.subTest(region=region):
                with self.assertRaises(ValueError):
                    discover_trends.build_brief(region)

    def test_story_generator_supports_both_formats(self):
        vertical = generate_story.make_story("A tiny robot helps a kitten", "shorts")
        horizontal = generate_story.make_story("A tiny robot helps a kitten", "landscape")
        self.assertEqual(vertical["resolution"], [1080, 1920])
        self.assertEqual(horizontal["resolution"], [1920, 1080])
        self.assertEqual(len(vertical["scenes"]), 5)
        longer = generate_story.make_story("A tiny robot helps a kitten", "landscape", "long")
        self.assertEqual(len(longer["scenes"]), 20)
        self.assertEqual(longer["scene_duration_seconds"], 11)
        self.assertEqual(len(longer["scenes"]) * longer["scene_duration_seconds"], 220)
        with self.assertRaises(ValueError):
            generate_story.make_story("tiny", "square")

    def test_story_matched_artwork(self):
        self.assertEqual(generate_art.detect_characters('A tiny robot helps a lost kitten'), ['robot', 'cat'])
        self.assertEqual(generate_art.detect_characters('A robot explores an educational planet'), ['robot', 'owl'])
        scene = generate_art.make_scene(2, 'Test story', 'A tiny robot helps a lost kitten')
        self.assertEqual(scene.size, (720, 1280))

    def test_metadata_matches_video_format(self):
        vertical = prepare_publish.build_metadata(
            generate_story.make_story("A tiny robot helps a kitten", "shorts")
        )
        landscape = prepare_publish.build_metadata(
            generate_story.make_story("A tiny robot helps a kitten", "landscape")
        )
        self.assertIn("#Shorts", vertical["hashtags"])
        self.assertNotIn("#Shorts", landscape["hashtags"])
        self.assertIn("#StoryVideo", landscape["hashtags"])
        self.assertIn("vertical short", vertical["description"])
        self.assertIn("\n\n", vertical["description"])
        self.assertNotIn("\\n", vertical["description"])
        self.assertIn("landscape story video", landscape["description"])
        self.assertTrue(vertical["publishing_status"].startswith("DRAFT_ONLY"))
        self.assertEqual(vertical["trend_sources"], [])

    def test_landscape_artwork_preserves_portrait_scene(self):
        portrait = generate_art.make_scene(0, "Landscape test", "A tiny robot helps a kitten")
        landscape = generate_art.landscape_canvas(portrait)
        self.assertEqual(portrait.size, (720, 1280))
        self.assertEqual(landscape.size, (1280, 720))

    def test_cinematic_animation_sampling_and_word_caption(self):
        first = Image.new("RGB", (240, 426), (0, 0, 0))
        second = Image.new("RGB", (240, 426), (200, 0, 0))
        middle = create_video.sample_animation([first, second], 0.25)
        self.assertEqual(middle.getpixel((10, 10))[0], 100)

        pushed = create_video.motion_frame(second, 0.0, 0, "low-angle push-in")
        pulled = create_video.motion_frame(second, 1.0, 1, "wide pull-back")
        tracked = create_video.motion_frame(second, 0.5, 2, "side tracking left")
        overhead = create_video.motion_frame(second, 0.5, 3, "overhead descending shot")
        for frame in (pushed, pulled, tracked, overhead):
            self.assertEqual(frame.size, second.size)

        captioned = create_video.caption_frame(first, "A LITTLE ROBOT RUNS", 0.4)
        self.assertIsNotNone(ImageChops.difference(first, captioned).getbbox())

    def test_caption_layout_keeps_long_unbroken_text_inside_small_frame(self):
        frame = Image.new("RGB", (160, 90), (0, 0, 0))
        caption = "SUPERCALIFRAGILISTICEXPIALIDOCIOUS" * 3
        rendered = create_video.caption_frame(frame, caption, 0.5)
        self.assertEqual(rendered.size, frame.size)
        bounds = ImageChops.difference(frame, rendered).getbbox()
        self.assertIsNotNone(bounds)
        left, top, right, bottom = bounds
        self.assertGreaterEqual(left, 0)
        self.assertLessEqual(right, frame.width)
        self.assertGreaterEqual(top, 0)
        self.assertLessEqual(bottom, frame.height)

    def test_camera_motion_is_bounded_and_directionally_distinct(self):
        import numpy as np
        pixels = np.zeros((96, 64, 3), dtype=np.uint8)
        for y in range(96):
            for x in range(64):
                pixels[y, x] = (x * 4, y * 2, (x + y) % 256)
        source = Image.fromarray(pixels, "RGB")
        left = create_video.motion_frame(source, 0.25, 0, "pan left")
        right = create_video.motion_frame(source, 0.25, 0, "pan right")
        push = create_video.motion_frame(source, 0.5, 0, "push-in")
        pull = create_video.motion_frame(source, 0.5, 0, "pull-back")
        self.assertEqual(left.size, source.size)
        self.assertEqual(right.size, source.size)
        self.assertIsNotNone(ImageChops.difference(left, right).getbbox())
        self.assertIsNotNone(ImageChops.difference(push, pull).getbbox())
        # Out-of-range and non-finite progress must not produce invalid crops.
        for progress in (-10, 10, float("nan"), float("inf")):
            frame = create_video.motion_frame(source, progress, 0, "push-in")
            self.assertEqual(frame.size, source.size)

    def test_animation_sampling_ping_pongs_without_mutating_source_frames(self):
        frames = [
            Image.new("RGB", (8, 8), (0, 0, 0)),
            Image.new("RGB", (8, 8), (100, 0, 0)),
            Image.new("RGB", (8, 8), (200, 0, 0)),
        ]
        samples = [
            create_video.sample_animation(frames, progress).getpixel((0, 0))[0]
            for progress in (0.0, 0.25, 0.5, 0.75, 1.0)
        ]
        self.assertEqual(samples, [0, 100, 200, 100, 0])
        self.assertEqual(create_video.sample_animation(frames, -1).getpixel((0, 0))[0], 0)
        self.assertEqual(create_video.sample_animation(frames, 2).getpixel((0, 0))[0], 0)
        self.assertEqual([frame.getpixel((0, 0))[0] for frame in frames], [0, 100, 200])

    def test_renderer_rejects_invalid_configuration_before_rendering(self):
        valid = {
            "resolution": [320, 568], "fps": 24,
            "scene_duration_seconds": 4, "transition_seconds": 0.35,
            "scenes": [{"caption": "A test"}],
        }
        self.assertEqual(create_video.validate_render_config(valid)[:5],
                         (320, 568, 24, 4.0, 0.35))
        invalid_configs = [
            [], None,
            {**valid, "resolution": [0, 568]},
            {**valid, "resolution": [320]},
            {**valid, "fps": 0},
            {**valid, "fps": 61},
            {**valid, "scene_duration_seconds": float("nan")},
            {**valid, "scene_duration_seconds": 0},
            {**valid, "transition_seconds": -0.1},
            {**valid, "transition_seconds": 3},
            {**valid, "scenes": []},
            {**valid, "scenes": ["not a scene object"]},
        ]
        for config in invalid_configs:
            with self.subTest(config=config):
                with self.assertRaises(ValueError):
                    create_video.validate_render_config(config)

    def test_malformed_narration_timing_files_use_default_timing(self):
        with tempfile.TemporaryDirectory() as tmp:
            timing_path = Path(tmp) / "narration_timing.json"
            for content in ("[]", "null", '"text"', "{invalid json"):
                with self.subTest(content=content):
                    timing_path.write_text(content, encoding="utf-8")
                    self.assertIsNone(create_video.load_scene_timing(timing_path, 2))
            timing_path.write_text(json.dumps({"scene_durations": [1, 2]}), encoding="utf-8")
            self.assertEqual(create_video.load_scene_timing(timing_path, 2), [1.0, 2.0])

    def test_invalid_narration_timings_fall_back_safely(self):
        self.assertEqual(create_video.validate_scene_durations([1, 2], 2), [1.0, 2.0])
        for values in ([0, 2], [-1, 2], [float("inf"), 2], [float("nan"), 2],
                       [True, 2], [1], "not a list", ["bad", 2]):
            with self.subTest(values=values):
                self.assertIsNone(create_video.validate_scene_durations(values, 2))

    def test_subtitle_timing_rejects_invalid_values_and_uses_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            story_path = folder / "story.json"
            story_path.write_text(json.dumps({
                "scene_duration_seconds": 2,
                "scenes": [{"caption": "First"}, {"caption": "Second"}],
            }), encoding="utf-8")
            output = folder / "output"
            output.mkdir()
            (output / "narration_timing.json").write_text(json.dumps({
                "scene_durations": [True, float("inf")],
            }), encoding="utf-8")
            with patch.object(sys, "argv", ["generate_subtitles.py", "--story", str(story_path), "--out-dir", str(output)]):
                generate_subtitles.main()
            srt = (output / "subtitles.srt").read_text(encoding="utf-8")
            self.assertIn("00:00:00,000 --> 00:00:02,000", srt)
            self.assertIn("00:00:02,000 --> 00:00:04,000", srt)

    def test_subtitle_generator_rejects_non_object_scenes(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            story_path = folder / "story.json"
            story_path.write_text(json.dumps({"scenes": ["not an object"]}), encoding="utf-8")
            with patch.object(sys, "argv", ["generate_subtitles.py", "--story", str(story_path), "--out-dir", str(folder / "out")]):
                with self.assertRaises(SystemExit):
                    generate_subtitles.main()

    def test_srt_timestamp_rounding(self):
        self.assertEqual(timestamp(0), "00:00:00,000")
        self.assertEqual(timestamp(61.2346), "00:01:01,235")

    def test_thumbnail_and_metadata_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            art = folder / "scene.png"
            Image.new("RGB", (120, 200), (80, 120, 180)).save(art)
            thumb = folder / "thumbnail.jpg"
            prepare_publish.create_thumbnail("A tiny robot story", thumb, art)
            with Image.open(thumb) as image:
                self.assertEqual(image.size, (1280, 720))
            story = generate_story.make_story("A tiny robot helps a kitten")
            self.assertIn("idea", story)
            self.assertTrue(thumb.is_file())


    def test_subtitles_and_review_package_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            artwork = folder / 'scene.png'
            Image.new('RGB', (120, 200), (70, 90, 130)).save(artwork)
            story = generate_story.make_story('A small owl finds a star')
            for scene in story['scenes']:
                scene['image'] = str(artwork)
            story_path = folder / 'story.json'
            story_path.write_text(json.dumps(story), encoding='utf-8')
            output = folder / 'output'
            subprocess.run([sys.executable, str(STUDIO / 'generate_subtitles.py'), '--story', str(story_path), '--out-dir', str(output)], check=True, capture_output=True, text=True)
            srt = (output / 'subtitles.srt').read_text(encoding='utf-8')
            self.assertIn('00:00:00,000 --> 00:00:04,000', srt)
            self.assertIn('A new adventure began in a world full of wonder', srt)
            subprocess.run([sys.executable, str(STUDIO / 'prepare_publish.py'), '--story', str(story_path), '--out-dir', str(output)], check=True, capture_output=True, text=True)
            package = json.loads((output / 'youtube_metadata_draft.json').read_text(encoding='utf-8'))
            self.assertTrue(package['publishing_status'].startswith('DRAFT_ONLY'))
            with Image.open(output / 'thumbnail_draft.jpg') as image:
                self.assertEqual(image.size, (1280, 720))

    def test_review_package_includes_referenced_scene_artwork(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "studio"
            output = root / "output"
            scene_dir = root / "assets" / "scenes"
            animation_dir = root / "assets" / "animations"
            output.mkdir(parents=True)
            scene_dir.mkdir(parents=True)
            animation_dir.mkdir(parents=True)
            (output / "lunaviko_short.mp4").write_bytes(b"video")
            scene_image = scene_dir / "scene1.png"
            Image.new("RGB", (32, 48), (80, 110, 180)).save(scene_image)
            animation_clip = animation_dir / "scene1.mp4"
            animation_clip.write_bytes(b"test-animation")
            story_path = root / "story.json"
            story_path.write_text(json.dumps({
                "scenes": [{"image": "assets/scenes/scene1.png", "animation": "assets/animations/scene1.mp4"}]
            }), encoding="utf-8")
            with patch.object(package_output, "ROOT", root), \
                 patch.object(sys, "argv", [
                     "package_output.py", "--output-dir", str(output),
                     "--story", str(story_path)
                 ]):
                package_output.main()
            with zipfile.ZipFile(output / "lunaviko_review_package.zip") as archive:
                self.assertIn("assets/scenes/scene1.png", archive.namelist())
                self.assertIn("assets/animations/scene1.mp4", archive.namelist())
                self.assertIn("lunaviko_short.mp4", archive.namelist())

    def test_review_package_skips_malformed_and_outside_scene_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "studio"
            output = root / "output"
            assets = root / "assets"
            output.mkdir(parents=True)
            assets.mkdir()
            outside = Path(tmp) / "outside-secret.txt"
            outside.write_text("must not enter review ZIP", encoding="utf-8")
            (output / "lunaviko_short.mp4").write_bytes(b"video")
            story_path = root / "story.json"
            story_path.write_text(json.dumps({
                "scenes": [
                    "malformed scene",
                    {"image": "../outside-secret.txt", "animation": str(outside)},
                    {"image": "assets/missing.png"},
                ]
            }), encoding="utf-8")
            with patch.object(package_output, "ROOT", root), \
                 patch.object(sys, "argv", [
                     "package_output.py", "--output-dir", str(output),
                     "--story", str(story_path)
                 ]):
                package_output.main()
            with zipfile.ZipFile(output / "lunaviko_review_package.zip") as archive:
                names = archive.namelist()
                self.assertIn("lunaviko_short.mp4", names)
                self.assertNotIn("outside-secret.txt", names)

    def test_review_package_rejects_non_object_story_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            output = folder / "output"
            output.mkdir()
            (output / "lunaviko_short.mp4").write_bytes(b"video")
            story_path = folder / "story.json"
            story_path.write_text(json.dumps(["not", "an", "object"]), encoding="utf-8")
            with patch.object(package_output, "ROOT", folder), \
                 patch.object(sys, "argv", [
                     "package_output.py", "--output-dir", str(output),
                     "--story", str(story_path)
                 ]):
                with self.assertRaises(SystemExit):
                    package_output.main()

    def test_review_package_write_failure_preserves_previous_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            output = folder / "output"
            output.mkdir()
            (output / "lunaviko_short.mp4").write_bytes(b"video")
            package = output / "lunaviko_review_package.zip"
            package.write_bytes(b"previous-valid-package")
            story_path = folder / "story.json"
            story_path.write_text(json.dumps({"scenes": []}), encoding="utf-8")
            with patch.object(package_output, "ROOT", folder), \
                 patch.object(sys, "argv", [
                     "package_output.py", "--output-dir", str(output),
                     "--story", str(story_path)
                 ]), \
                 patch.object(package_output.zipfile, "ZipFile", side_effect=OSError("disk full")):
                with self.assertRaises(OSError):
                    package_output.main()
            self.assertEqual(package.read_bytes(), b"previous-valid-package")
            self.assertFalse((output / "lunaviko_review_package.zip.tmp").exists())

    def test_review_zip_package(self):
        import zipfile
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            output = folder / 'output'
            output.mkdir()
            (output / 'lunaviko_short.mp4').write_bytes(b'test-mp4-placeholder')
            (output / 'subtitles.srt').write_text('1\\n00:00:00,000 --> 00:00:01,000\\nHello\\n', encoding='utf-8')
            (output / 'thumbnail_draft.jpg').write_bytes(b'test-thumbnail')
            (output / 'youtube_metadata_draft.json').write_text('{}', encoding='utf-8')
            (output / 'background_music.wav').write_bytes(b'test-music')
            subprocess.run([sys.executable, str(STUDIO / 'package_output.py'), '--output-dir', str(output)], check=True, capture_output=True, text=True)
            package = output / 'lunaviko_review_package.zip'
            self.assertTrue(package.is_file())
            with zipfile.ZipFile(package) as archive:
                self.assertIn('lunaviko_short.mp4', archive.namelist())
                self.assertIn('media_validation.json', archive.namelist())
                self.assertIn('subtitles.srt', archive.namelist())
                self.assertIn('thumbnail_draft.jpg', archive.namelist())
                self.assertIn('background_music.wav', archive.namelist())
                self.assertIn('REVIEW_CHECKLIST.md', archive.namelist())

    def test_offline_narration_cli(self):
        import shutil
        if not (shutil.which('espeak-ng') or shutil.which('espeak')):
            self.skipTest('eSpeak is not installed in this environment')
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            story_path = folder / 'story.json'
            story_path.write_text(json.dumps(generate_story.make_story('A small owl finds a star')), encoding='utf-8')
            output = folder / 'output'
            subprocess.run([sys.executable, str(STUDIO / 'generate_narration.py'), '--story', str(story_path), '--out-dir', str(output)], check=True, capture_output=True, text=True)
            audio_path = output / 'narration.wav'
            timing_path = output / 'narration_timing.json'
            self.assertTrue(audio_path.is_file())
            timing = json.loads(timing_path.read_text(encoding='utf-8'))
            self.assertEqual(len(timing['scene_durations']), 5)
            with wave.open(str(audio_path), 'rb') as audio:
                self.assertEqual(audio.getnchannels(), 1)
                self.assertGreater(audio.getnframes(), 0)

    def test_offline_music_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            story_path = folder / 'story.json'
            story_path.write_text(json.dumps(generate_story.make_story('A tiny robot helps a kitten')), encoding='utf-8')
            output = folder / 'output'
            subprocess.run([sys.executable, str(STUDIO / 'generate_music.py'), '--story', str(story_path), '--out-dir', str(output)], check=True, capture_output=True, text=True)
            music_path = output / 'background_music.wav'
            self.assertTrue(music_path.is_file())
            with wave.open(str(music_path), 'rb') as audio:
                self.assertEqual(audio.getnchannels(), 1)
                self.assertGreater(audio.getnframes(), 0)

    def test_landscape_video_render_dimensions(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            portrait_art = folder / "portrait.png"
            Image.new("RGB", (90, 160), (90, 120, 170)).save(portrait_art)
            story_path = folder / "landscape_story.json"
            story_path.write_text(json.dumps({
                "title": "Landscape test",
                "fps": 4,
                "scene_duration_seconds": 0.5,
                "transition_seconds": 0,
                "resolution": [160, 90],
                "scenes": [{"image": str(portrait_art), "caption": "A landscape test"}]
            }), encoding="utf-8")
            output = folder / "landscape.mp4"
            create_video.render(story_path, output)
            self.assertTrue(output.is_file())
            probe = subprocess.run(
                [imageio_ffmpeg.get_ffmpeg_exe(), "-i", str(output), "-f", "null", "-"],
                capture_output=True, text=True
            )
            self.assertIn("160x90", probe.stderr)


    def test_ffmpeg_discovery_failure_keeps_silent_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            artwork = folder / "scene.png"
            Image.new("RGB", (96, 160), (90, 120, 170)).save(artwork)
            story_path = folder / "story.json"
            story_path.write_text(json.dumps({
                "title": "FFmpeg discovery fallback test",
                "fps": 4,
                "scene_duration_seconds": 0.5,
                "transition_seconds": 0,
                "resolution": [96, 160],
                "scenes": [{"image": str(artwork), "caption": "Fallback test"}],
            }), encoding="utf-8")
            output_dir = folder / "output"
            output_dir.mkdir()
            (output_dir / "narration.wav").write_bytes(b"audio placeholder")

            output = output_dir / "silent-fallback.mp4"
            render_temp = output.with_name(output.stem + "_rendering" + output.suffix)

            class FakeWriter:
                def append_data(self, frame):
                    pass

                def close(self):
                    render_temp.write_bytes(b"valid silent render")

            with patch.object(create_video.imageio, "get_writer", return_value=FakeWriter()):
                with patch.object(
                    create_video.imageio_ffmpeg, "get_ffmpeg_exe",
                    side_effect=OSError("FFmpeg executable unavailable")
                ):
                    create_video.render(story_path, output)

            self.assertEqual(output.read_bytes(), b"valid silent render")
            self.assertFalse(render_temp.exists())
            self.assertFalse(output.with_name(output.stem + "_audio.mp4").exists())

    def test_audio_mux_failure_keeps_silent_video_and_cleans_partial_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            artwork = folder / "scene.png"
            Image.new("RGB", (96, 160), (90, 120, 170)).save(artwork)
            story_path = folder / "story.json"
            story_path.write_text(json.dumps({
                "title": "Audio fallback test",
                "fps": 4,
                "scene_duration_seconds": 0.5,
                "transition_seconds": 0,
                "resolution": [96, 160],
                "scenes": [{"image": str(artwork), "caption": "Fallback test"}],
            }), encoding="utf-8")
            output_dir = folder / "output"
            output_dir.mkdir()
            with wave.open(str(output_dir / "narration.wav"), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(22050)
                audio.writeframes(b"\\x00\\x00" * 2205)

            output = output_dir / "silent-fallback.mp4"
            muxed = output.with_name(output.stem + "_audio.mp4")
            failure = subprocess.CalledProcessError(1, ["ffmpeg"], stderr=b"mux failed")
            with patch.object(create_video.subprocess, "run", side_effect=failure):
                create_video.render(story_path, output)

            self.assertTrue(output.is_file())
            self.assertGreater(output.stat().st_size, 0)
            self.assertFalse(muxed.exists())

    def test_audio_mux_os_error_keeps_silent_video_and_cleans_partial_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            artwork = folder / "scene.png"
            Image.new("RGB", (96, 160), (90, 120, 170)).save(artwork)
            story_path = folder / "story.json"
            story_path.write_text(json.dumps({
                "title": "Audio executable unavailable test",
                "fps": 4,
                "scene_duration_seconds": 0.5,
                "transition_seconds": 0,
                "resolution": [96, 160],
                "scenes": [{"image": str(artwork), "caption": "Fallback test"}],
            }), encoding="utf-8")
            output_dir = folder / "output"
            output_dir.mkdir()
            with wave.open(str(output_dir / "narration.wav"), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(22050)
                audio.writeframes(b"\\x00\\x00" * 2205)

            output = output_dir / "silent-fallback.mp4"
            muxed = output.with_name(output.stem + "_audio.mp4")
            def fail_audio_mux(*args, **kwargs):
                muxed.write_bytes(b"partial mux")
                raise OSError("FFmpeg executable unavailable")

            with patch.object(create_video.subprocess, "run", side_effect=fail_audio_mux):
                create_video.render(story_path, output)

            self.assertTrue(output.is_file())
            self.assertGreater(output.stat().st_size, 0)
            self.assertFalse(muxed.exists())

    def test_audio_mux_success_survives_temporary_render_cleanup_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            artwork = folder / "scene.png"
            Image.new("RGB", (96, 160), (90, 120, 170)).save(artwork)
            story_path = folder / "story.json"
            story_path.write_text(json.dumps({
                "title": "Mux cleanup failure test",
                "fps": 4,
                "scene_duration_seconds": 0.5,
                "transition_seconds": 0,
                "resolution": [96, 160],
                "scenes": [{"image": str(artwork), "caption": "Mux cleanup"}],
            }), encoding="utf-8")
            output_dir = folder / "output"
            output_dir.mkdir()
            (output_dir / "narration.wav").write_bytes(b"audio")
            output = output_dir / "final.mp4"
            render_temp = output.with_name(output.stem + "_rendering" + output.suffix)
            muxed_temp = output.with_name(output.stem + "_audio.mp4")

            class Writer:
                def append_data(self, frame):
                    pass

                def close(self):
                    render_temp.write_bytes(b"silent-render")

            original_unlink = Path.unlink

            def unlink_with_render_error(path, *args, **kwargs):
                if path == render_temp:
                    raise OSError("simulated temporary cleanup failure")
                return original_unlink(path, *args, **kwargs)

            def successful_mux(*args, **kwargs):
                muxed_temp.write_bytes(b"video-with-audio")

            with (
                patch.object(create_video.imageio, "get_writer", return_value=Writer()),
                patch.object(create_video.imageio_ffmpeg, "get_ffmpeg_exe", return_value="ffmpeg"),
                patch.object(create_video.subprocess, "run", side_effect=successful_mux),
                patch.object(Path, "unlink", new=unlink_with_render_error),
            ):
                create_video.render(story_path, output)

            self.assertEqual(output.read_bytes(), b"video-with-audio")
            self.assertTrue(render_temp.exists())
            self.assertFalse(muxed_temp.exists())

    def test_audio_mux_timeout_keeps_silent_video_and_cleans_partial_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            artwork = folder / "scene.png"
            Image.new("RGB", (96, 160), (90, 120, 170)).save(artwork)
            story_path = folder / "story.json"
            story_path.write_text(json.dumps({
                "title": "Audio mux timeout test",
                "fps": 4,
                "scene_duration_seconds": 0.5,
                "transition_seconds": 0,
                "resolution": [96, 160],
                "scenes": [{"image": str(artwork), "caption": "Timeout fallback"}],
            }), encoding="utf-8")
            output_dir = folder / "output"
            output_dir.mkdir()
            (output_dir / "narration.wav").write_bytes(b"audio")
            output = output_dir / "silent-fallback.mp4"
            muxed = output.with_name(output.stem + "_audio.mp4")

            def timeout_audio_mux(command, **kwargs):
                muxed.write_bytes(b"partial mux")
                self.assertEqual(kwargs.get("timeout"), 120)
                raise subprocess.TimeoutExpired(command, 120)

            with patch.object(create_video.subprocess, "run", side_effect=timeout_audio_mux):
                create_video.render(story_path, output)

            self.assertTrue(output.is_file())
            self.assertGreater(output.stat().st_size, 0)
            self.assertFalse(muxed.exists())

    def test_video_render_and_audio_mux(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scenes = []
            for index, color in enumerate(((80, 110, 180), (160, 100, 90)), 1):
                image_path = folder / f"scene{index}.png"
                Image.new("RGB", (96, 160), color).save(image_path)
                scenes.append({
                    "image": str(image_path),
                    "caption": f"Test scene {index}"
                })
            story_path = folder / "story.json"
            story_path.write_text(json.dumps({
                "title": "Pipeline test",
                "fps": 4,
                "scene_duration_seconds": 0.5,
                "transition_seconds": 0.1,
                "resolution": [96, 160],
                "scenes": scenes
            }), encoding="utf-8")

            output_dir = folder / "output"
            output_dir.mkdir()
            sample_rate = 22050
            with wave.open(str(output_dir / "narration.wav"), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(sample_rate)
                audio.writeframes(b"\x00\x00" * sample_rate)
            (output_dir / "narration_timing.json").write_text(json.dumps({
                "scene_durations": [0.5, 0.5]
            }), encoding="utf-8")
            with wave.open(str(output_dir / "background_music.wav"), "wb") as music:
                music.setnchannels(1)
                music.setsampwidth(2)
                music.setframerate(sample_rate)
                music.writeframes(b"\x00\x00" * sample_rate)

            output = output_dir / "test.mp4"
            create_video.render(story_path, output)
            self.assertTrue(output.is_file())
            self.assertGreater(output.stat().st_size, 1000)

            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
            probe = subprocess.run(
                [ffmpeg, "-v", "error", "-i", str(output), "-map", "0:a:0",
                 "-f", "null", "-"],
                capture_output=True, text=True
            )
            self.assertEqual(probe.returncode, 0, probe.stderr)


    def test_video_writer_close_failure_preserves_previous_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            artwork = folder / "scene.png"
            Image.new("RGB", (96, 160), (90, 120, 170)).save(artwork)
            story_path = folder / "story.json"
            story_path.write_text(json.dumps({
                "title": "Writer close failure test",
                "fps": 4,
                "scene_duration_seconds": 0.5,
                "transition_seconds": 0,
                "resolution": [96, 160],
                "scenes": [{"image": str(artwork), "caption": "Close failure"}],
            }), encoding="utf-8")

            output = folder / "existing.mp4"
            original = b"previous-good-video"
            output.write_bytes(original)

            class BrokenWriter:
                def append_data(self, frame):
                    pass

                def close(self):
                    render_temp.write_bytes(b"partial output flushed during failed close")
                    raise OSError("simulated writer close failure")

            render_temp = output.with_name(output.stem + "_rendering" + output.suffix)
            with patch.object(create_video.imageio, "get_writer", return_value=BrokenWriter()):
                with self.assertRaisesRegex(OSError, "writer close failure"):
                    create_video.render(story_path, output)

            self.assertEqual(output.read_bytes(), original)
            self.assertFalse(render_temp.exists())


    def test_empty_render_output_preserves_previous_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            artwork = folder / "scene.png"
            Image.new("RGB", (96, 160), (90, 120, 170)).save(artwork)
            story_path = folder / "story.json"
            story_path.write_text(json.dumps({
                "title": "Empty render output test",
                "fps": 4,
                "scene_duration_seconds": 0.5,
                "transition_seconds": 0,
                "resolution": [96, 160],
                "scenes": [{"image": str(artwork), "caption": "Empty output"}],
            }), encoding="utf-8")

            output = folder / "existing.mp4"
            original = b"previous-good-video"
            output.write_bytes(original)
            render_temp = output.with_name(output.stem + "_rendering" + output.suffix)

            class EmptyWriter:
                def append_data(self, frame):
                    pass

                def close(self):
                    render_temp.write_bytes(b"")

            with patch.object(create_video.imageio, "get_writer", return_value=EmptyWriter()):
                with self.assertRaisesRegex(RuntimeError, "no usable output"):
                    create_video.render(story_path, output)

            self.assertEqual(output.read_bytes(), original)
            self.assertFalse(render_temp.exists())


    def test_video_writer_initialization_failure_preserves_previous_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            artwork = folder / "scene.png"
            Image.new("RGB", (96, 160), (90, 120, 170)).save(artwork)
            story_path = folder / "story.json"
            story_path.write_text(json.dumps({
                "title": "Writer initialization failure test",
                "fps": 4,
                "scene_duration_seconds": 0.5,
                "transition_seconds": 0,
                "resolution": [96, 160],
                "scenes": [{"image": str(artwork), "caption": "Writer startup"}],
            }), encoding="utf-8")

            output = folder / "existing.mp4"
            original = b"previous-good-video"
            output.write_bytes(original)
            render_temp = output.with_name(output.stem + "_rendering" + output.suffix)
            render_temp.write_bytes(b"stale-incomplete-render")

            with patch.object(
                create_video.imageio, "get_writer",
                side_effect=OSError("simulated encoder startup failure")
            ):
                with self.assertRaisesRegex(OSError, "encoder startup failure"):
                    create_video.render(story_path, output)

            self.assertEqual(output.read_bytes(), original)
            self.assertFalse(render_temp.exists())


    def test_partial_render_from_writer_startup_failure_is_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            artwork = folder / "scene.png"
            Image.new("RGB", (96, 160), (90, 120, 170)).save(artwork)
            story_path = folder / "story.json"
            story_path.write_text(json.dumps({
                "title": "Partial writer startup test",
                "fps": 4,
                "scene_duration_seconds": 0.5,
                "transition_seconds": 0,
                "resolution": [96, 160],
                "scenes": [{"image": str(artwork), "caption": "Partial startup"}],
            }), encoding="utf-8")

            output = folder / "existing.mp4"
            original = b"previous-good-video"
            output.write_bytes(original)
            render_temp = output.with_name(output.stem + "_rendering" + output.suffix)

            def fail_after_creating_partial_file(*args, **kwargs):
                render_temp.write_bytes(b"partial-encoder-output")
                raise OSError("simulated partial encoder startup failure")

            with patch.object(
                create_video.imageio, "get_writer",
                side_effect=fail_after_creating_partial_file
            ):
                with self.assertRaisesRegex(OSError, "partial encoder startup failure"):
                    create_video.render(story_path, output)

            self.assertEqual(output.read_bytes(), original)
            self.assertFalse(render_temp.exists())


    def test_generated_scenes_select_motion_recipes_used_by_renderer(self):
        story = generate_story.make_story("A small robot finds a lost star")
        presets = [scene["motion_preset"] for scene in story["scenes"]]
        self.assertEqual(presets, [
            "scene_push_in", "scene_pan_left", "scene_orbit_soft",
            "scene_pull_back", "scene_pan_right",
        ])

        artwork = Image.new("RGB", (120, 200), "navy")
        draw = ImageDraw.Draw(artwork)
        for x in range(0, 120, 12):
            draw.line((x, 0, x, 200), fill="white", width=2)
        first = create_video.motion_frame(artwork, 0.0, 0, presets[0])
        last = create_video.motion_frame(artwork, 1.0, 0, presets[0])
        self.assertEqual(first.size, artwork.size)
        self.assertIsNotNone(ImageChops.difference(first, last).getbbox())




    def test_3d_media_validation_skips_2d_story_resolution_expectation(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            video = folder / "lunaviko_3d_short.mp4"
            video.write_bytes(b"mock-video")
            story = folder / "story.json"
            story.write_text(json.dumps({
                "resolution": [1080, 1920],
                "scenes": [],
            }), encoding="utf-8")
            details = (
                "Duration: 00:00:05.00, start: 0.000000, bitrate: 1200 kb/s\\n"
                "Stream #0:0: Video: h264, yuv420p, 720x1280\\n"
                "Stream #0:1: Audio: aac, 44100 Hz, stereo"
            )
            fake_result = type("ProbeResult", (), {"stderr": details, "stdout": ""})()
            with (
                patch.object(package_output.imageio_ffmpeg, "get_ffmpeg_exe", return_value="ffmpeg"),
                patch.object(package_output.subprocess, "run", side_effect=[fake_result, type("DecodeResult", (), {"returncode": 0})()]),
            ):
                report = package_output.build_media_report(
                    video, folder, story, check_story_resolution=False
                )
            self.assertEqual(report["probe"]["width"], 720)
            self.assertEqual(report["probe"]["height"], 1280)
            self.assertEqual(report["expectations"]["status"], "not_checked")



    def test_offline_story_includes_action_and_speaker_cues_for_3d(self):
        story = generate_story.make_story("Two friends discover a glowing map", "shorts", "short")
        self.assertEqual(story["scenes"][0]["motion_action"], "walk")
        self.assertEqual(story["scenes"][0]["speaker_id"], "LunaHero")
        self.assertEqual(story["scenes"][1]["motion_action"], "point")
        plan = __import__("roblox_3d.story_to_shot_plan", fromlist=["build_shot_plan"]).build_shot_plan(story)
        self.assertEqual(plan["shots"][0]["motion_preset"], "walk")
        self.assertEqual(plan["shots"][0]["speaker_id"], "LunaHero")
        self.assertEqual(plan["shots"][1]["motion_preset"], "point")

if __name__ == "__main__":
    unittest.main()
