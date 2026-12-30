import unittest
from unittest.mock import patch

import numpy as np
import yaml

from sam_playground.experiments import cellpose_sweep as sweep


class SweepTests(unittest.TestCase):
    def test_plan(self):
        plan = yaml.safe_load((sweep.PLANS / "cellpose_sweep.yaml").read_text())
        settings = [{**plan["defaults"], **trial} for trial in plan["trials"].values()]
        self.assertEqual(len({yaml.safe_dump(row) for row in settings}), 24)
        self.assertFalse(set(plan["trials"]).intersection(sweep.CFG))
        self.assertTrue(all(row["model"] == "cellpose" for row in settings))

    def test_cpu_reconstruction(self):
        flow = np.zeros((3, 4, 5, 6), dtype="float32")
        flow[0, 2, 2, 2] = 1
        probability = np.zeros(flow.shape[1:], dtype="float32")
        settings = {
            "smoothing": [0.25, 1, 1],
            "threshold": -0.5,
            "min_size": 50,
            "iterations": 100,
        }
        with patch.object(sweep.dynamics, "resize_and_compute_masks") as fn:
            sweep.reconstruct(flow, probability, settings)
            self.assertEqual(fn.call_args.kwargs["device"].type, "cpu")
            self.assertTrue(fn.call_args.kwargs["do_3D"])
            self.assertEqual(fn.call_args.kwargs["niter"], 100)
            self.assertEqual(fn.call_args.kwargs["min_size"], 50)
            self.assertEqual(fn.call_args.kwargs["cellprob_threshold"], -0.5)
            smooth = fn.call_args.args[0]
            self.assertGreater(smooth[0, 2, 2, 3], 0)
            self.assertFalse(smooth[1:].any())
