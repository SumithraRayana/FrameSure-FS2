"""`categories` and `annotations` tables.

An Annotation is one bounding box. It belongs to exactly one frame of one
video through the composite foreign key (video_id, frame_index) ->
frames(video_id, frame_index). PostgreSQL therefore refuses a box on a frame
that does not exist: the box cannot "drift" to a wrong or missing frame.

Coordinates are stored in IMAGE PIXELS of the extracted frame, origin at the
top-left corner, exactly the convention COCO uses.
"""
from datetime import datetime

from sqlalchemy import (BigInteger, CheckConstraint, DateTime, Float, ForeignKey,
                        ForeignKeyConstraint, Index, Integer, String, func)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.video import Frame


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Annotation(Base):
    __tablename__ = "annotations"
    __table_args__ = (
        ForeignKeyConstraint(["video_id", "frame_index"],
                             ["frames.video_id", "frames.frame_index"],
                             ondelete="CASCADE", name="fk_annotations_frame"),
        CheckConstraint("x >= 0 AND y >= 0", name="ck_annotations_origin_nonnegative"),
        CheckConstraint("width > 0 AND height > 0", name="ck_annotations_size_positive"),
        # "Give me the boxes of video V on frame N" is the hottest query.
        Index("ix_annotations_video_frame", "video_id", "frame_index"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    video_id: Mapped[int] = mapped_column(BigInteger)
    frame_index: Mapped[int] = mapped_column(Integer)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"))
    x: Mapped[float] = mapped_column(Float)
    y: Mapped[float] = mapped_column(Float)
    width: Mapped[float] = mapped_column(Float)
    height: Mapped[float] = mapped_column(Float)
    # Incremented on every update; lets a client detect "someone else changed this box".
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                 onupdate=func.now())

    category: Mapped[Category] = relationship(lazy="joined")
    frame: Mapped[Frame] = relationship(lazy="joined", viewonly=True)
