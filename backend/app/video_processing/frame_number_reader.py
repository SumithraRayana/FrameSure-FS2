"""Read the frame number that is burned into the test clips' pictures.

This is NOT general OCR. The test clips draw four digits at fixed pixel
positions in a known font (see scripts/generate_test_videos.py). For each
digit cell we compare the pixels with ten reference digits rendered by the
same ffmpeg filter and pick the best match (normalised cross-correlation).

It works on the extracted JPEG frames and on browser screenshots of them
(the image is first resized back to the clip's native size).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

SEARCH_MARGIN_PX = 3      # tolerate small misalignment (screenshots are resampled)
MIN_MATCH_SCORE = 0.55    # below this a cell is "unreadable" instead of a guess


@dataclass(frozen=True)
class NumberReading:
    number: int | None           # None when any digit is unreadable
    min_score: float             # weakest digit match, 1.0 = perfect
    digits: str                  # e.g. "0137" or "01?7"


class FrameNumberReader:
    def __init__(self, sample_data_dir: Path):
        layout = json.loads((sample_data_dir / "burn_in_layout.json").read_text())
        self.digit_count: int = layout["digit_count"]
        self.cell_width: int = layout["cell_width"]
        self.cell_height: int = layout["cell_height"]
        self.first_cell_x: int = layout["first_cell_x"]
        self.cell_y: int = layout["cell_y"]
        self.frame_size: tuple[int, int] = (layout["frame_width"], layout["frame_height"])
        strip = cv2.imread(str(sample_data_dir / layout["templates_file"]), cv2.IMREAD_GRAYSCALE)
        if strip is None:
            raise FileNotFoundError("digit_templates.png is missing; run generate_test_videos.py")
        self.templates = [strip[:, d * self.cell_width:(d + 1) * self.cell_width] for d in range(10)]

    def read_file(self, path: Path) -> NumberReading:
        return self.read_bytes(path.read_bytes())

    def read_bytes(self, data: bytes) -> NumberReading:
        image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        if image is None:
            return NumberReading(None, 0.0, "?" * self.digit_count)
        return self.read_image(image)

    def read_image(self, gray: np.ndarray) -> NumberReading:
        width, height = self.frame_size
        if (gray.shape[1], gray.shape[0]) != (width, height):
            gray = cv2.resize(gray, (width, height), interpolation=cv2.INTER_AREA)
        digits, scores = [], []
        for position in range(self.digit_count):
            x0 = self.first_cell_x + position * self.cell_width - SEARCH_MARGIN_PX
            y0 = max(self.cell_y - SEARCH_MARGIN_PX, 0)
            window = gray[y0:self.cell_y + self.cell_height + SEARCH_MARGIN_PX,
                          x0:x0 + self.cell_width + 2 * SEARCH_MARGIN_PX]
            cell_scores = [float(cv2.matchTemplate(window, template, cv2.TM_CCOEFF_NORMED).max())
                           for template in self.templates]
            best = int(np.argmax(cell_scores))
            scores.append(cell_scores[best])
            digits.append(str(best) if cell_scores[best] >= MIN_MATCH_SCORE else "?")
        text = "".join(digits)
        return NumberReading(int(text) if "?" not in text else None, min(scores), text)
