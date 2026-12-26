"""FastAPI application: wiring only. Business rules live in app/services."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError

from app.api import boxes, diagnostics, export, frames, health, videos
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.errors import AppError
from app.services.video_service import fail_interrupted_videos

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("framesure")

FRAME_HEADERS = ["X-Frame-Index", "X-Frame-Pts", "X-Frame-Timestamp", "X-Frame-Checksum",
                 "X-Annotation-Count", "Content-Disposition"]


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Runs once at startup (before `yield`) and once at shutdown (after)."""
    try:
        with SessionLocal() as db:
            interrupted = fail_interrupted_videos(db)
            if interrupted:
                logger.warning("Marked %s interrupted video(s) as failed", interrupted)
    except OperationalError:
        # /health reports the database state; the API should still start.
        logger.error("Database not reachable at startup")
    yield


app = FastAPI(
    title="FrameSure API",
    version="1.0.0",
    description="Frame-accurate video annotation. Frames are addressed by zero-based "
                "`frame_index`; box coordinates are image pixels (COCO convention).",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware, allow_origins=get_settings().cors_origin_list,
    allow_methods=["*"], allow_headers=["*"], expose_headers=FRAME_HEADERS)


@app.exception_handler(AppError)
async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message, "code": exc.code})


@app.exception_handler(RequestValidationError)
async def handle_request_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
    """422 for a malformed request.

    FastAPI's default handler echoes the rejected input back. For a body that
    contains NaN/Infinity that echo cannot be encoded as JSON and the client
    got a 500 instead of a 422 (found by tests/test_boxes.py). We return only
    where the problem is and what it is.
    """
    problems = [{"loc": list(error["loc"]), "msg": error["msg"], "type": error["type"]}
                for error in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": problems, "code": "validation_error"})


@app.exception_handler(IntegrityError)
async def handle_integrity_error(_: Request, exc: IntegrityError) -> JSONResponse:
    # A database constraint said no (e.g. box on a frame that was just deleted).
    logger.warning("Integrity error: %s", exc.orig)
    return JSONResponse(status_code=409, content={
        "detail": "The change conflicts with the stored data (a database constraint rejected it).",
        "code": "integrity_error"})


@app.exception_handler(OperationalError)
async def handle_database_down(_: Request, exc: OperationalError) -> JSONResponse:
    logger.error("Database error: %s", exc.orig)
    return JSONResponse(status_code=503, content={
        "detail": "The database is not reachable. Try again in a moment.",
        "code": "database_unavailable"})


for module in (health, videos, frames, boxes, export, diagnostics):
    app.include_router(module.router)
