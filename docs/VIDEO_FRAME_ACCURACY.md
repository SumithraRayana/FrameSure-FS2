# Frame accuracy: the problem, the design, the proof

## Vocabulary

- **Frame**: one picture of the video.
- **FPS**: frames per second. `30000/1001` ≈ 29.97 is the NTSC rate; it is a
  fraction, so `n / 29.97` is already an approximation.
- **CFR** (constant frame rate): every gap between neighbouring frames is the same.
- **VFR** (variable frame rate): gaps differ. Phones, screen recorders and
  cameras that drop frames produce it.
- **PTS** (presentation timestamp): the integer on each frame that says when
  to show it, counted in ticks of the stream's **time base** (for example
  1/90000 s). `seconds = pts × time_base`.
- **Decode order vs presentation order**: with B-frames, frames are stored
  in a different order than they are shown. Frame *index* in this project
  always means presentation order.

## Why a browser jump lands on the wrong frame

`<video>` exposes `currentTime` (seconds, a float). To show "frame n" you must
turn n into a time. Three things go wrong:

1. **The formula assumes a constant rate.** `t = n / fps` is meaningless on a
   VFR clip: frame 132 of our test clip is at 7.135 s, but `132 / 16.65` is
   7.93 s, which is frame 148.
2. **Boundaries.** Even with the exact timestamp of frame n, the time sits
   exactly on the edge between frame n−1 and n. Floating-point rounding and
   the browser's own rule for "which frame covers this instant" decide the
   result. Measured in Chrome: 3 of 20 jumps on the 30000/1001 clip showed
   frame n−1.
3. **Seeking is not specified per frame.** The HTML standard lets browsers
   choose how precisely to seek; implementations differ.

Measured here (`reports/naive_seek_baseline.md`, Chrome 159, same 20 jumps):

| Method | 30000/1001 fps | Variable frame rate |
|---|---:|---:|
| `currentTime = n / average_fps` | 17/20 | 2/20 |
| `currentTime = pts[n] × time_base` | 17/20 | 14/20 |
| `currentTime = (t[n] + t[n+1]) / 2` | 20/20 | 20/20 |

Seeking to the middle of the frame worked in this browser. It still needs the
real timestamps from the server, and its correctness rests on browser
behaviour that cannot be checked frame by frame at run time. That is why it
was not chosen as the identity mechanism.

## The design

### 1. One ffmpeg pass creates images and manifest together

`backend/app/video_processing/extract.py` runs:

```
ffmpeg -nostdin -hide_banner -loglevel info -nostats -i <video>
       -map 0:v:0 -vf showinfo -fps_mode passthrough
       -frames:v <max+1> -q:v 2 -start_number 0 <dir>/%06d.jpg
```

- `-fps_mode passthrough`: write each decoded frame exactly once. Without
  it, ffmpeg duplicates or drops frames to fake a constant rate. Tried on
  the VFR test clip: 1800 images for 249 real frames (the count check below
  then rejects the video).
- `-vf showinfo`: for each frame entering the encoder, ffmpeg logs
  `n: 137 pts: 660210 ...`. Parsing that log gives `(index, pts)` from the
  same process that writes `000137.jpg`.
- `-start_number 0`: file names are the zero-based index.

Then the code refuses the video unless: number of images = number of log
lines, indexes are exactly 0..N−1, PTS values strictly increase. `timestamp
= pts × time_base` is computed as an exact fraction and converted to float once.

CFR or VFR is **measured**, not read from metadata: if the largest and
smallest PTS gap differ by more than one tick, the clip is VFR.

### 2. The player never converts time to frame

`GET /videos/{id}/frames/{n}/image` returns the JPEG with `X-Frame-Index`,
`X-Frame-Pts`, `X-Frame-Checksum`. `fetchFrame` in
`frontend/src/services/api.ts` throws `FrameIdentityError` if the header is
not the index it asked for, then decodes the bytes to an `ImageBitmap`.
`Viewer.tsx` paints the bitmap in a layout effect, i.e. in the same React
commit that updates the frame counter and the boxes.

