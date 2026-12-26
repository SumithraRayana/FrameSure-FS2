"""Idempotent demo data: default labels, the three sample clips, a few saved boxes.

Run with `python -m app.seed`. Safe to run on every container start: a clip
that already exists (matched by its `kind`) is skipped, and demo boxes are
only inserted together with a freshly created clip.
"""
import json
import logging

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import Video
from app.schemas.box import BoxCreate
from app.services import box_service, video_service

logger = logging.getLogger("framesure.seed")

DEFAULT_CATEGORIES = ["boat", "ship", "buoy", "person", "vehicle", "other"]
SAMPLE_CLIPS = [
    # (kind, file in sample_data/)
    ("test_cfr", "test_cfr_30000_1001.mp4"),
    ("test_vfr", "test_vfr.mp4"),
    ("demo", "demo_traffic.mp4"),
]
DEMO_ANNOTATIONS_FILE = "demo_annotations.json"


def seed() -> None:
    settings = get_settings()
    sample_dir = settings.sample_data_dir
    annotations_path = sample_dir / DEMO_ANNOTATIONS_FILE
    demo_boxes = json.loads(annotations_path.read_text()) if annotations_path.is_file() else {}

    with SessionLocal() as db:
        for name in DEFAULT_CATEGORIES:
            box_service.get_or_create_category(db, name)
        db.commit()

        for kind, file_name in SAMPLE_CLIPS:
            if db.execute(select(Video.id).where(Video.kind == kind)).first():
                logger.info("Sample clip '%s' already present, skipping", kind)
                continue
            source = sample_dir / file_name
            if not source.is_file():
                logger.warning("Sample clip %s is missing; run scripts/generate_test_videos.py", source)
                continue
            video = video_service.ingest_video(
                db, source, original_filename=file_name, mime_type="video/mp4",
                kind=kind, move_source=False)
            for box in demo_boxes.get(kind, []):
                box_service.create_box(db, video.id, BoxCreate(**box))
            logger.info("Seeded '%s' as video %s with %s demo boxes",
                        kind, video.id, len(demo_boxes.get(kind, [])))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    seed()
