import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from sam_playground.api import experiments
from sam_playground.main import app


class ReportTests(TestCase):
    def test_legacy_and_new_routes_are_scoped(self):
        with TemporaryDirectory() as tmp, TestClient(app) as client:
            root = Path(tmp) / "reports"
            (root / "round2").mkdir(parents=True)
            (root / "round2/progress.json").write_text(json.dumps({"done": 5}))
            private = Path(tmp) / "private.json"
            private.write_text("{}")
            (root / "escape.json").symlink_to(private)
            (root / "test.npy").write_bytes(b"data")
            with patch.object(experiments, "WEB", root):
                for prefix in ["/static/night", "/api/experiments"]:
                    self.assertEqual(
                        client.get(prefix + "/round2/progress.json").json(), {"done": 5}
                    )
                    for path in ["/escape.json", "/test.npy", "/%2e%2e/private.json"]:
                        self.assertEqual(client.get(prefix + path).status_code, 404)
