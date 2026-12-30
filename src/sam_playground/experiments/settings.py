"""A private local study config can override the bundled templates."""

import os

import yaml

from ..config import PLANS, ROOT


def load_plan(name):
    path = ROOT / "experiments" / (name + ".local.yaml")
    if not path.is_file():
        path = PLANS / (name + ".yaml")
    return yaml.safe_load(path.read_text())


CONFIG = load_plan("round-01")
for key in ("sam", "cellpose"):
    if value := os.getenv("SAM_BASE_" + key.upper()):
        CONFIG[key] = value
