"""ORM models. Importing them here registers every table on Base.metadata."""
from app.models.annotation import Annotation, Category
from app.models.video import Frame, Video

__all__ = ["Annotation", "Category", "Frame", "Video"]
