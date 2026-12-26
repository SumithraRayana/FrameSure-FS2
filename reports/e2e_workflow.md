# End-to-end workflow check

Generated 2026-12-24T06:27:45+00:00 by `scripts/e2e_workflow.py` in headless Chromium 159.0.8154.112.

| # | Step | Result | Detail |
|---:|---|---|---|
| 1 | Library lists both test clips and the demo clip with saved boxes | PASS | demo: 377 frames, 17 boxes, test_cfr: 450 frames, 3 boxes, test_vfr: 249 frames, 3 boxes |
| 2 | Uploading a .txt file shows a clear error | PASS | "notes.txt" is not a supported video. Use one of: .mp4, .mov, .m4v, .mkv, .webm, .avi. |
| 3 | Uploading garbage named .mp4 shows the server's error | PASS | The file could not be read as a video (it may be corrupted or not a video at all). |
| 4 | Upload opens the workspace with the right frame count | PASS | video 4, 249 frames, vfr |
| 5 | A drawn box is saved on the displayed frame with the chosen label | PASS | frame 137, label ship, coordinate error 0.00 px |
| 6 | After reload the box is still there and tracks the picture at three window sizes | PASS | worst edge offset 0.88 screen px (includes half the outline width) |
| 7 | Move, undo (Ctrl+Z) and redo (Ctrl+Shift+Z) are all persisted | PASS | x: 200.0 -> 246.72 -> 200.0 -> 246.72 |
| 8 | Keyboard: D / A step one frame; play by click, pause by Space | PASS | stepped 137->138->137, played to 142 and stayed there |
| 9 | The downloaded COCO file equals the saved boxes | PASS | test_vfr_coco.json: 1 annotation(s), bbox [246.72, 143.36, 160.0, 90.0] on frame 137 |
| 10 | Delete key removes the selected box from the database | PASS |  |
| 11 | Deleting the uploaded video removes it | PASS | GET /videos/4 -> 404 |
| 12 | No uncaught JavaScript errors during the run | PASS |  |
