from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ..config import WEB

router = APIRouter()


@router.get("/api/experiments/{asset:path}")
@router.get("/static/night/{asset:path}", include_in_schema=False)
def asset_file(asset: str):
    path = (WEB / asset).resolve()
    if (
        not path.is_relative_to(WEB.resolve())
        or path.suffix not in {".json", ".csv", ".png", ".txt"}
        or not path.is_file()
    ):
        raise HTTPException(404, "Unknown experiment asset.")
    return FileResponse(path, headers={"Cache-Control": "no-cache"})
