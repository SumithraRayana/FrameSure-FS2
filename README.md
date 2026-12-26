# FrameSure

Frame-accurate video review and annotation. Draw bounding boxes on video and
**prove** that each box is saved on exactly the frame the reviewer saw.

Take-home task FS-2 for RSKD Labs (Full-Stack Developer Intern), by Sumithra Rayana.

## Run it

```bash
git clone <this repository> && cd framesure
docker compose up --build
```

| What | Where |
|---|---|
| Website | http://localhost:3000 |
| API (interactive docs at `/docs`) | http://localhost:8000 |
| Health | http://localhost:8000/health |

The first start builds the images, creates the database tables, and loads two
test clips (30000/1001 fps and variable frame rate), one demo traffic clip and
23 saved demo boxes. No `.env` file and no manual step is needed. Ports can be
changed in `.env` (see `.env.example`).

## Use it

Open a clip from the library, drag on the picture to draw a box, pick a label
with `1`–`9`. Changes save automatically. Press `?` for all shortcuts
(`A`/`D` step a frame, `Space` plays, `G` jumps to a frame number,
`Ctrl+Z` undoes, `Delete` removes, `R` repeats the previous frame's boxes).
**Export COCO** downloads the annotations.

## Example API calls

```bash
curl -F "file=@sample_data/test_vfr.mp4" http://localhost:8000/videos
# {"id": 4, "frame_count": 249, "frame_rate_mode": "vfr", ...}

curl -X POST http://localhost:8000/videos/4/boxes -H "Content-Type: application/json" \
  -d '{"frame_index": 137, "label": "boat", "x": 120, "y": 80, "width": 200, "height": 90}'
curl "http://localhost:8000/videos/4/boxes?frame=137"
curl -X PATCH http://localhost:8000/videos/4/boxes -H "Content-Type: application/json" \
  -d '{"id": 24, "x": 140, "version": 1}'
curl -X DELETE "http://localhost:8000/videos/4/boxes?box_id=24"
curl -OJ http://localhost:8000/videos/4/export          # COCO file
```

The required paths (`POST /videos`, `GET|POST|PATCH|DELETE /videos/{id}/boxes`,
`GET /videos/{id}/export`, `GET /health`) are unchanged. Full contract:
[docs/API_REFERENCE.md](docs/API_REFERENCE.md).

## Results

20 seeded random jumps per clip (seed 2026; frames 0 and last are always
included). A jump is counted correct only if **all** checks agree with the
requested frame.

**Through the real UI in a browser** (`scripts/verify_browser_accuracy.py`):
type the frame number, read the UI counter, read the number on the picture
that was painted, draw a box with the mouse, ask the API which frame the box
was stored on.

| Clip | Jumps tested | Correct frame | Off by one | Off by more |
|---|---:|---:|---:|---:|
| 30000/1001 fps | 20 | 20 | 0 | 0 |
| Variable frame rate | 20 | 20 | 0 | 0 |

The API-level run (`scripts/verify_frame_accuracy.py`: index header, SHA-256
of the image, number on the picture) gives the same table: 20/20 and 20/20, no
misses. Every individual jump is listed in [`reports/`](reports/).

**The obvious approach, measured the same way** (Seek Lab page: a plain
`<video>` element, same 20 jumps, Chrome 159):

| Method | 30000/1001 fps | Variable frame rate |
|---|---:|---:|
| `currentTime = n / fps` | 17 / 20 (3 off by one) | 2 / 20 (3 off by one, 15 off by more) |
| `currentTime = exact timestamp of frame n` | 17 / 20 (3 off by one) | 14 / 20 (6 off by one) |
| `currentTime = middle of frame n` | 20 / 20 | 20 / 20 |
| FrameSure: frame image requested by index | 20 / 20 | 20 / 20 |

Measured on: Intel Xeon 2.30 GHz, 2 logical CPUs, 7.8 GB RAM, Linux 6.18,
ffmpeg 6.1.1, headless Chrome 159 (a cloud build machine, CPU only).
Reproduce on your machine:

```bash
docker compose exec api python /srv/scripts/verify_frame_accuracy.py      # API level, no host setup
pip install -r scripts/requirements-e2e.txt && python -m playwright install chromium
python scripts/verify_browser_accuracy.py                                 # real browser
```

## One decision and what it cost

**Frames are extracted once on the server and addressed by index; the browser
never seeks a video.** On upload, one ffmpeg pass decodes every frame to a JPEG
and, in the same pass, logs each frame's real timestamp. The player asks for
"frame 137", the server answers with that image plus its index and SHA-256,
and the box is saved against `(video_id, frame_index)` with that checksum.
Which frame is on screen is therefore a fact the code holds, not a guess from
`currentTime`.

Cost: disk and ingest time. Extracted frames take 2.2–6.6× the size of the
source clip (14 MB for the 2.1 MB test clip), upload blocks until extraction
finishes (about 1 s per 450 small frames here), frames are JPEG (lossy), and
there is no audio or smooth 60 fps playback. That is fine for clips under a
minute; for hour-long video it is not, and
[docs/SCALING_ANSWERS.md](docs/SCALING_ANSWERS.md) says what I would change.

A case where the first version was wrong: frame images were first served with
a one-year `immutable` cache header. After a database reset, ids start again
at 1, so the browser could show an old cached picture under the right frame
number. The server-side checksum guard would have rejected the save, but the
reviewer would still have looked at the wrong picture. Frames are now
`no-store` and there is a test for it. More in
[docs/VIDEO_FRAME_ACCURACY.md](docs/VIDEO_FRAME_ACCURACY.md).

## What still fails

- Upload is synchronous: no percentage during frame extraction, and clips are
  limited to 180 s / 6000 frames.
- No accounts, so no "who drew this" and no audit trail.
- Two reviewers: moving the same box is detected (409, reload); two people
  *adding* a box for the same object produces a duplicate.
- Undo history is per frame and is cleared when you leave the frame.
- Measured in Chrome only. Firefox and Safari are untested.
- Full list, including what was not verified: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

## Tests

```bash
docker compose exec api python -m pytest -q        # 61 backend tests on real PostgreSQL
cd frontend && npm ci && npm test                  # 57 frontend tests
python scripts/e2e_workflow.py                     # upload -> annotate -> reload -> export, in a browser
```

The export test the task asks for is
`backend/tests/test_export.py::test_exported_boxes_equal_saved_boxes`.

## Where things are

```
backend/app/video_processing/   ffprobe, frame extraction, burned-in number reader
backend/app/services/           ingest, boxes, COCO export, accuracy check
backend/app/api/                HTTP endpoints          backend/alembic/   migration
frontend/src/features/workspace player, box tool, undo/redo, saving
frontend/src/utils/geometry.ts  the only screen <-> image coordinate code
scripts/generate_test_videos.py makes both test clips (ffmpeg + ffprobe check)
scripts/verify_*.py             the accuracy proof      reports/   its measured output
docs/                           architecture, API, database, scaling answers, limitations
```

## Data and credits

Test clips are generated by the committed script. The demo clip is
`car-detection.mp4` from Intel IoT DevKit sample-videos, CC BY 4.0
([sample_data/ATTRIBUTION.md](sample_data/ATTRIBUTION.md)).
AI tools were used heavily; what they wrote and how it was checked is in
[docs/AI_USAGE.md](docs/AI_USAGE.md).
