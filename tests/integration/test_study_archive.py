import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from sam_playground import exchange, study_archive


class StudyArchiveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.source = self.folder / "original"
        self.target = self.folder / "new study"
        self.archive = self.folder / "data.zip"
        self.names = [
            "data/test.lif",
            ".results/reports/review/index.json",
            ".results/test/labels.ome.tif",
            "dataset.json",
            "experiments/test.yaml",
        ]
        for name in self.names + ["Makefile", "data/file.py", ".hf/model.json"]:
            path = self.source / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(name)
        study_archive.pack(self.source, self.archive)

    def test_roundtrip(self):
        with ZipFile(self.archive) as z:
            self.assertEqual(
                set(z.namelist()),
                {"manifest.json"} | {"study/" + n for n in self.names},
            )
        with patch.object(exchange, "ROOT", self.target):
            exchange.install(self.archive)
            with self.assertRaisesRegex(ValueError, "already exists"):
                exchange.install(self.archive)
        study_archive.verify(self.target)
        (self.target / "data/test.lif").write_text("changed")
        with self.assertRaisesRegex(ValueError, "Changed file"):
            study_archive.verify(self.target)

    def test_legacy_data_only(self):
        old = self.folder / "legacy.zip"
        with ZipFile(self.archive) as src, ZipFile(old, "w") as out:
            files = json.loads(src.read("manifest.json"))["files"]
            legacy = {"study/" + n: v for n, v in files.items()}
            for name in legacy:
                out.writestr("SAM-Playground/" + name, src.read(name))
            legacy["Makefile"] = {}
            out.writestr("SAM-Playground/Makefile", "ignore")
            out.writestr(
                "SAM-Playground/manifest.json",
                json.dumps({"format": 1, "files": legacy}),
            )
        with ZipFile(old) as z:
            study_archive.install(z, self.target)
        self.assertFalse((self.target / "Makefile").exists())
        self.assertFalse((self.folder / "Makefile").exists())
        study_archive.verify(self.target)

    def test_invalid_import_leaves_no_study(self):
        for name in ["data/bad.lif", "data/../../outside.lif", "data/app.py"]:
            bad = self.folder / "invalid.zip"
            with ZipFile(bad, "w") as z:
                z.writestr("study/" + name, "test")
                z.writestr(
                    "manifest.json",
                    study_archive.manifest({name: {"bytes": 4, "sha256": "wrong"}}),
                )
            with ZipFile(bad) as z, self.assertRaises(ValueError):
                study_archive.install(z, self.target)
            self.assertFalse(self.target.exists())
            self.assertFalse((self.folder / "outside.lif").exists())
