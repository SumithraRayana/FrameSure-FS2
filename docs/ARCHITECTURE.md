# Architecture

## The one idea

A browser `<video>` element is addressed by **time**. A training label must be
addressed by **frame**. Converting between the two in the browser is where
boxes end up on the wrong frame. FrameSure removes the conversion: the server
decodes the video once into numbered frames, and from then on every part of
the system (player, boxes, database, export) speaks only "frame index".

## System

```mermaid
flowchart LR
    subgraph Browser
        UI[React app<br/>player + box tool]
    end
    subgraph "docker compose"
        NGINX[web: nginx<br/>static site + /api proxy]
        API[api: FastAPI<br/>uvicorn]
        DB[(db: PostgreSQL 16)]
        VOL[/media volume<br/>original videos + frame JPEGs/]
        FF[ffprobe / ffmpeg<br/>inside api container]
    end
    UI -- "http://localhost:3000" --> NGINX
    NGINX -- "/api/* -> :8000/*" --> API
    UI -. "http://localhost:8000 (direct, for testers)" .-> API
    API --> DB
    API --> VOL
    API --> FF
    FF --> VOL
```

Three containers, one command. `db` must be healthy before `api` starts;
`api` runs migrations and the demo seed, and only then reports healthy;
`web` starts after that.

## Upload: from file to frame manifest

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API (video_service)
    participant F as ffprobe / ffmpeg
    participant D as PostgreSQL
    B->>A: POST /videos (multipart file)
    A->>A: extension + MIME + size check, save to temp file
    A->>F: ffprobe (is there a video stream? duration?)
    A->>D: INSERT videos (status = processing), COMMIT
    A->>F: ffmpeg -vf showinfo -fps_mode passthrough -> 000000.jpg ...
    F-->>A: one JPEG per frame + log line "n:N pts:P" per frame
    A->>A: check: #images == #log lines, indexes 0..N-1, pts strictly increasing
    A->>D: INSERT frames (index, pts, seconds, checksum), UPDATE videos ready, COMMIT
    A-->>B: 201 {id, frame_count, frame_rate_mode, ...}
```

If any step fails, the video row and its files are removed and the client
gets a 4xx with a readable message. If the process dies mid-way, the row is
left as `processing` and is marked `failed` at the next start.

## Frame identity lifecycle

```mermaid
flowchart TD
    A[ffmpeg decodes frame N<br/>writes 00000N.jpg, logs pts] --> B[frames row<br/>video_id, frame_index, pts, sha256]
    B --> C[GET /videos/id/frames/N/image<br/>headers: X-Frame-Index, X-Frame-Checksum]
    C --> D[Browser checks X-Frame-Index == N<br/>decodes to ImageBitmap]
    D --> E[Canvas painted in the same React commit<br/>as the frame counter and the boxes]
    E --> F[Reviewer draws a box]
    F --> G[POST boxes: frame_index N + expected_frame_checksum]
    G --> H{checksum == frames.checksum?}
    H -- no --> I[409 Frame identity mismatch]
    H -- yes --> J[annotations row<br/>FK video_id, frame_index -> frames]
    J --> K[COCO image entry: frame_index, pts, sha256]
