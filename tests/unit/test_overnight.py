import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from sam_playground.experiments import runner as overnight


class TileCacheTests(unittest.TestCase):
    def test_empty_float_and_nonempty_binary_masks(self):
        images = np.zeros((2, 16, 16, 3), dtype="uint8")
        mask = np.zeros((1, 16, 16), dtype="uint8")
        mask[0, 3:6, 1:7] = 1
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(overnight.app, "predictor") as predictor,
        ):
            predictor.return_value.predict.side_effect = [
                SimpleNamespace(scores=np.zeros(0), masks=np.zeros((0, 16, 16))),
                SimpleNamespace(scores=[0.9], masks=mask),
            ]
            path = Path(folder) / "tile.npz"
            overnight.infer_tile(path, images, "nucleus")
            with np.load(path) as tile:
                first, second = [
                    overnight.decode_tile(tile, z, 16, 16, overnight.CFG["A2"])
                    for z in (0, 1)
                ]
                self.assertFalse(first.any())
                np.testing.assert_array_equal(second, mask[0])
