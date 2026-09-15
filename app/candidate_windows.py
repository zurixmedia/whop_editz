"""Generate deterministic metadata-only candidate windows for a video timeline."""

from dataclasses import dataclass
import math

try:
    from .video_timeline import VideoTimeline
except ImportError:  # pragma: no cover
    from video_timeline import VideoTimeline


@dataclass
class CandidateClip:
    """A possible video section represented only by its time boundaries."""

    index: int
    start_seconds: float
    end_seconds: float


def generate_candidate_windows(
    video_timeline: VideoTimeline,
    window_duration_seconds: float,
    stride_seconds: float,
) -> list[CandidateClip]:
    """Generate ordered, non-partial candidate windows without touching media."""
    _validate_video_timeline(video_timeline)
    _validate_positive_finite(window_duration_seconds, "window_duration_seconds")
    _validate_positive_finite(stride_seconds, "stride_seconds")

    duration = video_timeline.duration_seconds
    tolerance = max(1e-12, abs(duration) * 1e-12)
    candidates: list[CandidateClip] = []
    start_seconds = video_timeline.start_seconds

    while start_seconds + window_duration_seconds <= duration + tolerance:
        end_seconds = start_seconds + window_duration_seconds
        if end_seconds > duration:
            end_seconds = duration

        if end_seconds <= start_seconds:
            break

        candidates.append(
            CandidateClip(
                index=len(candidates),
                start_seconds=start_seconds,
                end_seconds=end_seconds,
            )
        )
        start_seconds += stride_seconds

    return candidates


def _validate_video_timeline(video_timeline: VideoTimeline) -> None:
    """Validate the timeline fields used to generate candidate windows."""
    if not isinstance(video_timeline, VideoTimeline):
        raise ValueError("video_timeline must be a VideoTimeline.")

    values = (
        ("duration_seconds", video_timeline.duration_seconds),
        ("start_seconds", video_timeline.start_seconds),
        ("end_seconds", video_timeline.end_seconds),
    )
    for name, value in values:
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"Video timeline {name} must be a finite number.")

    if video_timeline.duration_seconds <= 0:
        raise ValueError("Video timeline duration must be greater than zero.")
    if video_timeline.start_seconds != 0.0:
        raise ValueError("Video timeline start must be 0.0.")
    if video_timeline.end_seconds != video_timeline.duration_seconds:
        raise ValueError("Video timeline end must match its duration.")


def _validate_positive_finite(value: float, name: str) -> None:
    """Require a finite positive window-generation value."""
    if not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a finite number greater than zero.")
