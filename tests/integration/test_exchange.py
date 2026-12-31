import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import numpy as np
import tifffile
from fastapi.testclient import TestClient

from sam_playground import exchange, saved
from sam_playground.main import app


class Exchanges(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.data = self.path / "data"
        self.data.mkdir()
        self.output = self.path / ".results"
        for module, name, value in [
            (exchange, "DATA", self.data),
            (exchange, "OUTPUT", self.output),
            (saved, "OUTPUT", self.output),
            (saved, "WEB", self.output / "reports"),
        ]:
            self.enterContext(patch.object(module, name, value))
        self.lif = self.data / "demo.lif"
        self.lif.write_bytes(b"synthetic source")

    def test_dataset(self):
        archive = self.path / "source.zip"
        exchange.pack(archive, filename=self.lif.name)
        with self.assertRaisesRegex(ValueError, "already exists"):
            exchange.install(archive)
        self.lif.unlink()
        exchange.install(archive)
        self.assertEqual(self.lif.read_bytes(), b"synthetic source")

    def test_result(self):
        uid = "1" * 32
        folder = self.output / uid
        folder.mkdir(parents=True)
        (folder / "status.json").write_text(
            json.dumps(
                {
                    "state": "done",
                    "id": uid,
                    "model": "cellpose",
                    "count": 1,
                    "seconds": 1,
                }
            )
        )
        (folder / "settings.json").write_text(
            json.dumps(
                {
                    "file": self.lif.name,
                    "width": 32,
                    "height": 32,
                    "first": 0,
                    "last": 1,
                }
            )
        )
        (folder / "objects.csv").write_text("id\n1")
        arr = np.ones((2, 32, 32), dtype="uint32")
        np.save(folder / "depth.npy", arr.astype("u1"))
        tifffile.imwrite(folder / "labels.ome.tif", arr, metadata={"axes": "ZYX"})
        archive = self.path / "result.zip"
        exchange.pack(archive, run=uid)
        self.lif.write_bytes(b"unrelated")
        with self.assertRaisesRegex(ValueError, "different LIF"):
            exchange.install(archive)
        self.lif.write_bytes(b"synthetic source")
        exchange.install(archive)
        with TestClient(app) as client:
            job = client.get("/api/lif/saved").json()[0]
            for asset in [
                "overlay",
                "depth",
                "depth-labels",
                "objects.csv",
                "settings.json",
            ]:
                response = client.get(f"/api/lif/jobs/{job['id']}/{asset}")
                self.assertEqual(response.status_code, 200)
        with self.assertRaisesRegex(ValueError, "already exists"):
            exchange.install(archive)

    def test_refuses_unexpected_paths(self):
        archive = self.path / "bad.zip"
        with ZipFile(archive, "w") as z:
            z.writestr(
                "exchange.json",
                json.dumps({"kind": "dataset", "version": 1, "file": "../other.lif"}),
            )
        with self.assertRaises(ValueError):
            exchange.install(archive)
