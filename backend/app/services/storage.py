"""Filesystem helpers. Every path handed out is checked to be inside DATA_DIR."""
import shutil
from pathlib import Path

from app.core.config import get_settings
from app.core.errors import NotFoundError


def data_dir() -> Path:
    root = get_settings().data_dir.resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def video_dir(video_id: int) -> Path:
    return data_dir() / "videos" / str(video_id)


def resolve_inside_data_dir(relative_path: str) -> Path:
    """Turn a stored relative path into an absolute one, refusing path traversal."""
    root = data_dir()
    path = (root / relative_path).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise NotFoundError("File not found.")
    return path


def remove_video_files(video_id: int) -> None:
    shutil.rmtree(video_dir(video_id), ignore_errors=True)
