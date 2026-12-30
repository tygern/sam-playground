"""Application assets ship in the wheel. User data lives outside it."""

import os
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
STATIC = PACKAGE / "static"
ROOT = Path(os.getenv("SAM_HOME", Path.cwd())).expanduser().resolve()
DATA = Path(os.getenv("SAM_DATA", ROOT / "data")).expanduser().resolve()
OUTPUT = ROOT / ".results"
WEB = Path(os.getenv("SAM_REPORTS", OUTPUT / "reports")).expanduser().resolve()
PLANS = PACKAGE / "experiments" / "plans"
os.environ.setdefault("HF_HOME", str(ROOT / ".hf"))
os.environ.setdefault("CELLPOSE_LOCAL_MODELS_PATH", str(ROOT / ".cellpose"))
