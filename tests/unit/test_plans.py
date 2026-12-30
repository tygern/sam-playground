import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import yaml

from sam_playground.config import PLANS, STATIC
from sam_playground.experiments import round2, runner


class PlanTests(TestCase):
    def test_frozen_trial_ids_match_methods_page(self):
        sweep = yaml.safe_load((PLANS / "cellpose_sweep.yaml").read_text())
        ids = [*runner.BASE, *runner.CFG, *sweep["trials"]]
        self.assertEqual(len(set(ids)), 52)
        page = (STATIC / "methods.html").read_text()
        for name in ids:
            self.assertIn(f'<div id="{name}">', page)

    def test_example_plan_resolves_in_worker(self):
        env = {
            **os.environ,
            "SAM_PLAN_01": str(Path("experiments/example.yaml").resolve()),
        }
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                'from sam_playground.experiments.runner import CFG;print(CFG["D4"]["prompt"],len(CFG))',
            ],
            env=env,
            check=True,
            text=True,
            capture_output=True,
        )
        self.assertEqual(proc.stdout.strip(), "white blob 2")

    def test_status_needs_no_model(self):
        with TemporaryDirectory() as tmp:
            progress = Path(tmp) / "round2/progress.json"
            progress.parent.mkdir()
            progress.write_text(
                json.dumps({"batch": "trial", "rows": {"A": {"state": "done"}}})
            )
            cmd = [
                sys.executable,
                "-c",
                "from sam_playground.cli import status;status()",
            ]
            result = subprocess.run(
                cmd,
                env={**os.environ, "SAM_REPORTS": tmp},
                text=True,
                capture_output=True,
                check=True,
            )
            self.assertIn("trial", result.stdout)
            self.assertIn("done", result.stdout)

    def test_preprocessing_isolation(self):
        rows = round2.plan()
        self.assertEqual(rows["P1-D4"]["settings"]["method"], "fixed8")
        self.assertEqual(runner.CFG["D4"]["method"], "raw")
        self.assertEqual(
            len({rows[f"{p}-CP"]["settings"]["flows"] for p in ("P1", "P4", "P5")}), 3
        )
