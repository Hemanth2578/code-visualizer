"""FastAPI app: the run endpoint plus the static frontend."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .catalog import CATALOG
from .models import Algorithm, RunRequest, RunResponse
from .tracer.runner import run_code

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"

app = FastAPI(title="Code Visualizer")
app.add_middleware(GZipMiddleware, minimum_size=1024)


@app.post("/api/run", response_model=RunResponse)
def run(request: RunRequest):
    # A plain `def` endpoint runs in the threadpool, so the blocking subprocess
    # wait does not stall the event loop. The trace is returned as-is: validating
    # up to 20,000 events through Pydantic would only add latency.
    return JSONResponse(run_code(request.code))


@app.get("/api/algorithms", response_model=list[Algorithm])
def algorithms():
    return CATALOG


app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
