"""Represent the usable time range of a video inspection result."""

from dataclasses import dataclass
import math

try:
    from .video_inspector import VideoInspectionResult
except ImportError:  # pragma: no cover
    from video_inspector import VideoInspectionResult


@dataclass
class VideoTimeline:
    """The simple usable time range for one video file."""

    video_file: str
    duration_seconds: float
    start_seconds: float
    end_seconds: float


def build_video_timeline(inspection: VideoInspectionResult) -> VideoTimeline:
    """Build a simple timeline from an already successful video inspection result."""
    if not inspection.success:
        raise ValueError(inspection.error or "Video inspection was not successful.")

    if inspection.metadata is None:
        raise ValueError("Video inspection result did not include metadata.")

    duration = inspection.metadata.duration_seconds
    if duration is None:
        raise ValueError("Video metadata is missing a duration.")
    if not math.isfinite(duration):
        raise ValueError("Video duration must be a finite number.")
    if duration <= 0:
        raise ValueError("Video duration must be greater than zero.")

    start_seconds = 0.0
    end_seconds = duration

    if start_seconds != 0.0:
        raise ValueError("Video timeline start must be 0.0.")
    if end_seconds != duration:
        raise ValueError("Video timeline end must match the inspected duration.")

    return VideoTimeline(
        video_file=inspection.metadata.filename,
        duration_seconds=duration,
        start_seconds=start_seconds,
        end_seconds=end_seconds,
    )
