from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

from roblox_3d.character_identity import (
    enforce_character_identity,
    identity_changes,
    load_character_registry,
    validate_character_registry,
)


class CharacterIdentityTests(unittest.TestCase):
    def setUp(self):
        self.registry = {
            "version": 1,
            "hero": {
                "id": "LunaHero", "display_name": "Luna", "x": -0.85,
                "body_color": [0.08, 0.42, 0.52],
                "accent_color": [0.95, 0.62, 0.16],
                "skin_color": [0.88, 0.62, 0.40],
            },
            "friend": {
                "id": "StoryFriend", "display_name": "Kai", "x": 1.05,
                "body_color": [0.95, 0.62, 0.16],
                "accent_color": [0.08, 0.42, 0.52],
                "skin_color": [0.88, 0.62, 0.40],
            },
        }

    def test_current_character_registry_is_valid(self):
        profiles = validate_character_registry(self.registry)
        self.assertEqual(set(profiles), {"LunaHero", "StoryFriend"})

    def test_scene_placement_can_change_without_changing_identity(self):
        episode = copy.deepcopy(self.registry)
        episode["hero"]["x"] = 3.25
        self.assertEqual(identity_changes(self.registry, episode), [])
        self.assertEqual(enforce_character_identity(self.registry, episode), [])

    def test_appearance_change_is_blocked_without_approval(self):
        episode = copy.deepcopy(self.registry)
        episode["hero"]["body_color"] = [0.2, 0.2, 0.2]
        with self.assertRaisesRegex(ValueError, "Unapproved character identity"):
            enforce_character_identity(self.registry, episode)

    def test_explicit_approval_returns_identity_change_report(self):
        episode = copy.deepcopy(self.registry)
        episode["hero"]["display_name"] = "Luna Star"
        changes = enforce_character_identity(
            self.registry, episode, approve_identity_changes=True
        )
        self.assertEqual(changes, ["LunaHero.display_name changed"])

    def test_new_or_missing_character_requires_approval(self):
        added = copy.deepcopy(self.registry)
        added["guest"] = copy.deepcopy(added["friend"])
        added["guest"]["id"] = "Guest"
        with self.assertRaisesRegex(ValueError, "Unapproved character identity"):
            enforce_character_identity(self.registry, added)
        removed = copy.deepcopy(self.registry)
        del removed["friend"]
        with self.assertRaisesRegex(ValueError, "Unapproved character identity"):
            enforce_character_identity(self.registry, removed)

    def test_duplicate_ids_and_invalid_colors_are_rejected(self):
        duplicate = copy.deepcopy(self.registry)
        duplicate["friend"]["id"] = duplicate["hero"]["id"]
        with self.assertRaisesRegex(ValueError, "Duplicate character id"):
            validate_character_registry(duplicate)
        invalid = copy.deepcopy(self.registry)
        invalid["hero"]["skin_color"] = [0.2, 1.2, 0.4]
        with self.assertRaisesRegex(ValueError, "between 0 and 1"):
            validate_character_registry(invalid)

    def test_repository_character_registry_loads(self):
        path = STUDIO / "roblox_3d" / "characters.json"
        profiles = load_character_registry(path)
        self.assertIn("LunaHero", profiles)
        self.assertIn("StoryFriend", profiles)


if __name__ == "__main__":
    unittest.main()
