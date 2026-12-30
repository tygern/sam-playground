from typing import Callable, Protocol

import numpy as np

from ..imaging import tiling
from ..imaging.lif import Analysis
from ..imaging.preprocessing import rgb
from ..segmentation.linking import link
from .cellpose import cellpose
from .sam import predictor


class VolumeModel(Protocol):
    def segment(
        self,
        data: np.ndarray,
        request: Analysis,
        spacing: list[float],
        job: dict,
        report: Callable,
    ) -> np.ndarray:
        """Return a ZYX label volume for a ZYXC stack."""
        ...


class SAM:
    def segment(self, data, request, spacing, job, report):
        return tiling.tiled_sam(data, request, predictor, job, rgb, link, report)


class Cellpose:
    def segment(self, data, request, spacing, job, report):
        return tiling.tiled_cellpose(data, request, cellpose(), spacing, job, report)


MODELS: dict[str, VolumeModel] = {"sam": SAM(), "cellpose": Cellpose()}
