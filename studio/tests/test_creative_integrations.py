from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import creative_integrations


class CreativeIntegrationRegistryTests(unittest.TestCase):
    def test_manifest_lists_five_requested_tools_and_keeps_them_optional(self):
        payload = creative_integrations.load_integrations()
        self.assertEqual(
            set(payload["integrations"]),
            {"rea_video", "video_shotcraft", "hyperframes", "gsap", "earshot"},
        )
        self.assertTrue(all(
            item["enabled_by_default"] is False
            for item in payload["integrations"].values()
        ))

    def test_registry_reports_real_adapter_stages(self):
        status = creative_integrations.integration_status()
        self.assertEqual(status["default_pipeline"], "blender_3d")
        self.assertEqual(
            status["integrations"]["hyperframes"]["status"],
            "existing_renderer_with_gsap_timeline",
        )
        self.assertEqual(status["integrations"]["rea_video"]["status"], "optional_cli_adapter")
        self.assertEqual(status["integrations"]["earshot"]["status"], "optional_cli_adapter")
        self.assertEqual(status["integrations"]["video_shotcraft"]["status"], "read_only_recipe_bridge")

    def test_invalid_manifest_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text(json.dumps({"integrations": {"bad": {"repository": "x"}}}), encoding="utf-8")
            with self.assertRaises(RuntimeError):
                creative_integrations.load_integrations(path)


if __name__ == "__main__":
    unittest.main()
