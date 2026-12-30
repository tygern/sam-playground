import unittest
from unittest.mock import patch

import numpy as np

from sam_playground.experiments import round2
from sam_playground.experiments import runner as overnight
from sam_playground.models import hybrid as hybrids
from sam_playground.segmentation.watershed import partition


class RoundTests(unittest.TestCase):
    def test_gamma_then_stretch(self):
        data = np.array([0, 1, 20, 50, 255], dtype="u1").reshape(1, 1, 5, 1)
        expected = np.array(
            [
                round(max(0, 255 * (int(n) / 255) ** 0.4 - 10) * 255 / 245)
                for n in data.ravel()
            ]
        )
        np.testing.assert_array_equal(round2.transform(data, "P2").ravel(), expected)
        np.testing.assert_array_equal(round2.transform(data, "P0"), data)

    def test_depth_and_fixed_intensity(self):
        data = np.zeros((5, 9, 9, 1), "u1")
        data[2] = 100
        p4 = round2.transform(data, "P4")
        self.assertFalse(p4[1].any())
        self.assertTrue(round2.transform(data, "P1")[1].all())
        rgb = overnight.preprocess(p4, "fixed8", None)
        for i in range(3):
            np.testing.assert_array_equal(rgb[..., i], p4[..., 0])

    def test_checkpoint_ignores_battery(self):
        trial = round2.Trial.__new__(round2.Trial)
        trial.last_power = 0
        with (
            patch("sam_playground.experiments.runner.ac") as check_power,
            patch("sam_playground.experiments.runner.shutil.disk_usage") as disk,
            patch.object(trial, "update") as update,
        ):
            disk.return_value.free = 100 * 1024**3
            trial.checkpoint("P1-D4", 1, 2, "Running")
            check_power.assert_not_called()
            disk.assert_called_once()
            update.assert_called_once()

    def test_plan(self):
        rows = round2.plan()
        hours = sum(r["estimate"] for r in rows.values()) / 3600
        self.assertTrue(9 <= hours <= 10)
        for p in ("P1", "P4", "P5"):
            for kind in ("CP", "CP07"):
                self.assertEqual(rows[f"{p}-{kind}"]["settings"]["flows"], p + "-flows")
        self.assertEqual(len(rows), 22)

    def test_partition_and_reverse_candidates(self):
        cp = np.ones((2, 12, 24), "u4")
        d4 = cp.copy()
        d4[:, :, 12:] = 2
        self.assertEqual(hybrids.pairs(cp, d4), ({1: [1, 2]}, {}))
        self.assertEqual(hybrids.pairs(d4, cp), ({}, {1: [1, 2]}))
        x = np.arange(24)
        signal = np.broadcast_to(
            30 - np.minimum((x - 5) ** 2, (x - 18) ** 2), cp.shape
        ).astype("f")

        def split(image):
            return partition(image, cp > 0, [d4 == 1, d4 == 2], [0.316, 0.316, 2], True)

        piece = split(signal)
        self.assertIsNotNone(piece)
        self.assertTrue(piece[0, 0, 18])
        self.assertFalse(piece[0, 0, 5])
        self.assertIsNone(split(np.ones_like(signal)))

    def test_fill_preserves_baseline_and_rejects_single_plane(self):
        cp = np.zeros((2, 20, 20), "u4")
        cp[:, 0, 0] = 40
        d4 = np.ones_like(cp)
        d4[0, 10:] = 2
        self.assertEqual(hybrids.fill(cp, d4), 1)
        self.assertTrue((cp[:, 0, 0] == 40).all())
        self.assertFalse(cp[0, 10:].any())
        self.assertTrue((cp[1, 10:] == 41).all())
