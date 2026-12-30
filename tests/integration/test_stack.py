"""Exercise the whole job pipeline without model files, a GPU or private images."""

import json
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import numpy as np
import tifffile

from sam_playground.imaging.lif import Analysis
from sam_playground.models import base
from sam_playground.segmentation import jobs


class StackTests(TestCase):
    def test_export_linked_sam_masks(self):
        z, y, x = np.indices((3, 64, 64))
        volume = np.where((y - 32) ** 2 + (x - 30 - z) ** 2 < 36, 200, 0).astype(
            "uint8"
        )

        def predict(image, **kwargs):
            return SimpleNamespace(
                scores=np.array([0.95]), masks=[np.array(image)[:, :, 0] > 0]
            )

        req = Analysis(
            file="synthetic.lif",
            series=0,
            model="sam",
            channels=[0],
            width=64,
            height=64,
            first=0,
            last=2,
        )
        stack = SimpleNamespace(
            sizes={"X": 64, "Y": 64, "Z": 3, "C": 1}, frame=lambda Z, C: volume[Z]
        )
        job = {"id": "a" * 32}
        with (
            TemporaryDirectory() as tmp,
            patch.object(jobs, "OUTPUT", Path(tmp)),
            patch.object(
                Analysis,
                "open",
                return_value=nullcontext(SimpleNamespace(images=[stack])),
            ),
            patch.object(
                base, "predictor", return_value=SimpleNamespace(predict=predict)
            ),
        ):
            jobs.run(job, req, [0.3, 0.3, 2.0])
            path = Path(tmp) / job["id"]
            status = json.loads((path / "status.json").read_text())
            self.assertEqual(status["state"], "done")
            self.assertEqual(status["count"], 1)
            labels = tifffile.imread(path / "labels.ome.tif")
            np.testing.assert_array_equal(labels, volume > 0)
            np.testing.assert_array_equal(labels, np.load(path / "labels.npy"))
            self.assertTrue((path / "objects.csv").is_file())
