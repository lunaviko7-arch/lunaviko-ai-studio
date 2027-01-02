from __future__ import annotations
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

STUDIO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(STUDIO))
import sculta_adapter

class ScultaAdapterTests(unittest.TestCase):
    def test_eval_command_enforces_strict_critique_and_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            command = sculta_adapter.build_eval_command(
                "/usr/bin/sculta", root / "asset.sculta",
                root / "asset.glb", root / "asset.png")
        self.assertEqual(command[:2], ["/usr/bin/sculta", "eval"])
        for flag in ("--strict", "--critique", "--json", "--unit", "mm", "--out", "--render"):
            self.assertIn(flag, command)
        self.assertEqual(command[-1], str((root / "asset.sculta").resolve()))

    def test_success_writes_model_preview_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "test_prop.sculta"
            source.write_text("part = box(1, 1, 1)\n", encoding="utf-8")
            def fake_run(command, **kwargs):
                Path(command[command.index("--out") + 1]).write_bytes(b"glb")
                Path(command[command.index("--render") + 1]).write_bytes(b"png")
                return type("Result", (), {
                    "returncode": 0, "stdout": json.dumps({"ok": True, "parts": 1}),
                    "stderr": ""})()
            with patch.object(sculta_adapter, "find_sculta", return_value="/usr/bin/sculta"), \
                 patch.object(sculta_adapter.subprocess, "run", side_effect=fake_run):
                result = sculta_adapter.run_sculta_asset(source, root / "out")
            self.assertTrue(result.model_path.is_file())
            self.assertTrue(result.preview_path.is_file())
            self.assertTrue(result.report_path.is_file())
            report = json.loads(result.report_path.read_text(encoding="utf-8"))
            self.assertTrue(report["strict"])
            self.assertTrue(report["critique"])
            self.assertEqual(report["observation"]["parts"], 1)

    def test_stale_outputs_are_removed_before_a_new_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "asset.sculta"
            source.write_text("part = box(1, 1, 1)\\n", encoding="utf-8")
            output = root / "out"
            output.mkdir()
            for name in ("asset.glb", "asset.png", "asset.sculta-report.json"):
                (output / name).write_bytes(b"stale")
            completed = type("Result", (), {
                "returncode": 0, "stdout": "{}", "stderr": ""})()
            with patch.object(sculta_adapter, "find_sculta", return_value="/usr/bin/sculta"):
                with patch.object(sculta_adapter.subprocess, "run", return_value=completed):
                    with self.assertRaisesRegex(RuntimeError, "did not create a non-empty GLB"):
                        sculta_adapter.run_sculta_asset(source, output)
            self.assertFalse((output / "asset.glb").exists())
            self.assertFalse((output / "asset.png").exists())

    def test_missing_cli_has_actionable_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "asset.sculta"
            source.write_text("part = box(1, 1, 1)\n", encoding="utf-8")
            with patch.object(sculta_adapter, "find_sculta", return_value=None):
                with self.assertRaises(FileNotFoundError) as caught:
                    sculta_adapter.run_sculta_asset(source, root / "out")
            self.assertIn("official project", str(caught.exception))
            self.assertIn("Blender rendering is unaffected", str(caught.exception))

    def test_nonzero_strict_validation_is_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "asset.sculta"
            source.write_text("part = box(1, 1, 1)\n", encoding="utf-8")
            completed = type("Result", (), {
                "returncode": 3, "stdout": "WT!=ok", "stderr": "NM>0"})()
            with patch.object(sculta_adapter, "find_sculta", return_value="/usr/bin/sculta"), \
                 patch.object(sculta_adapter.subprocess, "run", return_value=completed):
                with self.assertRaises(RuntimeError) as caught:
                    sculta_adapter.run_sculta_asset(source, root / "out")
            self.assertIn("exit 3", str(caught.exception))
            self.assertIn("NM>0", str(caught.exception))

    def test_rejects_unknown_source_extension_and_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wrong = root / "asset.txt"
            wrong.write_text("part = box(1, 1, 1)", encoding="utf-8")
            with self.assertRaises(ValueError):
                sculta_adapter.run_sculta_asset(wrong, root / "out")
            source = root / "asset.sculta"
            source.write_text("part = box(1, 1, 1)", encoding="utf-8")
            with self.assertRaises(ValueError):
                sculta_adapter.run_sculta_asset(source, root / "out", unit="yards")

    def test_npx_uses_official_wasm_package_runner(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            command = sculta_adapter.build_eval_command(
                "/usr/bin/npx", root / "asset.sculta",
                root / "asset.glb", root / "asset.png")
        self.assertEqual(command[:4], ["/usr/bin/npx", "-y", "sculta-3d", "eval"])
        self.assertIn("--strict", command)
        self.assertIn("--critique", command)
        self.assertIn("--render", command)

    def test_mcp_config_is_scoped_to_project_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = sculta_adapter.build_mcp_config(tmp)
        server = config["mcpServers"]["sculta"]
        self.assertEqual(server["command"], "npx")
        self.assertIn("--root", server["args"])
        self.assertEqual(server["args"][-1], str(Path(tmp).resolve()))

if __name__ == "__main__":
    unittest.main()
