"""Domain errors. Services raise these; main.py turns them into JSON responses.

Keeping HTTP details out of the services means the same service functions can
be called from the seed script and from tests without a web request.
"""


class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ValidationError(AppError):
    status_code = 422
    code = "validation_error"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class UnsupportedMediaError(AppError):
    status_code = 415
    code = "unsupported_media_type"


class PayloadTooLargeError(AppError):
    status_code = 413
    code = "payload_too_large"


class VideoProcessingError(AppError):
    """ffprobe/ffmpeg could not read or decode the file."""
    status_code = 422
    code = "video_processing_failed"
