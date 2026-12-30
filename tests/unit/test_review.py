import unittest

import numpy as np
from scipy.ndimage import find_objects

from sam_playground.experiments.comparison import compare
from sam_playground.experiments.review import measure


class ReviewTests(unittest.TestCase):
    def test_id_invariance(self):
        a = np.array([[[0, 1, 2], [1, 1, 2]]], dtype="uint32")
        s, _ = compare(a, a * 13)
        self.assertEqual(s["matched"], 2)
        self.assertEqual(s["baseline_voxels_kept"], 1)
        self.assertEqual(s["merges"] + s["splits"], 0)

    def test_merge_and_split(self):
        a = np.array([[[1, 1, 2, 2, 0]]], dtype="uint32")
        b = np.array([[[8, 8, 8, 8, 0]]], dtype="uint32")
        s, g = compare(a, b)
        self.assertEqual(s["matched"], 0)
        self.assertEqual(g["merges"].tolist(), [8])
        self.assertEqual(compare(b, a)[1]["splits"].tolist(), [8])

    def test_unmatched(self):
        a = np.array([[[0, 7, 0]]], dtype="uint32")
        b = np.array([[[3, 0, 0]]], dtype="uint32")
        s, g = compare(a, b)
        self.assertEqual(g["lost"].tolist(), [7])
        self.assertEqual(g["added"].tolist(), [3])
        self.assertEqual(s["new_voxels"], 1)
        self.assertEqual(compare(a, a * 0)[0]["lost"], 1)

    def test_contrast_excludes_neighbors(self):
        a = np.zeros((4, 20, 20), dtype="uint32")
        a[1, 9:12, 9:12] = 1
        a[2, 10, 10] = 1
        a[1, 12:15, 9:12] = 2
        raw = np.full_like(a, 5, dtype="uint8")
        raw[a == 1] = 12
        raw[a == 2] = 250
        r = measure(raw, a, find_objects(a), 1)
        self.assertEqual((r["x"], r["y"], r["z"]), (10, 10, 1))
        self.assertEqual((r["contrast"], r["planes"], r["end"]), (7, 2, False))