```

The same `(video_id, frame_index)` pair and the same checksum travel the
whole way. There is no place where a time is converted to a frame.

## Backend layers

| Layer | Folder | Knows about |
|---|---|---|
| Routers | `app/api/` | HTTP: paths, status codes, query/body parsing |
| Schemas | `app/schemas/` | Shape and validation of requests and responses (Pydantic) |
| Services | `app/services/` | Rules: ingest, box validation, export, accuracy check |
| Video processing | `app/video_processing/` | ffprobe/ffmpeg subprocesses, burned-in number reader |
| Models | `app/models/` | Tables, constraints, relationships (SQLAlchemy) |
| Core | `app/core/` | Settings, database session, error types |

Routers call services; services use the ORM session directly. There is no
separate repository layer: with four tables and simple queries it would only
forward calls, so it was left out on purpose.

Errors: services raise `AppError` subclasses (`NotFoundError`,
`ValidationError`, `ConflictError`, ...). `main.py` converts them to
`{"detail": "...", "code": "..."}` with the right status. Pydantic problems
become 422 with a list of `{loc, msg, type}`. Database constraint violations
become 409, an unreachable database 503.

## Frontend structure

```mermaid
flowchart TD
    WP[WorkspacePage<br/>wiring + shortcuts] --> FP[useFramePlayer<br/>requested / displayed frame]
    WP --> FB[useFrameBoxes<br/>draft, undo, autosave]
    FP --> FC[FrameCache LRU] --> API1[api.fetchFrame]
    FB --> BE[boxEditor reducer]
    FB --> SB[syncBoxes diff] --> API2[api create/update/delete]
    WP --> V[Viewer canvas] --> BO[BoxOverlay SVG] --> G[geometry.ts]
    WP --> TL[Timeline] & TR[Transport] & SP[SidePanel] & TB[Toolbar]
