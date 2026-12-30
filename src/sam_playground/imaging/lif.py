"""Local Leica stacks. File paths never come from the client."""

from typing import Literal

import numpy as np
from fastapi import HTTPException
from liffile import LifFile
from pydantic import BaseModel, Field

from ..config import DATA


def sources():
    return {
        p.name: p
        for p in DATA.glob("*")
        if p.suffix.lower() == ".lif" and not p.is_symlink() and p.is_file()
    }


def describe(a):
    sizes = a.sizes
    coords = a.coords
    units = {
        d.get("DimID"): d.get("Unit")
        for d in a.xml_element.findall(
            "Data/Image/ImageDescription/Dimensions/DimensionDescription"
        )
    }
    spacing = []
    for i, axis in enumerate("XYZ", 1):
        factor = {"m": 1e6, "mm": 1e3, "µm": 1, "um": 1}.get(units.get(str(i)))
        value = None
        if factor and sizes.get(axis, 1) > 1:
            value = abs(float(coords[axis][1] - coords[axis][0])) * factor
        spacing.append(value or None)
    channels = [
        c.get("LUTName", "")
        for c in a.xml_element.findall(
            "Data/Image/ImageDescription/Channels/ChannelDescription"
        )
    ]
    return {
        "name": a.name,
        "width": sizes["X"],
        "height": sizes["Y"],
        "depth": sizes.get("Z", 1),
        "times": sizes.get("T", 1),
        "spacing": spacing,
        "dtype": str(a.dtype),
        "colors": (channels or [""])[: sizes.get("C", 1)],
        "supported": all(k in "XYZCT" or v == 1 for k, v in sizes.items()),
    }


class View(BaseModel):
    file: str
    series: int = Field(ge=0)
    t: int = Field(ge=0, default=0)
    channels: list[int] = Field(min_length=1, max_length=3)
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    scale: int = Field(ge=1, le=128, default=1)

    def open(self):
        path = sources().get(self.file)
        if not path:
            raise HTTPException(404, "LIF file unavailable.")
        return LifFile(path)

    def image(self, lif):
        if self.series >= len(lif.images):
            raise HTTPException(404, "Unknown series.")
        a = lif.images[self.series]
        s = a.sizes
        if (
            self.x + self.width > s["X"]
            or self.y + self.height > s["Y"]
            or self.t >= s.get("T", 1)
            or min(self.channels) < 0
            or max(self.channels) >= s.get("C", 1)
            or self.scale > min(self.width, self.height)
            or any(k not in "XYZCT" and v > 1 for k, v in s.items())
        ):
            raise HTTPException(
                422, "Unsupported dimensions or selection outside stack."
            )
        return a

    def read(self, a, z):
        if not 0 <= z < a.sizes.get("Z", 1):
            raise HTTPException(422, "Invalid Z plane.")
        planes = []
        for c in self.channels:
            idx = {"Z": z, "C": c, "T": self.t}
            plane = a.frame(**{k: idx.get(k, 0) for k in a.sizes if k not in "YX"})
            crop = plane[self.y : self.y + self.height, self.x : self.x + self.width]
            if self.scale > 1:
                import cv2

                crop = cv2.resize(
                    crop.astype(np.float32),
                    (self.width // self.scale, self.height // self.scale),
                    interpolation=cv2.INTER_AREA,
                )
            planes.append(crop)
        return np.stack(planes, axis=-1)


class Analysis(View):
    # The legacy preview coordinates are accepted but never used for inference.
    x: int = 0
    y: int = 0
    width: int = 1
    height: int = 1
    scale: int = 1

    def full_field(self, lif):
        base = self.model_copy(
            update={"x": 0, "y": 0, "width": 1, "height": 1, "scale": 1}
        )
        info = describe(base.image(lif))
        return base.model_copy(
            update={"width": info["width"], "height": info["height"]}
        ), info

    model: Literal["cellpose", "sam"]
    prompt: str = Field(default="nuclei", max_length=120)
    confidence: float = Field(default=0.25, ge=0.05, le=0.95)
    max_area: float = Field(default=0.25, ge=0.01, le=1)
    threshold: float = Field(default=0, ge=-6, le=6)
    first: int = Field(ge=0)
    last: int = Field(ge=0)
