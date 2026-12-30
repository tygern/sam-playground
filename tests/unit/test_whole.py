"""Regression tests for native inference and projections at different zooms."""

import json
import os
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from sam_playground.api import volumes
from sam_playground.config import DATA
from sam_playground.imaging import tiling as whole
from sam_playground.imaging.lif import Analysis
from sam_playground.main import app
from sam_playground.segmentation import jobs
from sam_playground.segmentation.linking import link


class TilingTests(unittest.TestCase):
    def test_grid(self):
        for length in (127, 256, 257, 1024, 2863, 3782):
            starts = whole.starts(length)
            self.assertEqual(starts[0], 0)
            self.assertEqual(starts[-1], max(0, length - 256))
            self.assertTrue(all(0 < gap <= 208 for gap in np.diff(starts)))

    def test_native_sam_tile_overlap_and_z_linking(self):
        # Four tiles meet at (200, 200). The central object must keep a
        # single ID across both seam directions and all three depth planes.
        data = np.zeros((3, 400, 400, 1), dtype=np.uint8)
        data[:, 180:220, 180:220] = 255
        data[:, 368:400, 366:400] = 128
        data[:, 0:32, 0:32] = 128
        sizes = []

        def predict(plane, **kwargs):
            sizes.append(plane.size)
            channel = np.array(plane)[:, :, 0]
            return SimpleNamespace(
                scores=[0.8, 0.9],
                masks=[channel == 255, (channel > 0) & (channel < 255)],
            )

        request = SimpleNamespace(prompt="nucleus", confidence=0.11, max_area=0.11)
        labels = whole.tiled_sam(
            data,
            request,
            lambda: SimpleNamespace(predict=predict),
            {},
            volumes.rgb,
            link,
            lambda job: None,
        )
        self.assertEqual(sizes, [(256, 256)] * 12)
        np.testing.assert_array_equal(labels > 0, data[..., 0] > 0)
        self.assertEqual(np.unique(labels).size, 4)
        self.assertEqual(np.unique(labels[:, 180:220, 180:220]).size, 1)

    def test_cellpose_merges_xyz_blocks(self):
        visited = []
        data = np.zeros((2, 80, 1600, 1), dtype=np.uint8)
        data[:, 10:50, 640:970] = 1
        data[:, 40:60, 1450:1520] = 2

        def segment(x, **kwargs):
            self.assertTrue(kwargs["do_3D"])
            self.assertEqual(kwargs["anisotropy"], 6)
            visited.append(x.shape)
            return x[..., 0], None, None

        labels = whole.tiled_cellpose(
            data,
            SimpleNamespace(threshold=0),
            SimpleNamespace(eval=segment),
            [0.3, 0.3, 1.8],
            {},
            lambda job: None,
        )
        self.assertEqual(len(visited), 2)
        np.testing.assert_array_equal(labels, data[..., 0])

    @unittest.skipUnless(
        (DATA / os.getenv("SAM_TEST_LIF", "")).is_file(), "local LIF required"
    )
    def test_legacy_zoom_is_ignored(self):
        for size, scale in [(128, 1), (1024, 1), (3782, 4)]:
            req = Analysis(
                file=os.environ["SAM_TEST_LIF"],
                series=0,
                channels=[9],
                x=500,
                y=300,
                width=size,
                height=size,
                scale=scale,
                model="sam",
                first=0,
                last=8,
            )
            with req.open() as lif:
                full, _ = req.full_field(lif)
            self.assertEqual(
                (full.x, full.y, full.width, full.height, full.scale),
                (0, 0, 3782, 2863, 1),
            )

    def test_zoom_only_crops_saved_labels(self):
        with (
            tempfile.TemporaryDirectory() as td,
            patch.object(volumes, "OUTPUT", Path(td)),
            patch.object(jobs, "OUTPUT", Path(td)),
            TestClient(app) as c,
        ):
            uid = "d" * 32
            folder = Path(td) / uid
            folder.mkdir()
            (folder / "settings.json").write_text(json.dumps({"model": "sam"}))
            volumes.report({"state": "done", "id": uid})
            labels = np.arange(2 * 50 * 60, dtype=np.uint32).reshape(2, 50, 60)
            np.save(folder / "labels.npy", labels)
            np.save(folder / "depth.npy", labels.astype("uint8"))

            def read(asset, **params):
                response = c.get(f"/api/lif/jobs/{uid}/{asset}", params=params)
                self.assertEqual(response.status_code, 200)
                return np.asarray(Image.open(BytesIO(response.content)))

            view = {"x": 6, "y": 11, "width": 22, "height": 25}
            xy = read("overlay", z=1)
            np.testing.assert_array_equal(read("overlay", z=1, **view), xy[11:36, 6:28])
            for asset in ("depth", "depth-labels"):
                np.testing.assert_array_equal(
                    read(asset, z=3, **view), read(asset, z=14)[:, 6:28]
                )
            self.assertEqual(
                c.get(f"/api/lif/jobs/{uid}/overlay?width=61").status_code, 422
            )
