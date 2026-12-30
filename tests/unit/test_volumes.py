import os
import unittest
from io import BytesIO

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from sam_playground.config import DATA
from sam_playground.main import app
from sam_playground.segmentation.linking import link


class VolumeTests(unittest.TestCase):
    def test_adjacent_linking(self):
        prev = np.array([[7, 7, 0], [7, 7, 0]], dtype=np.uint32)
        current = np.array([[1, 1, 0], [1, 0, 2]], dtype=np.uint32)
        labels, last = link(prev, current, 7)
        self.assertEqual(last, 8)
        np.testing.assert_array_equal(labels, [[7, 7, 0], [7, 0, 8]])
        split, last = link(prev, np.array([[1, 1, 0], [2, 2, 0]]), 7)
        self.assertEqual(set(split.ravel()), {0, 7, 8})

    def test_file_scope(self):
        with TestClient(app) as client:
            r = client.post(
                "/api/lif/preview?z=0",
                json={
                    "file": "../outside.lif",
                    "series": 0,
                    "x": 0,
                    "y": 0,
                    "width": 128,
                    "height": 128,
                    "channels": [0],
                },
            )
            self.assertEqual(r.status_code, 404)

    @unittest.skipUnless(
        (DATA / os.getenv("SAM_TEST_LIF", "")).is_file(), "local LIF required"
    )
    def test_leica(self):
        with TestClient(app) as client:
            series = next(
                s
                for s in client.get("/api/lif").json()
                if s["file"] == os.environ["SAM_TEST_LIF"]
            )
            self.assertEqual((series["depth"], len(series["colors"])), (9, 14))
            np.testing.assert_allclose(
                series["spacing"], [0.31566, 0.31566, 1.99762], atol=0.0001
            )
            view = {
                "file": series["file"],
                "series": 0,
                "x": 1827,
                "y": 1368,
                "width": 128,
                "height": 128,
                "channels": [9, 2],
            }
            response = client.post("/api/lif/preview?z=4", json=view)
            self.assertEqual(Image.open(BytesIO(response.content)).size, (128, 128))
            for z in [-1, 9]:
                self.assertEqual(
                    client.post(f"/api/lif/preview?z={z}", json=view).status_code, 422
                )
