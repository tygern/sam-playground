import base64
import os
import unittest
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from sam_playground.config import STATIC
from sam_playground.main import app


class PlaygroundTest(unittest.TestCase):
    def test_validation(self):
        with TestClient(app) as client:
            for prompt, confidence in [(" ", 0.5), ("person", 2), ("person", 0.4)]:
                response = client.post(
                    "/api/segment",
                    files={"image": ("bad.png", b"invalid")},
                    data={"prompt": prompt, "confidence": confidence},
                )
                self.assertEqual(response.status_code, 422)

    @unittest.skipUnless(os.getenv("SAM_TEST_METAL") == "1", "local Metal test")
    def test_real_segmentation(self):
        with TestClient(app) as client:
            sample = (STATIC / "astronaut.png").read_bytes()
            response = client.post(
                "/api/segment",
                files={"image": ("sample.png", sample)},
                data={"prompt": "person"},
            )
            self.assertEqual(response.status_code, 200, response.text[:200])
            result = response.json()
            person = result["objects"][0]
            mask = Image.open(BytesIO(base64.b64decode(person["mask"])))
            self.assertEqual(mask.size, (result["width"], result["height"]))
            self.assertEqual(mask.convert("L").histogram()[255], person["pixels"])
            self.assertTrue(0.2 < person["pixels"] / (mask.width * mask.height) < 0.7)
            self.assertGreater(person["score"], 0.8)
