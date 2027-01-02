import json
import sys
import tempfile
import unittest
from pathlib import Path
import sys
from unittest.mock import patch

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))

from creative_tools import (
    DEFAULT_MEMORY_DATA, MOTION_PRESETS, load_project_memory,
    save_project_memory,
)


class CreativeToolsTests(unittest.TestCase):
    def test_motion_library_contains_56_named_presets(self):
        self.assertEqual(len(MOTION_PRESETS), 56)
        self.assertIn("chart_line_draw", MOTION_PRESETS)
        self.assertIn("title_soft_bounce", MOTION_PRESETS)
        self.assertTrue(all(item["duration_ms"] > 0 for item in MOTION_PRESETS.values()))

    def test_default_project_memory_is_returned_when_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            result = load_project_memory(Path(temp) / "missing.json")
        self.assertEqual(result, DEFAULT_MEMORY_DATA)

    def test_project_memory_round_trip_is_atomic_and_editable(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "nested" / "memory.json"
            data = json.loads(json.dumps(DEFAULT_MEMORY_DATA))
            data["brand"]["palette"]["accent"] = "#00AACC"
            save_project_memory(data, path)
            self.assertEqual(load_project_memory(path)["brand"]["palette"]["accent"], "#00AACC")
            self.assertFalse(path.with_name(path.name + ".tmp").exists())

    def test_invalid_memory_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                save_project_memory({"version": 1}, Path(temp) / "memory.json")


if __name__ == "__main__":
    unittest.main()
