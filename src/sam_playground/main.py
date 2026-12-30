from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .api import experiments, images, volumes
from .config import STATIC

app = FastAPI(title="SAM Playground")
app.include_router(images.router)
app.include_router(volumes.router)
app.include_router(experiments.router)
app.mount("/static", StaticFiles(directory=STATIC))


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
