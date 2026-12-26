# Frame accuracy: real browser, through the UI

Generated 2026-12-24T06:25:53+00:00 by `scripts/verify_browser_accuracy.py` (seed 2026).

Browser: chromium 159.0.8154.112 (headless), Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/159.0.0.0 Safari/537.36.

| Clip | Jumps tested | Correct frame | Off by one | Off by more |
|---|---:|---:|---:|---:|
| 30000/1001 fps | 20 | 20 | 0 | 0 |
| Variable frame rate | 20 | 20 | 0 | 0 |

Correct means all of: the UI counter shows the requested frame, the picture painted in the viewer carries that number, a box drawn with the mouse is stored on that frame (and on no neighbour) with the checksum of the shown picture, and its stored coordinates are within 1.0 image pixel of the target.

## 30000/1001 fps

Largest coordinate error across window sizes and zoom levels: **0 image px**. Misses: **0**.

| # | Requested | UI counter | On picture | Box saved on | Coord. error (px) | Window | Zoom steps | Result |
|---:|---:|---:|---:|---:|---:|---|---:|---|
| 1 | 53 | 53 | 53 | 53 | 0.0 | 1440x860 | 0 | correct |
| 2 | 332 | 332 | 332 | 332 | 0.0 | 1100x700 | 0 | correct |
| 3 | 319 | 319 | 319 | 319 | 0.0 | 1680x980 | 2 | correct |
| 4 | 164 | 164 | 164 | 164 | 0.0 | 1280x640 | 0 | correct |
| 5 | 308 | 308 | 308 | 308 | 0.0 | 1440x860 | 0 | correct |
| 6 | 61 | 61 | 61 | 61 | 0.0 | 1100x700 | 2 | correct |
| 7 | 263 | 263 | 263 | 263 | 0.0 | 1680x980 | 0 | correct |
| 8 | 432 | 432 | 432 | 432 | 0.0 | 1280x640 | 0 | correct |
| 9 | 398 | 398 | 398 | 398 | 0.0 | 1440x860 | 2 | correct |
| 10 | 281 | 281 | 281 | 281 | 0.0 | 1100x700 | 0 | correct |
| 11 | 285 | 285 | 285 | 285 | 0.0 | 1680x980 | 0 | correct |
| 12 | 258 | 258 | 258 | 258 | 0.0 | 1280x640 | 2 | correct |
| 13 | 216 | 216 | 216 | 216 | 0.0 | 1440x860 | 0 | correct |
| 14 | 449 | 449 | 449 | 449 | 0.0 | 1100x700 | 0 | correct |
| 15 | 115 | 115 | 115 | 115 | 0.0 | 1680x980 | 2 | correct |
| 16 | 0 | 0 | 0 | 0 | 0.0 | 1280x640 | 0 | correct |
| 17 | 441 | 441 | 441 | 441 | 0.0 | 1440x860 | 0 | correct |
| 18 | 402 | 402 | 402 | 402 | 0.0 | 1100x700 | 2 | correct |
| 19 | 375 | 375 | 375 | 375 | 0.0 | 1680x980 | 0 | correct |
| 20 | 294 | 294 | 294 | 294 | 0.0 | 1280x640 | 0 | correct |

## Variable frame rate

Largest coordinate error across window sizes and zoom levels: **0 image px**. Misses: **0**.

| # | Requested | UI counter | On picture | Box saved on | Coord. error (px) | Window | Zoom steps | Result |
|---:|---:|---:|---:|---:|---:|---|---:|---|
| 1 | 221 | 221 | 221 | 221 | 0.0 | 1440x860 | 0 | correct |
| 2 | 132 | 132 | 132 | 132 | 0.0 | 1100x700 | 0 | correct |
| 3 | 58 | 58 | 58 | 58 | 0.0 | 1680x980 | 2 | correct |
| 4 | 82 | 82 | 82 | 82 | 0.0 | 1280x640 | 0 | correct |
| 5 | 227 | 227 | 227 | 227 | 0.0 | 1440x860 | 0 | correct |
| 6 | 31 | 31 | 31 | 31 | 0.0 | 1100x700 | 2 | correct |
| 7 | 244 | 244 | 244 | 244 | 0.0 | 1680x980 | 0 | correct |
| 8 | 201 | 201 | 201 | 201 | 0.0 | 1280x640 | 0 | correct |
| 9 | 141 | 141 | 141 | 141 | 0.0 | 1440x860 | 2 | correct |
| 10 | 108 | 108 | 108 | 108 | 0.0 | 1100x700 | 0 | correct |
| 11 | 230 | 230 | 230 | 230 | 0.0 | 1680x980 | 0 | correct |
| 12 | 129 | 129 | 129 | 129 | 0.0 | 1280x640 | 2 | correct |
| 13 | 154 | 154 | 154 | 154 | 0.0 | 1440x860 | 0 | correct |
| 14 | 248 | 248 | 248 | 248 | 0.0 | 1100x700 | 0 | correct |
| 15 | 27 | 27 | 27 | 27 | 0.0 | 1680x980 | 2 | correct |
| 16 | 0 | 0 | 0 | 0 | 0.0 | 1280x640 | 0 | correct |
| 17 | 166 | 166 | 166 | 166 | 0.0 | 1440x860 | 0 | correct |
| 18 | 160 | 160 | 160 | 160 | 0.0 | 1100x700 | 2 | correct |
| 19 | 147 | 147 | 147 | 147 | 0.0 | 1680x980 | 0 | correct |
| 20 | 143 | 143 | 143 | 143 | 0.0 | 1280x640 | 0 | correct |
