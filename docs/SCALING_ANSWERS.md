# Scaling questions

Each answer is under 200 words. "Measured" means measured on this build
(2 vCPU, 7.8 GB RAM, PostgreSQL 16, ffmpeg 6.1.1); everything else is an
assumption and is marked as one. None of the proposed changes exist in the
current build.

## 1. Five thousand videos

**Assumption:** 1080p30 H.264 at 4 Mbit/s = 1.8 GB per hour.
Source video: 5,000 × 1.8 GB = **9 TB** (18 TB with one replica).
Boxes: measured 151 bytes per box including indexes; even 100 million boxes are 15 GB. Video dominates.

**My current design does not scale here.** I extract every frame as JPEG: measured 2.2–6.6× the source size on small clips. At an assumed 200 KB per 1080p frame, one hour is 108,000 × 200 KB = 21.6 GB, so 108 TB in total. Too much.

**At scale:** keep the source, transcode once to a proxy with a keyframe every second, and store per frame `(pts, byte offset of its keyframe)`, about 16 bytes × 108,000 = 1.7 MB per video.
Jump to minute 43: frame index → keyframe offset from the index → HTTP Range read of one GOP (4 Mbit/s × 1 s = 0.5 MB) → decode at most 30 frames → return that exact frame, and cache the GOP's frames. Measured: seeking and decoding one frame with the ffmpeg CLI takes 0.08–0.18 s including process start.

**Cost:** one transcode per video and CPU per cold jump, instead of disk.

## 2. Two people, one video

**Today:** every box has a `version`. Both reviewers load version 1. A saves first: the server locks the row, sees 1 = 1, stores A's position, version becomes 2. B saves with version 1: the server answers 409, B's screen reloads that frame and shows A's box with "changed by someone else". Stored: one row, A's coordinates. B's move is lost, but visibly, never silently. B sees A's change only on reload or conflict; there is no live push.

**Locking the video:** no conflicts, simple. But 30 reviewers block each other even on different frames, and a closed laptop leaves a stale lock that needs timeouts and an admin override.

**Conflict check on save:** nobody waits; conflicts are rare because two people seldom touch the same box. Cost: the loser redoes one edit, and the UI needs a conflict path.

**Choice:** conflict check per box (already built), plus two additions: assign frame ranges to reviewers so overlaps are prevented rather than detected, and push changes over WebSocket.

**Known gap:** creates have no version. Two reviewers can both add a box for the same object; that needs a duplicate warning (IoU above 0.9, same label).

## 3. Ten million boxes

**Storage (measured):** 540,000 boxes take 56 MB table + 21 MB index = 78 MB, 151 bytes per box. Ten million: about 1.5 GB. One PostgreSQL server is enough; I would partition by video hash only past roughly 100 GB, for vacuum and backup.

**Loading only what the screen needs (measured at 540,000 rows):** the index `(video_id, frame_index)` returns one frame's boxes in 0.04 ms and a 120-frame range (600 boxes) in 0.17 ms. The UI already loads 120-frame chunks, never a whole video. What breaks first: export builds the whole JSON in memory (must stream), and the timeline's per-frame counts are a `GROUP BY` over the video (should become a maintained summary).

**Not drawing every box by hand:**
1. Keyframes + interpolation: draw every 10th–30th frame, interpolate between; store a track (id + keyframes) and mark generated boxes as interpolated.
2. A CPU tracker proposes the next frames; the reviewer corrects.
3. Model pre-labels; the reviewer accepts or fixes.

Today there is only copy/paste and "repeat previous frame" (`R`).

**Cost:** tracks complicate schema and export, and interpolated boxes are only as good as the motion is linear; they need review status before training.

## 4. Trusting the labels

**Measure:**
- *Gold frames.* Mix frames with known answers into each reviewer's queue (the same idea as my test clips: ground truth is known in advance). Score per reviewer: a box matches if IoU ≥ 0.5 and the label is equal; report precision and recall.
- *Overlap.* Give 5–10% of frames to two reviewers; measure agreement (mean IoU, missed and extra boxes).
- *Automatic checks.* Today: inside the frame, at least 1 px. Add: near-duplicates (IoU > 0.9), boxes smaller than 4 px or covering the frame, box count jumping between neighbouring frames, frames-per-minute outliers.

**Find weak work:** rank reviewers by gold score and overlap agreement; audit a random sample sized by risk (new reviewer or low score → larger sample).

**Keep bad labels out:** this needs things the build lacks: accounts, `created_by` on each box, and a status `draft → submitted → approved / rejected`. Export only approved boxes, and write the reviewer mix and audit rate into the export's `info`.

**Cost:** about 10–15% extra labelling for gold and overlap, plus an auditor role. Without accounts none of this is possible, so accounts come first.

## 5. Air-gapped annotation room

**Bring video in:** removable media through one import station. Scan, then verify a SHA-256 manifest written outside; log media serial, operator, time and hashes. Ingest is the same ffprobe/ffmpeg pipeline, which already rejects non-video files.

**Take only labels out:** the COCO export has no pixels: file names, frame index, PTS, SHA-256 and boxes. A second person approves; the file is signed, its hash logged, and oversized exports are flagged (a "label file" with megabytes per frame is not labels).

**Who saw what:** needs accounts (none today) and an append-only audit table: opened video, viewed frame range, created/changed/deleted box, exported. Copy it to write-once storage.

**Updates:** build images outside, `docker save` to a tar with signature and package list, carry in, verify, `docker load`. Migrations already run at container start.

**What fails unplugged today:** `docker compose up --build`. The build pulls base images from Docker Hub and packages from Ubuntu, PyPI and npm. With images already present, `docker compose up` needs no network: fonts and scripts are bundled, and the app makes no outside request. The browser tests ran on a machine whose network blocks everything except package registries.

**Cost:** slow updates, and a release process with two people.
