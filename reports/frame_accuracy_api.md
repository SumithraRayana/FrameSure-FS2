# Frame accuracy: API level

Generated 2026-12-24T06:25:52+00:00 by `scripts/verify_frame_accuracy.py` (seed 2026).

Machine: Intel(R) Xeon(R) Processor @ 2.30GHz (2 logical CPUs, 7.8 GB RAM), Linux-6.18.44-fc-v5705-x86_64-with-glibc2.39, ffmpeg version 6.1.1-3ubuntu5 Copyright (c) 2000-2023 the FFmpeg developers.

| Clip | Jumps tested | Correct frame | Off by one | Off by more |
|---|---:|---:|---:|---:|
| 30000/1001 fps | 20 | 20 | 0 | 0 |
| Variable frame rate | 20 | 20 | 0 | 0 |

A jump counts as correct only if the server-reported index, the SHA-256 of the returned image and the number read from the picture all equal the requested index.

## 30000/1001 fps (`test_cfr_30000_1001.mp4`, 450 frames, CFR)

- Manifest timestamps equal an independent ffprobe run: **True**
- Misses: **0**

| # | Requested | Returned | On picture | PTS | Time (s) | Checksum | Result |
|---:|---:|---:|---:|---:|---:|---|---|
| 1 | 53 | 53 | 53 | 53053 | 1.768433 | match | correct |
| 2 | 332 | 332 | 332 | 332332 | 11.077733 | match | correct |
| 3 | 319 | 319 | 319 | 319319 | 10.643967 | match | correct |
| 4 | 164 | 164 | 164 | 164164 | 5.472133 | match | correct |
| 5 | 308 | 308 | 308 | 308308 | 10.276933 | match | correct |
| 6 | 61 | 61 | 61 | 61061 | 2.035367 | match | correct |
| 7 | 263 | 263 | 263 | 263263 | 8.775433 | match | correct |
| 8 | 432 | 432 | 432 | 432432 | 14.414400 | match | correct |
| 9 | 398 | 398 | 398 | 398398 | 13.279933 | match | correct |
| 10 | 281 | 281 | 281 | 281281 | 9.376033 | match | correct |
| 11 | 285 | 285 | 285 | 285285 | 9.509500 | match | correct |
| 12 | 258 | 258 | 258 | 258258 | 8.608600 | match | correct |
| 13 | 216 | 216 | 216 | 216216 | 7.207200 | match | correct |
| 14 | 449 | 449 | 449 | 449449 | 14.981633 | match | correct |
| 15 | 115 | 115 | 115 | 115115 | 3.837167 | match | correct |
| 16 | 0 | 0 | 0 | 0 | 0.000000 | match | correct |
| 17 | 441 | 441 | 441 | 441441 | 14.714700 | match | correct |
| 18 | 402 | 402 | 402 | 402402 | 13.413400 | match | correct |
| 19 | 375 | 375 | 375 | 375375 | 12.512500 | match | correct |
| 20 | 294 | 294 | 294 | 294294 | 9.809800 | match | correct |

**Naive baseline (simulated, not a browser measurement)**: `t = n / average_fps, ideal seek shows the last frame with timestamp <= t` on the same 20 jumps: 20 correct, 0 off by one, 0 off by more.

## Variable frame rate (`test_vfr.mp4`, 249 frames, VFR)

- Manifest timestamps equal an independent ffprobe run: **True**
- Misses: **0**

| # | Requested | Returned | On picture | PTS | Time (s) | Checksum | Result |
|---:|---:|---:|---:|---:|---:|---|---|
| 1 | 221 | 221 | 221 | 1128450 | 12.538333 | match | correct |
| 2 | 132 | 132 | 132 | 642192 | 7.135467 | match | correct |
| 3 | 58 | 58 | 58 | 303750 | 3.375000 | match | correct |
| 4 | 82 | 82 | 82 | 427500 | 4.750000 | match | correct |
| 5 | 227 | 227 | 227 | 1176450 | 13.071667 | match | correct |
| 6 | 31 | 31 | 31 | 157500 | 1.750000 | match | correct |
| 7 | 244 | 244 | 244 | 1320450 | 14.671667 | match | correct |
| 8 | 201 | 201 | 201 | 954450 | 10.605000 | match | correct |
| 9 | 141 | 141 | 141 | 678228 | 7.535867 | match | correct |
| 10 | 108 | 108 | 108 | 543093 | 6.034367 | match | correct |
| 11 | 230 | 230 | 230 | 1200450 | 13.338333 | match | correct |
| 12 | 129 | 129 | 129 | 630180 | 7.002000 | match | correct |
| 13 | 154 | 154 | 154 | 735285 | 8.169833 | match | correct |
| 14 | 248 | 248 | 248 | 1344450 | 14.938333 | match | correct |
| 15 | 27 | 27 | 27 | 138750 | 1.541667 | match | correct |
| 16 | 0 | 0 | 0 | 0 | 0.000000 | match | correct |
| 17 | 166 | 166 | 166 | 780330 | 8.670333 | match | correct |
| 18 | 160 | 160 | 160 | 756306 | 8.403400 | match | correct |
| 19 | 147 | 147 | 147 | 702252 | 7.802800 | match | correct |
| 20 | 143 | 143 | 143 | 684234 | 7.602600 | match | correct |

**Naive baseline (simulated, not a browser measurement)**: `t = n / average_fps, ideal seek shows the last frame with timestamp <= t` on the same 20 jumps: 2 correct, 3 off by one, 15 off by more.

| Requested | Naive seek would show | Error (frames) |
|---:|---:|---:|
| 221 | 229 | +8 |
| 132 | 148 | +16 |
| 58 | 59 | +1 |
| 82 | 84 | +2 |
| 227 | 233 | +6 |
| 31 | 33 | +2 |
| 244 | 243 | -1 |
| 201 | 216 | +15 |
| 141 | 161 | +20 |
| 108 | 117 | +9 |
| 230 | 235 | +5 |
| 129 | 146 | +17 |
| 154 | 177 | +23 |
| 248 | 247 | -1 |
| 166 | 193 | +27 |
| 160 | 185 | +25 |
| 147 | 168 | +21 |
| 143 | 163 | +20 |
