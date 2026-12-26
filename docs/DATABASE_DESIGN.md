# Database design

PostgreSQL 16. Schema is created by `backend/alembic/versions/0001_initial_schema.py`
from the models in `backend/app/models/`.

```mermaid
erDiagram
    videos ||--o{ frames : "has (ON DELETE CASCADE)"
    frames ||--o{ annotations : "has, via (video_id, frame_index) (ON DELETE CASCADE)"
    categories ||--o{ annotations : "labels (ON DELETE RESTRICT)"

    videos {
        bigint id PK
        varchar original_filename
        varchar filename
        varchar storage_path
        varchar mime_type
        bigint file_size
        varchar kind "upload | test_cfr | test_vfr | demo"
        float duration
        varchar nominal_fps "ffprobe r_frame_rate"
        float average_fps
        varchar time_base "e.g. 1/90000"
        varchar frame_rate_mode "cfr | vfr (measured)"
        float min_frame_gap_ms
        float max_frame_gap_ms
        int width
        int height
        int total_frames
        varchar processing_status "processing | ready | failed"
        text error_message
        timestamptz created_at
    }
    frames {
        bigint id PK
        bigint video_id FK
        int frame_index "0-based; UNIQUE with video_id"
        bigint pts "ticks of time_base"
        float timestamp_seconds
        int width
        int height
        varchar frame_path
        varchar checksum "SHA-256 of the JPEG"
    }
    categories {
        int id PK
        varchar name UK
        timestamptz created_at
    }
    annotations {
        bigint id PK
        bigint video_id FK
        int frame_index FK
        int category_id FK
        float x
        float y
        float width
        float height
        int version
        timestamptz created_at
        timestamptz updated_at
    }
```

## Relationships

- **videos 1 → N frames.** `frames.video_id` references `videos.id` with
  `ON DELETE CASCADE`: deleting a video removes its frame rows.
- **frames 1 → N annotations**, through the **composite** foreign key
  `annotations(video_id, frame_index) → frames(video_id, frame_index)`
  (`fk_annotations_frame`, `ON DELETE CASCADE`). This is the constraint that
  makes drift impossible at the storage level: a box row cannot exist unless
  that exact frame of that exact video exists. It is possible because
  `frames` has `UNIQUE (video_id, frame_index)` (`uq_frames_video_frame`).
- **categories 1 → N annotations.** `ON DELETE RESTRICT`: a label that is in
  use cannot be deleted.

`annotations` has no separate foreign key to `videos`; the composite key to
`frames` already implies it.

## Constraints

| Constraint | Table | Rule |
|---|---|---|
| `uq_frames_video_frame` | frames | one row per (video, frame index) |
| `ck_frames_index_nonnegative` | frames | `frame_index >= 0` |
| `fk_annotations_frame` | annotations | the frame must exist |
| `ck_annotations_origin_nonnegative` | annotations | `x >= 0 AND y >= 0` |
| `ck_annotations_size_positive` | annotations | `width > 0 AND height > 0` |
| `ck_videos_status`, `ck_videos_kind` | videos | value is one of the allowed words |
| unique `name` | categories | no duplicate labels |

"The box fits inside the frame" (`x + width <= frame.width`) needs the
frame's size, so it is checked in `box_service._check_inside_frame`, not by a
CHECK constraint. The API also requires `width, height >= 1` pixel.
`backend/tests/test_boxes.py::test_database_itself_refuses_a_box_on_a_missing_frame`
inserts with raw SQL to show the database rules hold even without the API.

## Indexes

| Index | Columns | Serves |
|---|---|---|
| `ix_annotations_video_frame` | annotations(video_id, frame_index) | boxes of a frame, boxes of a frame range, per-frame counts |
| `uq_frames_video_frame` (unique index) | frames(video_id, frame_index) | frame lookup by index, the manifest in order, the foreign key |
| primary keys | every table | lookup by id (PATCH/DELETE of a box) |

Measured with 540,000 boxes on one video (108,000 frames × 5): boxes of one
frame in 0.04 ms, boxes of a 120-frame range (600 rows) in 0.17 ms, both by
index scan. Table 56 MB + indexes 21 MB = 151 bytes per box.

## Coordinates

Stored as double precision, in **pixels of the extracted frame**, origin at
the top-left corner, `x` to the right, `y` down, `(x, y)` = top-left corner
of the box. This is COCO's `bbox` convention, so export copies the four
numbers. The frontend rounds to 0.01 px before saving.

## Concurrency and transactions

- `version` starts at 1 and is incremented by every update.
  `box_service.update_box` reads the row with `SELECT ... FOR UPDATE`,
  compares the client's version, and returns 409 on mismatch.
- Each service function that writes ends with one `commit()`. A failed
  ingest rolls back and deletes the `videos` row and the files.
- Ingest commits the `videos` row early (status `processing`) so a crash is
  visible; `fail_interrupted_videos` marks such rows `failed` at start.

## What is not in the schema

No users, no reviewer id on a box, no review status, no audit log, no tracks.
They belong to the scaling questions, not to this build.