`useFramePlayer` keeps `requested` and `displayed` apart. While they differ
the overlay is read-only, and a late answer for an older request is
discarded, so only the latest request can change the screen.

Playback steps through indexes and waits the real gap
`timestamps[i+1] − timestamps[i]` between frames, so a VFR clip plays with
its true rhythm.

### 3. A box carries the identity of the picture it was drawn on

`POST /videos/{id}/boxes` receives `frame_index` and
`expected_frame_checksum` (the checksum of the displayed image). The server
compares it with `frames.checksum` and answers `409 Frame identity mismatch`
if they differ. The row then references `frames(video_id, frame_index)` by
foreign key. The frame of a box cannot be changed by `PATCH`.

## The ground truth

`scripts/generate_test_videos.py` builds both clips (640×360, 15 s, H.264
with B-frames, a keyframe every 48 frames):

| Clip | How | ffprobe evidence (`sample_data/test_clips_ffprobe.json`) |
|---|---|---|
| `test_cfr_30000_1001.mp4` | `testsrc2` at 30000/1001, `-fps_mode cfr` | 450 frames, `r_frame_rate` 30000/1001, one distinct gap (1001 ticks of 1/30000 s) |
| `test_vfr.mp4` | three parts at 24, 30000/1001 and 15 fps joined with `concat`, then frames dropped by an irregular `select`, original timestamps kept | 249 frames, 10 distinct gaps from 33.4 ms to 200 ms |

The frame number is drawn **after** joining and dropping, as four separate
digits at fixed pixel positions, so "the number on the picture" equals "the
position of this frame in the file".

## Reading the number back

`frame_number_reader.py` is template matching, not general OCR: each of the
four digit cells is compared (normalised cross-correlation) with ten
reference digits rendered by the same ffmpeg filter. Below a score of 0.55 a
cell is reported unreadable instead of guessed. On all 699 frames of both
clips the weakest match was 0.997.

## The proof

| Level | Script / test | What is compared per jump |
|---|---|---|
| API | `scripts/verify_frame_accuracy.py`, `tests/test_frame_accuracy.py` | requested index = `X-Frame-Index` = number on the picture; SHA-256 of bytes = stored checksum; PTS = independent ffprobe run |
| Browser, UI | `scripts/verify_browser_accuracy.py` | requested index = UI counter = number on the painted canvas = frame the drawn box was stored on; stored checksum = shown checksum; coordinates within 1 image px |
| Exhaustive | `test_every_single_frame_shows_its_own_number` | all 450 + 249 frames, not a sample |
| Negative control | `test_harness_detects_an_off_by_one_server` | a deliberately shifted server must be reported as 3 misses |

Results (seed 2026): 20/20 and 20/20 at both levels, no misses. Jumps are
chosen by `pick_jumps`: frame 0 and the last frame always, the rest from a
seeded random generator, so the same 20 frames are tested on every machine.
The browser run changes the window size on every jump and zooms on every
third.

## Things that were wrong and how they were found

1. **Stale picture after a database reset.** Frame images were served
   `Cache-Control: immutable`. Ids restart at 1 after `docker compose down -v`,
   so `/videos/4/frames/0/image` could come from the browser cache of an
   older video 4. Found in review; fixed with `no-store` and
   `cache: "no-store"` on the fetch, asserted in
   `test_frame_image_matches_stored_checksum_and_headers`.
2. **NaN returned 500.** A body with `NaN` made FastAPI's default error
   handler crash while echoing the input. Found by
   `test_nan_and_infinity_are_rejected`; fixed with a handler that reports
   only location and message.
3. **Workspace state leaked between videos** (frame number kept when opening
   another clip). Fixed by remounting the workspace per video id.

## What this does not prove

- Only Chrome was measured. The index path does not depend on browser
  seeking, but the UI run should be repeated in Firefox and Safari.
- The frame is the JPEG ffmpeg produced, not the pixels a `<video>` element
  would show; colour conversion and JPEG compression make them slightly
  different pictures of the same frame.
- The reader works only on these two clips' layout.
