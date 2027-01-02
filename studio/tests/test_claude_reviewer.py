"""Focused safety tests for the optional Claude reviewer."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "claude_reviewer.py"
SPEC = importlib.util.spec_from_file_location("claude_reviewer", SCRIPT)
reviewer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reviewer)


class ClaudeReviewerSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.original_root = reviewer.ROOT
        reviewer.ROOT = self.root

    def tearDown(self):
        reviewer.ROOT = self.original_root
        self.temp.cleanup()

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_reads_project_file_and_returns_relative_name(self):
        self.write("studio/example.py", "print('safe')\n")
        name, source = reviewer.safe_source("studio/example.py")
        self.assertEqual(name, "studio/example.py")
        self.assertEqual(source, "print('safe')\n")

    def test_rejects_path_traversal(self):
        outside = self.root.parent / "outside-reviewer-test.txt"
        outside.write_text("do not send", encoding="utf-8")
        try:
            with self.assertRaises(ValueError):
                reviewer.safe_source("../outside-reviewer-test.txt")
        finally:
            outside.unlink(missing_ok=True)

    def test_rejects_env_and_private_key_files(self):
        for name in (".env", ".env.production", "private.pem", "signing.key"):
            self.write(name, "sensitive")
            with self.subTest(name=name), self.assertRaises(ValueError):
                reviewer.safe_source(name)

    def test_redacts_common_secret_assignments_and_provider_tokens(self):
        self.write(
            "studio/config.py",
            'api_key = "example-secret-value"\n'
            "password: sample-password\n"
            "anthropic = sk-ant-abcdefghijklmnop123456\n"
            "github = ghp_abcdefghijklmnopqrstuvwxyz123456\n",
        )
        _, source = reviewer.safe_source("studio/config.py")
        self.assertNotIn("example-secret-value", source)
        self.assertNotIn("sample-password", source)
        self.assertNotIn("sk-ant-abcdefghijklmnop123456", source)
        self.assertNotIn("ghp_abcdefghijklmnopqrstuvwxyz123456", source)
        self.assertIn("[REDACTED_ANTHROPIC_KEY]", source)
        self.assertIn("[REDACTED_GITHUB_TOKEN]", source)

    def test_redacts_bearer_aws_jwt_and_private_key_material(self):
        self.write(
            "studio/credentials.py",
            "authorization = Bearer abcdefghijklmnopqrstuvwxyz123456\\n"
            "aws = AKIA1234567890ABCDEF\\n"
            "jwt = eyJabcdefgh.abcdefghijk.abcdefghijk\\n"
            "-----BEGIN PRIVATE KEY-----\\nsecret-material\\n-----END PRIVATE KEY-----\\n",
        )
        _, source = reviewer.safe_source("studio/credentials.py")
        self.assertNotIn("abcdefghijklmnopqrstuvwxyz123456", source)
        self.assertNotIn("AKIA1234567890ABCDEF", source)
        self.assertNotIn("eyJabcdefgh.abcdefghijk.abcdefghijk", source)
        self.assertNotIn("secret-material", source)
        self.assertIn("[REDACTED_TOKEN]", source)
        self.assertIn("[REDACTED_AWS_ACCESS_KEY]", source)
        self.assertIn("[REDACTED_JWT]", source)
        self.assertIn("[REDACTED_PRIVATE_KEY]", source)

    def test_caps_each_file_size(self):
        self.write("studio/large.py", "x" * (reviewer.MAX_FILE_CHARS + 100))
        _, source = reviewer.safe_source("studio/large.py")
        self.assertEqual(len(source), reviewer.MAX_FILE_CHARS)

    def test_rejects_missing_files(self):
        with self.assertRaises(ValueError):
            reviewer.safe_source("studio/missing.py")

    def test_output_must_be_the_single_review_report(self):
        expected = self.root / "studio" / "output" / "claude_review.md"
        self.assertEqual(
            reviewer.safe_output_path("studio/output/claude_review.md"), expected
        )
        for unsafe in (
            "README.md",
            "studio/output/other.md",
            "studio/output/../review.md",
        ):
            with self.subTest(unsafe=unsafe), self.assertRaises(ValueError):
                reviewer.safe_output_path(unsafe)

    def test_paid_api_requires_separate_explicit_opt_in(self):
        from contextlib import ExitStack
        from unittest.mock import patch
        import os
        import sys

        with ExitStack() as stack:
            stack.enter_context(patch.object(
                sys, "argv", [str(SCRIPT), "--files", "studio/example.py"],
            ))
            stack.enter_context(patch.dict(
                os.environ, {"ANTHROPIC_API_KEY": "dummy-test-key"}, clear=True
            ))
            stack.enter_context(patch.object(
                reviewer.urllib.request, "urlopen",
                side_effect=AssertionError("paid API must not be called"),
            ))
            self.assertEqual(reviewer.main(), 2)

    def test_invalid_output_is_rejected_before_api_key_check(self):
        from contextlib import ExitStack
        from unittest.mock import patch
        import sys

        with ExitStack() as stack:
            stack.enter_context(patch.object(
                sys, "argv",
                [str(SCRIPT), "--files", "README.md", "--output", "README.md"],
            ))
            stack.enter_context(patch.dict(
                "os.environ", {"ANTHROPIC_API_KEY": "not-a-real-key"}
            ))
            stack.enter_context(patch.object(
                reviewer.urllib.request, "urlopen",
                side_effect=AssertionError("network must not be called"),
            ))
            self.assertEqual(reviewer.main(), 2)


if __name__ == "__main__":
    unittest.main()
