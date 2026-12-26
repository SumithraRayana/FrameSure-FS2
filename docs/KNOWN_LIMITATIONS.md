# Known limitations

## Not verified

| Item | Status |
|---|---|
| `docker compose up --build` | **Not executed on the build machine** (it had no access to Docker Hub). `docker compose config` passes; the entrypoint steps were run natively on a fresh PostgreSQL 16 database, first start and restart. Needs one run on a machine with Docker. |
| `frontend/nginx.conf` | Not run. The production bundle was tested behind Vite's preview proxy with the same `/api` rewrite. |
| `.github/workflows/ci.yml` | Written, never run. |
| Browsers | Only headless Chrome 159 was used. Firefox and Safari are untested. |
| Machine | All measurements come from a 2-vCPU Linux cloud machine, not a laptop. |
| Rotated phone video, changing resolution mid-stream, interlaced video | Untested. |

## By design, for this task size

- **Upload is synchronous.** The request returns when all frames are
  extracted. There is upload progress but only an indeterminate bar during
  extraction. Limits: 200 MB, 180 s, 6000 frames.
- **Every frame is stored as a JPEG.** 2.2–6.6× the source size on the
  sample clips; lossy (quality 2). Not viable for hour-long video.
- **No audio, no smooth playback.** Playback is a sequence of images timed by
  real timestamps; at 2× speed on a slow machine frames arrive late rather
  than being skipped.
- **No accounts.** No ownership of boxes, no review status, no audit log.
- **Timeline is by frame index, not by time.** On a VFR clip equal distances
  on the bar are not equal durations.

## Real gaps

- **Concurrent creates are not detected.** Two reviewers adding a box for
  the same object get two boxes. Only updates are version-checked.
- **No live updates.** Another reviewer's change appears on reload or when a
  save conflicts.
- **Undo is per frame** and is cleared when the frame changes; at most 100 steps.
- **Listing boxes without a frame filter** returns at most 5000 rows, without
  saying that more exist.
- **Export builds the whole JSON in memory.**
- **Deleting a seeded clip** brings it back (with its demo boxes) at the next
  restart, because the seed sees that its `kind` is missing.
- **The burned-in number reader** only understands the two generated test
  clips (fixed font, size and position).
- **Zoomed view pans with scrollbars only**; there is no drag-to-pan.
- **Layout needs about 1000 px of width**; there is no phone layout and no
  touch gestures.
- **Label colours** repeat after eight labels.
- **API types are duplicated** by hand in `frontend/src/types.ts`.

## What I would do next

1. Background ingest with a status endpoint and real progress.
2. Decode on demand from a short-GOP proxy instead of storing every frame
   (see scaling answer 1).
3. Tracks with keyframe interpolation (scaling answer 3).
4. Accounts, box ownership, review status, audit log (answers 4 and 5).
5. Run the browser accuracy script in Firefox and WebKit in CI.
