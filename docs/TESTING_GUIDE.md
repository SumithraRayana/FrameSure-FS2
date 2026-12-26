# Testing guide

| Suite | Count | Command | Needs |
|---|---:|---|---|
| Backend (pytest, real PostgreSQL) | 61 | `docker compose exec api python -m pytest -q` | running stack |
| Frontend (vitest + React Testing Library) | 57 | `cd frontend && npm ci && npm test` | Node 22 |
| Accuracy, API level | 40 jumps | `docker compose exec api python /srv/scripts/verify_frame_accuracy.py` | running stack |
| Accuracy, browser + Seek Lab | 40 jumps + baseline | `python scripts/verify_browser_accuracy.py` | running stack, host Python, Chromium |
| Workflow in a browser | 12 steps | `python scripts/e2e_workflow.py` | same |

Host setup for the two browser scripts:
`pip install -r scripts/requirements-e2e.txt && python -m playwright install chromium`
(or pass `--chrome /path/to/chrome`). Default URLs are `--web http://localhost:3000 --api http://localhost:8000`.

## Backend tests (`backend/tests/`)

`conftest.py` creates a database `framesure_test`, runs the Alembic migration
on it (so the migration is tested), points `DATA_DIR` to a temp folder, and
uploads the two test clips once per session through `POST /videos`. Boxes
are deleted after every test.

| File | What it proves |
|---|---|
| `test_health.py` | `/health` ok; 503 when the database is unreachable; required paths exist in OpenAPI |
| `test_video_processing.py` | frame count equals ffprobe; CFR is exactly 30000/1001 with one gap; VFR has ≥5 distinct gaps; manifest PTS equal an independent ffprobe run and are not `index / fps`; image bytes match stored checksum; `.txt` → 415; garbage `.mp4`, truncated file, empty file → 422 with nothing left in the database or on disk; a `../../` file name is harmless |
| `test_frame_accuracy.py` | 20 seeded jumps per clip over HTTP all correct; a deliberately shifted server is detected as 3 misses; every one of the 699 frames shows its own number; the reader returns "unreadable" on noise |
| `test_boxes.py` | create returns id + frame identity; reload gives identical numbers; a box is not visible on neighbouring frames; range queries; update, partial update; stale version → 409; frame cannot be changed; delete by query and by body; other video's box → 404; 12 kinds of invalid box → 422; NaN/Infinity → 422; box may touch the edges; wrong frame checksum → 409; PostgreSQL itself rejects a box on a missing frame or with zero size; deleting a video removes frames and boxes |
| `test_export.py` | COCO structure and download headers; **exported boxes equal saved boxes bit for bit**, with the right frame and label; image entries carry index, PTS and checksum; references resolve and boxes are inside images; empty frames only on request; export follows updates and deletes |
| `test_seed.py` | seed loads three clips and demo boxes; running it again changes nothing |

## Frontend tests (`frontend/src/**/*.test.ts(x)`)

| File | What it proves |
|---|---|
| `utils/geometry.test.ts` | screen→image mapping at corners; the same image point at five window sizes/zooms; move and resize stay inside the frame and never flip; rounding keeps boxes inside |
| `workspace/boxEditor.test.ts` | add/move/relabel/delete with undo and redo; no history entry for no-ops; history never crosses frames; late data for an old frame is ignored |
| `workspace/syncBoxes.test.ts` | only differences are sent; a save always uses the frame captured at its start; created boxes are patched afterwards; undo uses the server's current version; partial progress is kept when a request fails |
| `workspace/frameCache.test.ts` | one download per frame; least-recently-used eviction releases memory; failures are not cached; capacity follows the memory budget |
| `workspace/BoxOverlay.test.tsx` | mouse drags in screen pixels create/move/resize boxes in image pixels; clamping; click ≠ new box; Escape cancels; read-only during playback; markup does not depend on scale |
| `workspace/Transport.test.tsx` | Enter jumps; `450`, `-1`, `12.5`, `abc`, empty are rejected with a message; Escape restores; buttons disabled at the ends |
| `workspace/useShortcuts.test.tsx` | combo names; default prevented; no single-key shortcuts while typing; newest handlers are used |
| `library/UploadPanel.test.tsx` | type and empty-file validation before upload; progress → processing → done; server error text is shown |

## Reproducing a failure

- Accuracy scripts and `pick_jumps` take `--seed`; a failing jump prints the
  requested frame, the returned frame, the number on the picture and the
  checksum result. Re-run with the same seed, or open the frame in the UI
  with `G`, the number, `Enter`.
- `python -m pytest tests/test_boxes.py::test_stale_version_is_a_409_conflict -x -vv`
  runs one test with full output.
- The API check can be run from the UI too: the "accuracy" button on the
  viewer.

## What is not tested

Firefox and Safari; touch input; very large or rotated videos; the nginx
configuration and the image builds (see `DOCKER_GUIDE.md`); the CI workflow
has not run yet.
