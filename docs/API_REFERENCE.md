# API reference

Base URL: `http://localhost:8000` (the website reaches the same API under
`http://localhost:3000/api`). Interactive OpenAPI docs: `/docs`.

Conventions
- Frames are addressed by **zero-based `frame_index`** in presentation order.
- Box coordinates are **image pixels**: `(x, y)` is the top-left corner.
- Errors: `{"detail": "<message>", "code": "<machine code>"}`. Validation
  errors (422 from request parsing) have `detail` as a list of
  `{"loc": [...], "msg": "...", "type": "..."}`.

## Required endpoints

### `POST /videos`
Multipart form, field **`file`**. Stores the clip, decodes every frame, and
answers when the clip is ready.

```bash
curl -F "file=@sample_data/test_vfr.mp4" http://localhost:8000/videos
```
`201`:
```json
{"id": 4, "original_filename": "test_vfr.mp4", "mime_type": "video/mp4", "file_size": 1474607,
 "kind": "upload", "duration": 14.97, "nominal_fps": "120/1", "average_fps": 16.65,
 "time_base": "1/90000", "frame_rate_mode": "vfr", "min_frame_gap_ms": 33.37, "max_frame_gap_ms": 200.0,
 "width": 640, "height": 360, "frame_count": 249, "processing_status": "ready",
 "error_message": null, "created_at": "2026-12-24T05:36:55Z"}
```
Errors: `415` extension or content type is not a video (allowed: .mp4 .mov
.m4v .mkv .webm .avi); `413` larger than `MAX_UPLOAD_MB` (200) or longer than
180 s; `422` empty, corrupted, no video stream, undecodable, or more than
6000 frames.

### `GET /videos/{id}/boxes`
Query (all optional): `frame=<n>` for one frame, or `frame_start=<a>&frame_end=<b>`
(inclusive). With no query: every box of the video (at most 5000 per request).

```bash
curl "http://localhost:8000/videos/4/boxes?frame=137"
```
`200`: list of
```json
{"id": 24, "video_id": 4, "frame_index": 137, "label": "boat", "category_id": 1,
 "x": 120.0, "y": 80.0, "width": 200.0, "height": 90.0, "version": 1,
 "frame_pts": 660210, "frame_timestamp_seconds": 7.335666666666667,
 "frame_checksum": "914cebe7...", "created_at": "...", "updated_at": "..."}
```
Errors: `404` unknown video; `422` `frame` out of range; `409` video not ready.

### `POST /videos/{id}/boxes`
```bash
curl -X POST http://localhost:8000/videos/4/boxes -H "Content-Type: application/json" \
  -d '{"frame_index": 137, "label": "boat", "x": 120, "y": 80, "width": 200, "height": 90}'
```
Body:

| Field | Type | Rule |
|---|---|---|
| `frame_index` (alias `frame`) | int | must be an existing frame of this video |
| `label` | string | 1–50 chars, letters/digits/space/`_`/`-`; stored lower-case; created if new |
| `x`, `y` | number | `>= 0`, finite |
| `width`, `height` | number | `>= 1`, finite; `x + width <= frame width`, `y + height <= frame height` |
| `expected_frame_checksum` | string, optional | SHA-256 the client saw in `X-Frame-Checksum`; mismatch → `409` |

`201`: the saved box (same shape as above), including its `id` and the exact
frame identity (`frame_index`, `frame_pts`, `frame_checksum`).
Errors: `404` unknown video; `422` bad field, frame out of range, box outside
the frame, unknown field; `409` checksum mismatch.

### `PATCH /videos/{id}/boxes`
The body carries the box `id`; every other field is optional.
```bash
curl -X PATCH http://localhost:8000/videos/4/boxes -H "Content-Type: application/json" \
  -d '{"id": 24, "x": 140, "label": "ship", "version": 1}'
```
`200`: the updated box with `version` incremented. The frame of a box cannot
be changed (`frame_index` in the body → `422`).
Errors: `404` box not on this video; `409` `version` is stale; `422` result
would leave the frame.

### `DELETE /videos/{id}/boxes`
`?box_id=<id>` (or a JSON body `{"id": <id>}`).
```bash
curl -X DELETE "http://localhost:8000/videos/4/boxes?box_id=24"
```
`204`. Errors: `404` box not on this video; `422` no id given.

### `GET /videos/{id}/export`
COCO JSON as a download (`Content-Disposition: attachment; filename="<stem>_coco.json"`,
`X-Annotation-Count: <n>`). Query: `include_empty_frames=true` to also list
frames without boxes.

```json
{"info": {"description": "...", "version": "1.0", "year": 2026, "contributor": "FrameSure",
          "date_created": "...", "video": {"id": 4, "frame_count": 249, "frame_rate_mode": "vfr", "...": "..."}},
 "licenses": [],
 "images": [{"id": 1087, "file_name": "test_vfr/frame_000137.jpg", "width": 640, "height": 360,
             "video_id": 4, "frame_index": 137, "pts": 660210, "timestamp_seconds": 7.3357, "sha256": "914c..."}],
 "annotations": [{"id": 24, "image_id": 1087, "category_id": 1, "bbox": [120.0, 80.0, 200.0, 90.0],
                  "area": 18000.0, "iscrowd": 0, "segmentation": []}],
 "categories": [{"id": 1, "name": "boat", "supercategory": "object"}]}
```

### `GET /health`
`200 {"status": "ok", "api": "ok", "database": "ok"}` or
`503 {"status": "unavailable", "api": "ok", "database": "unreachable"}`.

## Additional endpoints

| Method and path | Purpose |
|---|---|
| `GET /videos` | all videos, each with `box_count` |
| `GET /videos/{id}` | one video's metadata |
| `DELETE /videos/{id}` | delete video, frames, boxes and files (`204`) |
| `GET /videos/{id}/file` | the original uploaded file (used by the Seek Lab) |
| `GET /videos/{id}/frames` | manifest: `{frame_count, time_base, pts: [...], timestamps: [...]}` |
| `GET /videos/{id}/frames/{n}` | one frame's metadata: index, pts, seconds, size, checksum |
| `GET /videos/{id}/frames/{n}/image` | the JPEG; headers `X-Frame-Index`, `X-Frame-Pts`, `X-Frame-Timestamp`, `X-Frame-Checksum`; `Cache-Control: no-store` |
| `GET /videos/{id}/boxes/summary` | `[{frame_index, count}]` for frames that have boxes |
| `GET /categories`, `POST /categories {"name": "..."}` | list / add labels |
| `POST /videos/{id}/accuracy-check?jumps=20&seed=2026` | run random jumps on the server and return every result |
| `POST /diagnostics/read-frame-number` | multipart `image`: read the burned-in number of a test-clip picture |

## Status codes used

`200` ok · `201` created · `204` deleted · `404` not found · `409` conflict
(stale version, frame checksum mismatch, video not ready, database
constraint) · `413` too large / too long · `415` not a video type ·
`422` invalid input · `503` database unreachable.
