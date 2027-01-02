import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

from apply_project_memory import seed_character_registry


class PersistentCharacterCanonTests(unittest.TestCase):
    def setUp(self):
        self.registry = {
            "version": 1,
            "hero": {"id": "Hero", "display_name": "Ari", "x": -1,
                     "body_color": [0.1, 0.2, 0.3], "accent_color": [0.4, 0.5, 0.6],
                     "skin_color": [0.7, 0.6, 0.5]},
            "friend": {"id": "Friend", "display_name": "Kai", "x": 1,
                       "body_color": [0.3, 0.2, 0.1], "accent_color": [0.6, 0.5, 0.4],
                       "skin_color": [0.5, 0.6, 0.7]},
        }

    def test_seed_persists_identity_and_ignores_position(self):
        state = {"characters": {}}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "characters.json"
            path.write_text(json.dumps(self.registry), encoding="utf-8")
            seed_character_registry(state, path)
            changed = copy.deepcopy(self.registry)
            changed["hero"]["x"] = 8
            path.write_text(json.dumps(changed), encoding="utf-8")
            seed_character_registry(state, path)
        self.assertEqual(state["characters"]["Hero"]["registry_profile"]["display_name"], "Ari")

    def test_removing_canonical_character_requires_approval(self):
        state = {"characters": {}}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "characters.json"
            path.write_text(json.dumps(self.registry), encoding="utf-8")
            seed_character_registry(state, path)
            reduced = {"version": 1, "hero": copy.deepcopy(self.registry["hero"])}
            path.write_text(json.dumps(reduced), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unapproved character identity"):
                seed_character_registry(state, path)
            self.assertEqual(state["characters"]["Friend"]["registry_status"], "active")
            seed_character_registry(state, path, approve_identity_changes=True)
            seed_character_registry(state, path)  # Retired canon should not block later episodes.
        self.assertEqual(state["characters"]["Friend"]["registry_status"], "retired")

    def test_approved_character_id_change_retires_old_record(self):
        state = {"characters": {}}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "characters.json"
            path.write_text(json.dumps(self.registry), encoding="utf-8")
            seed_character_registry(state, path)
            changed = copy.deepcopy(self.registry)
            changed["hero"]["id"] = "HeroRevised"
            path.write_text(json.dumps(changed), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unapproved character identity"):
                seed_character_registry(state, path)
            seed_character_registry(state, path, approve_identity_changes=True)
        self.assertEqual(state["characters"]["Hero"]["registry_status"], "retired")
        self.assertEqual(state["characters"]["HeroRevised"]["registry_status"], "active")

    def test_seed_blocks_unapproved_appearance_change_and_accepts_approval(self):
        state = {"characters": {}}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "characters.json"
            path.write_text(json.dumps(self.registry), encoding="utf-8")
            seed_character_registry(state, path)
            changed = copy.deepcopy(self.registry)
            changed["hero"]["body_color"] = [0.9, 0.1, 0.1]
            path.write_text(json.dumps(changed), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unapproved character identity"):
                seed_character_registry(state, path)
            seed_character_registry(state, path, approve_identity_changes=True)
        self.assertEqual(state["characters"]["Hero"]["registry_profile"]["body_color"], [0.9, 0.1, 0.1])
        self.assertIn("0.9", state["characters"]["Hero"]["appearance"])


if __name__ == "__main__":
    unittest.main()
