"""Exercise the same console entry point in a separate, disposable workspace."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class StudyCommands(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inbox = self.root / "imports"
        self.inbox.mkdir()
        self.source = self.root / "source" / "data" / "example.lif"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(b"sample")

    def cli(self, *args, answer="", success=True):
        env = {k: v for k, v in os.environ.items() if not k.startswith("SAM_")}
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "from sam_playground.cli import main; main()",
                *args,
            ],
            env=env,
            cwd=self.root,
            text=True,
            input=answer,
            capture_output=True,
            timeout=30,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_one_study(self):
        name = "imports/Study example.ZIP"
        self.cli("share", "--study", "source", "--zip", name)
        (self.inbox / "broken.zip").write_bytes(b"incomplete")
        self.assertIn("uv run sam serve", self.cli("import"))
        self.assertIn("Verified", self.cli("verify"))
        self.assertTrue((self.root / name).is_file())
        self.assertIn("already exists", self.cli("import", success=False))
        self.assertEqual((self.root / "study/data/example.lif").read_bytes(), b"sample")

    def test_selection(self):
        self.assertIn("Put a SAM Playground ZIP", self.cli("import", success=False))
        self.cli(
            "dataset", "example.lif", "--study", "source", "--zip", "imports/A.zip"
        )
        self.cli("share", "--study", "source", "--zip", "imports/B.zip")
        self.assertIn("Cancelled", self.cli("import", answer="q\n", success=False))
        self.assertFalse((self.root / "study").exists())
        log = self.cli("import", "--study", "studies/version two", answer="0\nbad\n2\n")
        self.assertIn("1. A.zip", log)
        self.assertIn("2. B.zip", log)
        self.assertIn("Verified", self.cli("verify", "--study", "studies/version two"))
        self.cli("import", "imports/A.zip")
        self.assertTrue((self.root / "study/data/example.lif").exists())
