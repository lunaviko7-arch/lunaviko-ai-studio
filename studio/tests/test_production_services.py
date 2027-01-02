import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from apply_project_memory import seed_character_registry
from production_services import (
    apply_continuity_to_story, audit_asset_rights, continuity_brief, detect_hardware, hardware_quality,
    load_project_state, local_first_config, record_episode, remember_character,
    resumable_stages, save_project_state, update_job_checkpoint, update_state_from_story,
)


class ProductionServicesTests(unittest.TestCase):

    def test_registry_seeding_preserves_existing_character_canon(self):
        with tempfile.TemporaryDirectory() as temp:
            registry = Path(temp) / "characters.json"
            registry.write_text(json.dumps({
                "hero": {"id": "LunaHero", "display_name": "Luna", "x": -0.8,
                         "body_color": "#3366AA", "accent_color": "#FFCC44", "skin_color": "#DDAA88"},
                "friend": {"id": "StoryFriend", "display_name": "Kai", "x": 0.9,
                           "body_color": "#44AA66", "accent_color": "#FFFFFF", "skin_color": "#DDAA88"},
            }), encoding="utf-8")
            state = load_project_state(Path(temp) / "state.json")
            state["characters"]["LunaHero"] = {
                "name": "Luna", "appearance": "Established blue-haired hero",
                "outfit": "Gold explorer jacket", "voice_profile": "bright",
                "notes": "Never remove the star badge",
            }
            seed_character_registry(state, registry)
            self.assertEqual(state["characters"]["LunaHero"]["appearance"], "Established blue-haired hero")
            self.assertEqual(state["characters"]["LunaHero"]["outfit"], "Gold explorer jacket")
            self.assertEqual(state["characters"]["LunaHero"]["notes"], "Never remove the star badge")
            self.assertIn("StoryFriend", state["characters"])

    def test_character_and_episode_memory_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "state.json"
            state = load_project_state(path)
            remember_character(state, "hero", name="Luna", appearance="Blue jacket",
                               outfit="Star badge", voice_profile="bright")
            record_episode(state, episode_id="ep01", title="First signal",
                           summary="Luna finds a map.")
            state["continuity"]["open_threads"].append("Who sent the map?")
            save_project_state(path, state)
            loaded = load_project_state(path)
            brief = continuity_brief(loaded)
            self.assertEqual(brief["characters"]["hero"]["outfit"], "Star badge")
            self.assertEqual(brief["recent_episodes"][0]["episode_id"], "ep01")
            self.assertEqual(brief["open_threads"], ["Who sent the map?"])

    def test_continuity_is_applied_and_persisted_for_next_episode(self):
        state = load_project_state("missing-continuity-state.json")
        remember_character(state, "hero", name="Luna", appearance="Blue hair",
                           outfit="Gold jacket", voice_profile="bright")
        state["continuity"]["open_threads"].append("Find the map maker")
        record_episode(state, episode_id="ep01", title="The map", summary="Luna finds a map.")
        story = {"title": "The next clue", "idea": "Luna follows the map",
                 "scenes": [{"visual_prompt": "A forest path"}]}
        apply_continuity_to_story(story, state)
        prompt = story["scenes"][0]["visual_prompt"]
        self.assertEqual(prompt, "A forest path")
        self.assertIn("Blue hair", story["continuity_context"]["characters"]["hero"]["appearance"])
        self.assertIn("Find the map maker", story["continuity_context"]["open_threads"])
        apply_continuity_to_story(story, state)
        self.assertEqual(prompt, story["scenes"][0]["visual_prompt"])
        update_state_from_story(state, {
            "title": "The next clue", "idea": "Luna follows the map",
            "character_bible": ["Blue hair and gold jacket"],
            "character_voice_profiles": [{"speaker_id": "character_1", "name": "Luna"}],
        }, episode_id="ep02")
        self.assertEqual(state["episodes"][-1]["episode_id"], "ep02")
        self.assertEqual(state["characters"]["hero"]["outfit"], "Gold jacket")
        self.assertEqual(state["characters"]["hero"]["appearance"], "Blue hair")
        self.assertIn("character_1", state["characters"])

    def test_structured_continuity_updates_survive_episode_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "project_memory.json"
            state = load_project_state(path)
            remember_character(state, "hero", name="Luna", appearance="Blue hair",
                               outfit="Gold jacket", voice_profile="bright")
            story = {
                "title": "The hidden workshop",
                "idea": "Luna discovers who sent the map.",
                "character_bible": ["A blue-haired explorer wearing a gold jacket"],
                "character_voice_profiles": [{"speaker_id": "character_1", "name": "Luna"}],
                "continuity_updates": {
                    "events": ["Luna found the map maker's workshop."],
                    "relationships": [{"characters": ["Luna", "Kai"], "status": "trusted friends"}],
                    "open_threads": ["Who built the glowing compass?"],
                    "locations": ["The hidden workshop"],
                    "ignored_field": ["must not enter canon"],
                },
            }
            update_state_from_story(state, story, episode_id="ep02")
            save_project_state(path, state)
            loaded = load_project_state(path)
            brief = continuity_brief(loaded)
            self.assertEqual(brief["events"], ["Luna found the map maker's workshop."])
            self.assertEqual(brief["relationships"][0]["status"], "trusted friends")
            self.assertEqual(brief["open_threads"], ["Who built the glowing compass?"])
            self.assertEqual(brief["locations"], ["The hidden workshop"])
            self.assertNotIn("ignored_field", brief)
            self.assertEqual(brief["characters"]["hero"]["outfit"], "Gold jacket")

    def test_duplicate_episode_rejected(self):
        state = load_project_state("missing-state-file.json")
        record_episode(state, episode_id="ep01", title="One", summary="Start")
        with self.assertRaisesRegex(ValueError, "already exists"):
            record_episode(state, episode_id="ep01", title="One again", summary="Repeat")

    def test_checkpoint_resume_skips_only_completed_stages(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "jobs.json"
            update_job_checkpoint(path, "job1", "story", "completed")
            update_job_checkpoint(path, "job1", "render", "failed", "Renderer stopped")
            self.assertEqual(resumable_stages(path, "job1", ["story", "render", "package"]),
                             ["render", "package"])

    def test_checkpoint_status_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                update_job_checkpoint(Path(temp) / "jobs.json", "job", "render", "done")


    def test_hardware_detection_reads_linux_ram_without_psutil(self):
        import builtins
        from types import SimpleNamespace
        original_import = builtins.__import__

        def import_without_psutil(name, *args, **kwargs):
            if name == "psutil":
                raise ImportError("psutil intentionally unavailable")
            return original_import(name, *args, **kwargs)

        with (
            patch("builtins.__import__", side_effect=import_without_psutil),
            patch("production_services.Path.read_text", return_value="MemTotal: 16777216 kB\n"),
            patch("production_services.shutil.which", return_value="/usr/bin/nvidia-smi"),
            patch("production_services.subprocess.run", return_value=SimpleNamespace(
                returncode=0, stdout="NVIDIA Test GPU, 8192\n"
            )),
        ):
            profile = detect_hardware()
        self.assertEqual(profile["ram_gb"], 16.0)
        self.assertEqual(profile["vram_gb"], 8.0)
        self.assertEqual(profile["recommended_quality"], "premium")

    def test_hardware_auto_is_conservative(self):
        self.assertEqual(hardware_quality({"recommended_quality": "preview"}), "preview")
        self.assertEqual(hardware_quality({"recommended_quality": "premium"}), "premium")
        self.assertEqual(hardware_quality({}, "preview"), "preview")
        self.assertIn("recommended_quality", detect_hardware())

    def test_asset_rights_gate_blocks_unknown_or_unconfirmed_commercial_use(self):
        blocked = audit_asset_rights([{"name": "music"}])
        self.assertFalse(blocked["publish_allowed"])
        allowed = audit_asset_rights([{
            "name": "original theme", "source": "created in-house",
            "license": "original", "permitted_use": "all project uses",
            "commercial_use": True, "attribution_required": False,
        }])
        self.assertTrue(allowed["publish_allowed"])


    def test_noncommercial_licence_cannot_claim_commercial_permission(self):
        report = audit_asset_rights([{
            "name": "restricted texture", "source": "artist page",
            "license": "CC BY-NC 4.0", "permitted_use": "Non-commercial use only",
            "commercial_use": True, "attribution_required": True,
            "attribution_text": "Artist credit",
        }])
        self.assertFalse(report["publish_allowed"])
        self.assertTrue(any("non-commercial" in issue["reason"] for issue in report["issues"]))

    def test_asset_attribution_is_collected_and_required(self):
        report = audit_asset_rights([{
            "name": "texture", "source": "artist page", "license": "CC BY",
            "permitted_use": "commercial with credit", "commercial_use": True,
            "attribution_required": True, "attribution_text": "Texture by Example",
        }])
        self.assertEqual(report["attributions"], ["Texture by Example"])
        self.assertTrue(report["publish_allowed"])
        without_credit = audit_asset_rights([{
            "name": "texture", "source": "artist page", "license": "CC BY",
            "permitted_use": "commercial with credit", "commercial_use": True,
            "attribution_required": True,
        }])
        self.assertFalse(without_credit["publish_allowed"])

    def test_external_provider_requires_explicit_opt_in(self):
        self.assertEqual(local_first_config({})["provider"], "local")
        with self.assertRaisesRegex(ValueError, "explicit"):
            local_first_config({"provider": "hosted"})
        self.assertTrue(local_first_config({
            "provider": "hosted", "allow_external_services": True
        })["network_required"])


if __name__ == "__main__":
    unittest.main()
