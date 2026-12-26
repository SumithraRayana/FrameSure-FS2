# Backend guide

Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2 (sync, psycopg 3), Alembic.
All commands below are run from `backend/`.

## Folder map

```
app/
  main.py                 app object, CORS, error handlers, router registration, startup hook
  seed.py                 idempotent demo data          wait_for_db.py   used by the entrypoint
  core/config.py          Settings from environment     core/database.py  engine, SessionLocal, get_db
  core/errors.py          AppError and subclasses (status code + code string)
  models/video.py         Video, Frame                  models/annotation.py  Category, Annotation
  schemas/video.py        VideoOut, FrameOut, FrameManifest
  schemas/box.py          BoxCreate, BoxUpdate, BoxOut, CategoryCreate ...
  api/                    health, videos, frames, boxes, export, diagnostics (routers)
  services/storage.py     paths under DATA_DIR, path-traversal guard
  services/video_service.py   upload checks, ingest, list, delete
  services/frame_service.py   frame lookup, manifest
  services/box_service.py     box rules, categories
  services/export_service.py  COCO
  services/accuracy_service.py  random-jump check shared by API, script, tests
  video_processing/probe.py   ffprobe      extract.py  ffmpeg + manifest      frame_number_reader.py
alembic/                  env.py + versions/0001_initial_schema.py
tests/                    pytest suite (real PostgreSQL)
```

## How a request travels

`POST /videos/4/boxes`:

1. uvicorn hands the request to FastAPI; the path matches `create_box` in `api/boxes.py`.
2. FastAPI builds the arguments: `video_id=4` from the path, the JSON body
   validated into `BoxCreate` (422 here if a field is wrong), and a database
   session from `get_db`.
3. The router calls `box_service.create_box(db, 4, data)`.
4. The service loads the frame (`frame_service.get_frame`: 404 unknown
   video, 409 not ready, 422 index out of range), compares
   `expected_frame_checksum`, checks the box fits the frame, finds or creates
   the category, adds the `Annotation`, commits.
5. `to_box_out` builds the response model; FastAPI serialises it with status 201.
6. `get_db`'s `finally` closes the session.

If the service raises an `AppError`, the handler in `main.py` returns
`{"detail", "code"}` with that error's status.

## Rules worth knowing

- **Sync endpoints** (`def`, not `async def`): FastAPI runs them in a thread
  pool, so a long ffmpeg call does not block other requests, and the code
  reads top to bottom.
- **Subprocesses** are always called with an argument list and no shell;
  the uploaded file name never reaches a command line (only its extension is
  kept, the stored name is `original.<ext>`).
- **Files** live under `DATA_DIR/videos/<id>/`; every path read from the
  database goes through `storage.resolve_inside_data_dir`, which refuses
  anything outside `DATA_DIR`.
- **Upload limits** (`core/config.py`): `MAX_UPLOAD_MB=200`,
  `MAX_VIDEO_SECONDS=180`, `MAX_FRAMES=6000`.
- **Labels** are normalised (trimmed, single spaces, lower-case) and created
  on first use.
- **Logging** goes to stdout; messages contain ids, not filesystem paths.

## Running without Docker

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt          # needs ffmpeg + ffprobe on PATH
export DATABASE_URL=postgresql+psycopg://framesure:framesure@localhost:5432/framesure
alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload --port 8000
python -m pytest -q
```

## Changing the schema

Edit the model, then `alembic revision --autogenerate -m "what changed"`,
read the generated file, and `alembic upgrade head`. The container runs
`alembic upgrade head` at every start.