```

State lives in two hooks. `useFramePlayer` separates the frame that was
*requested* from the frame that is *displayed*; boxes only ever attach to the
displayed one. `useFrameBoxes` keeps the server's version of each frame's
boxes (baseline) and the reviewer's draft, and saves the difference.
Plain React state and one reducer are enough; there is no state library.

## Annotation lifecycle

1. Frame N is displayed. `useFrameBoxes` loads boxes for the 120-frame chunk
   that contains N (one request) and gives frame N's boxes to the reducer.
2. The reviewer draws. The overlay works in image pixels; on pointer-up the
   rectangle is rounded to 0.01 px and clamped into the frame.
3. 700 ms after the last change (or on `S`, on leaving the frame, before
   export) `flush()` computes draft minus baseline and sends POST / PATCH /
   DELETE. The frame index and checksum are captured when the save starts.
4. Navigation waits for the save. If saving fails the reviewer stays on the
   frame and sees why.
5. Export reads the rows and copies `x, y, width, height` into `bbox`
   unchanged.

## Why this shape fits the task

- 8 GB CPU laptop: decoding happens once at upload with ffmpeg; the browser
  holds at most 12–64 decoded frames (192 MB budget).
- Clips under a minute: pre-extracting every frame is affordable, and it buys
  a simple, checkable identity model.
- "Prove it": every layer exposes the index and checksum, so a script can
  compare them without trusting the UI.

---

# Architecture decision records

## ADR 1: React + FastAPI

- **Context**: the task names React for the player and FastAPI, Flask or Node with PostgreSQL for the API.
- **Decision**: React 19 + TypeScript + Vite; FastAPI + Pydantic + SQLAlchemy 2.
- **Alternatives**: Flask (no built-in validation or OpenAPI); Node/Express (one language, but ffmpeg/OpenCV tooling is more natural in Python).
- **Advantages**: request validation and `/docs` for free; typed code on both sides; Python is the language of the CV team that consumes the labels.
- **Disadvantages**: two languages, two test runners; API types are repeated by hand in `frontend/src/types.ts`.
- **Trade-off**: accepted duplication of types instead of adding a code generator.

## ADR 2: PostgreSQL

- **Context**: boxes must "be stored in a way that cannot drift".
- **Decision**: PostgreSQL 16 with a composite foreign key and CHECK constraints.
- **Alternatives**: SQLite (no server, but weaker concurrency and the task asks for PostgreSQL); a document store (no foreign keys).
- **Advantages**: the database itself refuses a box on a missing frame or with zero size; row locks make the version check race-free.
- **Disadvantages**: a third container; tests need a running server.
- **Trade-off**: tests run on real PostgreSQL rather than a faster fake, because the constraints are the thing being tested.

## ADR 3: Indexed frame extraction

- **Context**: `video.currentTime = n / fps` landed on the wrong frame in 3 of 20 jumps on the constant-rate clip and 18 of 20 on the variable-rate clip (measured, see `reports/naive_seek_baseline.md`).
- **Decision**: decode every frame once at upload (`ffmpeg -fps_mode passthrough`), store one JPEG per frame, and build the manifest from the `showinfo` log of the same process.
- **Alternatives**: (a) `<video>` + seek to the middle of the frame using server-side timestamps: 20/20 in Chrome here, but correctness then depends on each browser's seek behaviour and cannot be verified per frame; (b) WebCodecs + an MP4 demuxer in the browser: exact, no server storage, but far more code and not available everywhere; (c) decode on demand on the server: no storage cost, slower jumps, needs a GOP cache.
- **Advantages**: identity is a stored fact with a checksum; works the same in every browser; CFR and VFR need no special cases.
- **Disadvantages**: 2.2–6.6× the source size on disk (measured), synchronous ingest, JPEG is lossy, no audio.
- **Trade-off**: disk and upload time are spent to make correctness simple. Right for short clips; replaced by (c) at scale.

## ADR 4: Frame index is the annotation identity

- **Context**: a box could be keyed by timestamp or by frame index.
- **Decision**: key by `(video_id, frame_index)`, zero-based, presentation order. PTS and seconds are stored on the frame as attributes, not as keys.
- **Alternatives**: key by PTS (survives re-indexing, but integers in a per-video time base are awkward for clients); key by seconds (floating point, not exact).
- **Advantages**: exact integer equality; the number matches what is drawn on the test clips; a foreign key is possible.
- **Disadvantages**: if a video were re-encoded with different frames, indexes would shift. The export therefore also carries `pts` and `sha256` per image.
- **Trade-off**: simplicity now, with enough extra identity in the export to re-map later.

## ADR 5: Coordinates are image pixels

- **Context**: the overlay is resized and zoomed; COCO wants pixels.
- **Decision**: store `x, y, width, height` as floats in pixels of the extracted frame, origin top-left. The SVG overlay's `viewBox` is the frame size, so the browser does the scaling.
- **Alternatives**: normalized 0–1 (resolution independent, but needs a multiplication at export and rounding can differ); CSS pixels (wrong: changes with window size).
- **Advantages**: the stored numbers are the exported numbers; the export test can demand bit-exact equality; nothing to recompute on resize.
- **Disadvantages**: tied to the resolution of the extracted frames.
- **Trade-off**: frames are immutable once extracted, so resolution independence was not needed.

## ADR 6: Docker Compose

- **Context**: "one `docker compose up` starts everything, demo data loaded automatically".
- **Decision**: three services with health-check ordering; the api entrypoint runs wait-for-db, `alembic upgrade head`, the idempotent seed, then uvicorn.
- **Alternatives**: one container with everything (hides the real architecture); a Makefile around local installs (not one command on a fresh machine).
- **Advantages**: same ffmpeg version everywhere (the image pins Ubuntu 24.04's ffmpeg 6.1.1); named volumes keep data across restarts.
- **Disadvantages**: the first build downloads base images and packages and needs internet.
- **Trade-off**: committed test clips are used for seeding instead of generating them at start, so a clean start does not depend on font rendering in the image.

## ADR 7: COCO mapping

- **Context**: COCO describes still images; we have video frames.
- **Decision**: one COCO `image` per annotated frame, `image.id = frames.id`, `file_name = <video stem>/frame_<index>.jpg`, plus extra keys `video_id`, `frame_index`, `pts`, `timestamp_seconds`, `sha256`. `annotation.id = annotations.id`, `category.id = categories.id`. Frames without boxes are listed only with `?include_empty_frames=true`.
- **Alternatives**: list every frame by default (would present un-reviewed frames as "reviewed, nothing there" and create false negatives in training); a video-specific format such as MOT or CVAT XML (not what was asked).
- **Advantages**: valid for standard COCO tools; ids are stable database ids; each image entry pins the exact frame.
- **Disadvantages**: the JSON does not contain the pixels; a consumer needs the frames or the video.
- **Trade-off**: default favours label correctness over completeness of the image list.
