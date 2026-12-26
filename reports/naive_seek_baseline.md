# Baseline: time-based seeking with a `<video>` element

Generated 2026-12-24T06:25:53+00:00 by `scripts/verify_browser_accuracy.py` in chromium 159.0.8154.112 (headless), Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/159.0.0.0 Safari/537.36.

Same 20 seeded jumps per clip. After each seek the displayed video frame is captured and the number drawn on it is read. The last row is FrameSure's own path (frame image requested by index).

## 30000/1001 fps

| Method | Formula | Correct frame | Off by one | Off by more |
|---|---|---:|---:|---:|
| `<video>` index_over_fps | `currentTime = n / average_fps` | 17 / 20 | 3 | 0 |
| `<video>` exact_pts | `currentTime = pts[n] × time_base` | 17 / 20 | 3 | 0 |
| `<video>` mid_frame | `currentTime = (t[n] + t[n+1]) / 2` | 20 / 20 | 0 | 0 |
| FrameSure indexed frame | `GET /videos/{id}/frames/n/image` | 20 / 20 | 0 | 0 |

| Requested | index_over_fps | exact_pts | mid_frame | indexed |
|---:|---:|---:|---:|---:|
| 53 | 53 | 53 | 53 | 53 |
| 332 | 332 | 332 | 332 | 332 |
| 319 | 318 | 318 | 319 | 319 |
| 164 | 164 | 164 | 164 | 164 |
| 308 | 308 | 308 | 308 | 308 |
| 61 | 60 | 60 | 61 | 61 |
| 263 | 263 | 263 | 263 | 263 |
| 432 | 432 | 432 | 432 | 432 |
| 398 | 398 | 398 | 398 | 398 |
| 281 | 281 | 281 | 281 | 281 |
| 285 | 285 | 285 | 285 | 285 |
| 258 | 258 | 258 | 258 | 258 |
| 216 | 216 | 216 | 216 | 216 |
| 449 | 449 | 449 | 449 | 449 |
| 115 | 114 | 114 | 115 | 115 |
| 0 | 0 | 0 | 0 | 0 |
| 441 | 441 | 441 | 441 | 441 |
| 402 | 402 | 402 | 402 | 402 |
| 375 | 375 | 375 | 375 | 375 |
| 294 | 294 | 294 | 294 | 294 |

## Variable frame rate

| Method | Formula | Correct frame | Off by one | Off by more |
|---|---|---:|---:|---:|
| `<video>` index_over_fps | `currentTime = n / average_fps` | 2 / 20 | 3 | 15 |
| `<video>` exact_pts | `currentTime = pts[n] × time_base` | 14 / 20 | 6 | 0 |
| `<video>` mid_frame | `currentTime = (t[n] + t[n+1]) / 2` | 20 / 20 | 0 | 0 |
| FrameSure indexed frame | `GET /videos/{id}/frames/n/image` | 20 / 20 | 0 | 0 |

| Requested | index_over_fps | exact_pts | mid_frame | indexed |
|---:|---:|---:|---:|---:|
| 221 | 229 | 221 | 221 | 221 |
| 132 | 148 | 131 | 132 | 132 |
| 58 | 59 | 58 | 58 | 58 |
| 82 | 84 | 82 | 82 | 82 |
| 227 | 233 | 226 | 227 | 227 |
| 31 | 33 | 31 | 31 | 31 |
| 244 | 243 | 243 | 244 | 244 |
| 201 | 216 | 201 | 201 | 201 |
| 141 | 161 | 140 | 141 | 141 |
| 108 | 117 | 107 | 108 | 108 |
| 230 | 235 | 230 | 230 | 230 |
| 129 | 146 | 129 | 129 | 129 |
| 154 | 177 | 154 | 154 | 154 |
| 248 | 247 | 248 | 248 | 248 |
| 27 | 27 | 26 | 27 | 27 |
| 0 | 0 | 0 | 0 | 0 |
| 166 | 193 | 166 | 166 | 166 |
| 160 | 185 | 160 | 160 | 160 |
| 147 | 168 | 147 | 147 | 147 |
| 143 | 163 | 143 | 143 | 143 |
