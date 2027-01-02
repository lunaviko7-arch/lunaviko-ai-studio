import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import package_output


class AssetRightsPackageTests(unittest.TestCase):
    def test_unlisted_story_assets_block_publish_readiness(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            video = root / "draft.mp4"
            video.write_bytes(b"not actually decoded in mocked test")
            story = root / "story.json"
            story.write_text(json.dumps({
                "resolution": [1080, 1920],
                "scenes": [{"image": "assets/scenes/scene1.png"}],
            }), encoding="utf-8")
            probe = SimpleNamespace(returncode=0, stderr=(
                "Duration: 00:00:05.00, start: 0.0, bitrate: 1000 kb/s\n"
                "Stream #0:0: Video: h264, yuv420p, 1080x1920\n"
                "Stream #0:1: Audio: aac, 44100 Hz"
            ), stdout="")
            decode = SimpleNamespace(returncode=0, stderr="", stdout="")
            with patch.object(package_output.imageio_ffmpeg, "get_ffmpeg_exe", return_value="ffmpeg"), \
                 patch.object(package_output.subprocess, "run", side_effect=[probe, decode]):
                report = package_output.build_media_report(video, root, story)
            self.assertFalse(report["asset_rights"]["publish_allowed"])
            self.assertEqual(report["asset_rights"]["issues"][0]["name"], "assets/scenes/scene1.png")
            self.assertEqual(report["review_status"], "needs_manual_review")

    def test_complete_manifest_allows_asset_rights_review(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            video = root / "draft.mp4"
            video.write_bytes(b"test")
            story = root / "story.json"
            story.write_text(json.dumps({
                "resolution": [1080, 1920],
                "scenes": [{"image": "assets/scenes/scene1.png"}],
            }), encoding="utf-8")
            (root / "asset_rights_manifest.json").write_text(json.dumps({"assets": [{
                "name": "assets/scenes/scene1.png",
                "source": "Created by LUNAVIKO procedural art generator",
                "license": "Original project-generated procedural artwork",
                "permitted_use": "Use in this project and its promotional outputs",
                "commercial_use": True,
                "attribution_required": False,
            }]}), encoding="utf-8")
            probe = SimpleNamespace(returncode=0, stderr=(
                "Duration: 00:00:05.00, start: 0.0, bitrate: 1000 kb/s\n"
                "Stream #0:0: Video: h264, yuv420p, 1080x1920\n"
                "Stream #0:1: Audio: aac, 44100 Hz"
            ), stdout="")
            decode = SimpleNamespace(returncode=0, stderr="", stdout="")
            with patch.object(package_output.imageio_ffmpeg, "get_ffmpeg_exe", return_value="ffmpeg"), \
                 patch.object(package_output.subprocess, "run", side_effect=[probe, decode]):
                report = package_output.build_media_report(video, root, story)
            self.assertTrue(report["asset_rights"]["publish_allowed"])



    def test_character_registry_is_included_in_rights_review(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry = root / "roblox_3d" / "characters.json"
            registry.parent.mkdir(parents=True)
            registry.write_text('{"hero": {"id": "LunaHero"}}', encoding="utf-8")
            video = root / "draft.mp4"
            video.write_bytes(b"mock")
            story = root / "story.json"
            story.write_text(json.dumps({"scenes": [{"caption": "A story"}]}), encoding="utf-8")
            (root / "asset_rights_manifest.json").write_text(json.dumps({"assets": []}), encoding="utf-8")
            probe = SimpleNamespace(returncode=0, stderr=(
                "Duration: 00:00:05.00, start: 0.0, bitrate: 1000 kb/s\\n"
                "Stream #0:0: Video: h264, yuv420p, 1080x1920\\n"
                "Stream #0:1: Audio: aac, 44100 Hz"
            ), stdout="")
            decode = SimpleNamespace(returncode=0, stderr="", stdout="")
            with (
                patch.object(package_output, "ROOT", root),
                patch.object(package_output.imageio_ffmpeg, "get_ffmpeg_exe", return_value="ffmpeg"),
                patch.object(package_output.subprocess, "run", side_effect=[probe, decode]),
            ):
                report = package_output.build_media_report(video, root, story)
            self.assertFalse(report["asset_rights"]["publish_allowed"])
            names = {item["name"] for item in report["asset_rights"]["issues"]}
            self.assertIn("roblox_3d/characters.json", names)

    def test_main_packages_referenced_image_and_animation_without_name_error(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            output = root / "output"
            assets = root / "assets" / "scenes"
            output.mkdir()
            assets.mkdir(parents=True)
            (output / "lunaviko_short.mp4").write_bytes(b"mock-video")
            (output / "project_memory.json").write_text('{"characters": {}}', encoding="utf-8")
            (output / "run_config.json").write_text('{"episode_id": "ep01"}', encoding="utf-8")
            (root / "roblox_3d").mkdir()
            (root / "roblox_3d" / "characters.json").write_text('{"hero": {}}', encoding="utf-8")
            (assets / "scene1.png").write_bytes(b"png-data")
            (assets / "scene1.mp4").write_bytes(b"animation-data")
            story = root / "story.json"
            story.write_text(json.dumps({
                "scenes": [{
                    "image": "assets/scenes/scene1.png",
                    "animation": "assets/scenes/scene1.mp4",
                }]
            }), encoding="utf-8")
            report = {"review_status": "needs_manual_review", "asset_rights": {"publish_allowed": False}}
            with (
                patch.object(package_output, "ROOT", root),
                patch.object(package_output, "build_media_report", return_value=report),
                patch.object(sys, "argv", [
                    "package_output.py", "--output-dir", str(output), "--story", str(story)
                ]),
            ):
                package_output.main()
            package = output / "lunaviko_review_package.zip"
            self.assertTrue(package.is_file())
            with zipfile.ZipFile(package) as archive:
                self.assertIn("assets/scenes/scene1.png", archive.namelist())
                self.assertIn("assets/scenes/scene1.mp4", archive.namelist())
                self.assertIn("project_memory.json", archive.namelist())
                self.assertIn("run_config.json", archive.namelist())
                self.assertIn("roblox_3d/characters.json", archive.namelist())

if __name__ == "__main__":
    unittest.main()
