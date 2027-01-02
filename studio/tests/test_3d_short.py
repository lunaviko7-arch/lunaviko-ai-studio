from __future__ import annotations

import sys
import unittest
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))
import generate_3d_short


class ThreeDShortTests(unittest.TestCase):
    def test_command_keeps_arguments_separate(self):
        command = generate_3d_short.build_command(
            "/usr/bin/blender", "A robot finds a map", Path("output/test.mp4"), 12,
            generate_3d_short.SCENE.parent / "characters.json"
        )
        self.assertEqual(command[0], "/usr/bin/blender")
        self.assertIn("--background", command)
        self.assertIn("--idea", command)
        self.assertIn("A robot finds a map", command)
        self.assertIn("--duration", command)
        self.assertIn("12", command)
        self.assertIn("--quality", command)
        self.assertIn("premium", command)

    def test_build_command_includes_shot_plan_and_quality(self):
        command = generate_3d_short.build_command(
            "/usr/bin/blender", "A robot finds a map", Path("output/test.mp4"), 12,
            generate_3d_short.SCENE.parent / "characters.json",
            Path("output/test.shot_plan.json"), "preview"
        )
        self.assertIn("--shot-plan", command)
        self.assertIn("--quality", command)
        self.assertIn("preview", command)

    def test_audio_mux_options_require_narration(self):
        with self.assertRaises(SystemExit):
            generate_3d_short.main(["--idea", "A short story", "--music-audio", "music.wav"])

    def test_validate_video_requires_audio_when_requested(self):
        import json
        from types import SimpleNamespace
        from unittest.mock import patch

        probe_output = json.dumps({
            "format": {"duration": "12.0"},
            "streams": [{
                "codec_type": "video", "codec_name": "h264",
                "width": 1080, "height": 1920,
            }],
        })
        fake_probe = SimpleNamespace(returncode=0, stderr="", stdout=probe_output)
        with patch.object(generate_3d_short.subprocess, "run", return_value=fake_probe):
            ok, message = generate_3d_short.validate_video(
                "ffprobe", Path("video.mp4"), 12, require_audio=True
            )
        self.assertFalse(ok)
        self.assertIn("audio stream", message)

    def test_narration_timing_option_requires_story_json(self):
        with self.assertRaises(SystemExit):
            generate_3d_short.main(["--idea", "A short story", "--narration-timing", "timing.json"])

    def test_blender_scene_script_is_syntax_valid_without_bpy(self):
        source = (STUDIO / "roblox_3d" / "blender_scene.py").read_text(encoding="utf-8")
        compile(source, "blender_scene.py", "exec")

    def test_scene_contains_requested_cinematic_feature_hooks(self):
        source = (STUDIO / "roblox_3d" / "blender_scene.py").read_text(encoding="utf-8")
        for feature in (
            "animate_dialogue_mouth(", "shot.get(\"narration\"", "not phoneme-aligned lip-sync",
            "Golden_Hour_Sun", "Foreground_Depth_Frame", "Follow_Action_Target",
            "dof.use_dof", "animate_face(", "animate_secondary_motion(",
            "AgX - Medium High Contrast", "animate_character_action(", "animate_camera_move(", "animate_camera_move(camera, camera_target, frame, end_frame, camera_id, shot_index)", "scene.render.image_settings.file_format = \"PNG\"", "frame_%04d.png", "libx264", "Subtle breathing/weight shift", "Repeat quick blinks", "Loop a restrained accessory sway", "right_arm_pivot", "_leg_pivot",
        ):
            with self.subTest(feature=feature):
                self.assertIn(feature, source)

    def test_story_motion_is_scoped_and_does_not_accumulate_root_drift(self):
        source = (STUDIO / "roblox_3d" / "blender_scene.py").read_text(encoding="utf-8")
        self.assertIn("root.location.z = math.sin(cycle * 2)", source)
        self.assertNotIn("root.location.x = root.location.x +", source)
        self.assertIn('if camera_id == "tracking":', source)
        self.assertIn("tracking_camera.keyframe_insert(data_path=\"location\", frame=frame)", source)
        self.assertNotIn("tracking_camera.keyframe_insert(data_path=\"location\", frame=scene.frame_end)", source)

    def test_render_checkpoints_include_renderer_environment_and_write_atomically(self):
        source = (STUDIO / "roblox_3d" / "blender_scene.py").read_text(encoding="utf-8")
        for setting in (
            '"blender_version": bpy.app.version_string',
            '"render_engine": scene.render.engine',
            '"resolution_percentage": scene.render.resolution_percentage',
            '"image_format": scene.render.image_settings.file_format',
            'temporary_manifest.replace(manifest)',
        ):
            with self.subTest(setting=setting):
                self.assertIn(setting, source)

    def test_blink_curves_override_global_bezier_easing(self):
        source = (STUDIO / "roblox_3d" / "blender_scene.py").read_text(encoding="utf-8")
        self.assertIn('obj.name.endswith("_left_eye")', source)
        self.assertIn('obj.name.endswith("_right_eye")', source)
        self.assertIn('point.interpolation = "CONSTANT"', source)
        self.assertIn('if curve.data_path == "scale":', source)

    def test_idle_animation_restores_grounded_base_height(self):
        source = (STUDIO / "roblox_3d" / "blender_scene.py").read_text(encoding="utf-8")
        idle_branch = source.split("    else:\n        # Subtle breathing/weight shift", 1)[1].split("\n\ndef animate_secondary_motion", 1)[0]
        self.assertIn("base_z = root.location.z", source)
        self.assertIn("root.location.z = base_z", idle_branch)
        self.assertNotIn("root.location.z = 0", idle_branch)

    def test_ai_speaker_ids_map_to_reusable_character_rigs(self):
        source = (STUDIO / "roblox_3d" / "blender_scene.py").read_text(encoding="utf-8")
        self.assertIn('"character_1"', source)
        self.assertIn('"character_2"', source)
        self.assertIn('"speaker_1"', source)
        self.assertIn('"speaker_2"', source)

    def test_renderer_rejects_invalid_character_identity_registry(self):
        import json
        import tempfile

        invalid_registry = {
            "hero": {
                "id": "LunaHero", "display_name": "Luna", "x": 0,
                "body_color": [0.1, 0.2, 0.3],
                "accent_color": [0.4, 0.5, 0.6],
                "skin_color": [0.7, 1.5, 0.9],
            }
        }
        with tempfile.TemporaryDirectory() as directory:
            registry_path = Path(directory) / "characters.json"
            registry_path.write_text(json.dumps(invalid_registry), encoding="utf-8")
            with self.assertRaises(SystemExit):
                generate_3d_short.main([
                    "--idea", "A short story",
                    "--characters-json", str(registry_path),
                ])

    def test_empty_idea_is_rejected(self):
        with self.assertRaises(SystemExit):
            generate_3d_short.main(["--idea", "   "])

    def test_duration_outside_supported_range_is_rejected(self):
        with self.assertRaises(SystemExit):
            generate_3d_short.main(["--idea", "A short story", "--duration", "60"])


if __name__ == "__main__":
    unittest.main()
