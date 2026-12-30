"""A private local study config can override the bundled templates."""

import os
from pathlib import Path

import yaml

from ..config import PLANS, ROOT


def load_plan(name):
    path = ROOT / "experiments" / (name + ".local.yaml")
    if override := os.getenv("SAM_PLAN_" + name[-2:]):
        path = Path(override)
    elif not path.is_file():
        path = PLANS / (name + ".yaml")
    import re

    plan = yaml.safe_load(path.read_text())
    for key in [
        plan["batch"],
        *plan["trials"],
        *plan.get("fields", {}),
        *plan.get("recipes", {}),
    ]:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", key):
            raise ValueError("Invalid batch, trial or field name")
    return plan


CONFIG = load_plan("round-01")
for key in ("sam", "cellpose"):
    if value := os.getenv("SAM_BASE_" + key.upper()):
        CONFIG[key] = value
