from functools import lru_cache


@lru_cache(maxsize=1)
def cellpose():
    from cellpose.models import CellposeModel

    return CellposeModel(gpu=True, pretrained_model="cpsam_v2")
