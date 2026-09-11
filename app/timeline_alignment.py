"""Align a validated beat timeline to the usable range of a video timeline."""

from dataclasses import dataclass
import math

try:
    from .beat_timeline import Beat, BeatTimeline
except ImportError:  # pragma: no cover
    from beat_timeline import Beat, BeatTimeline

try:
    from .video_timeline import VideoTimeline
except ImportError:  # pragma: no cover
    from video_timeline import VideoTimeline


@dataclass
class AlignedBeat:
    """A beat kept within the usable video range."""

    index: int
    timestamp: float


@dataclass
class BeatVideoAlignment:
    """The beat timeline filtered to the valid window of the video timeline."""

    video_file: str
    video_duration_seconds: float
    total_input_beats: int
    usable_beats: list[AlignedBeat]
    excluded_beat_count: int


def align_beats_to_video(
    beat_timeline: BeatTimeline,
    video_timeline: VideoTimeline,
) -> BeatVideoAlignment:
    """Keep only beats that fall inside the video's timeline window."""
    if beat_timeline is None:
        raise ValueError("Missing beat timeline.")
    if video_timeline is None:
        raise ValueError("Missing video timeline.")

    if not beat_timeline.beats:
        raise ValueError("Beat timeline is empty.")

    if video_timeline.duration_seconds is None:
        raise ValueError("Video timeline is missing a duration.")
    if not math.isfinite(video_timeline.duration_seconds):
        raise ValueError("Video duration must be finite.")
    if video_timeline.duration_seconds <= 0:
        raise ValueError("Video duration must be greater than zero.")

    if video_timeline.start_seconds != 0.0:
        raise ValueError("Video timeline start must be 0.0.")
    if video_timeline.end_seconds != video_timeline.duration_seconds:
        raise ValueError("Video timeline end must match duration.")

    _validate_beat_list(beat_timeline.beats)

    usable_beats: list[AlignedBeat] = []
    excluded_count = 0

    for beat in beat_timeline.beats:
        if beat.timestamp < 0.0:
            raise ValueError(f"Beat timestamp cannot be negative: {beat.timestamp}")
        if not math.isfinite(beat.timestamp):
            raise ValueError(f"Beat timestamp must be finite: {beat.timestamp}")

        if 0.0 <= beat.timestamp <= video_timeline.end_seconds:
            usable_beats.append(AlignedBeat(index=beat.index, timestamp=beat.timestamp))
        else:
            excluded_count += 1

    return BeatVideoAlignment(
        video_file=video_timeline.video_file,
        video_duration_seconds=video_timeline.duration_seconds,
        total_input_beats=len(beat_timeline.beats),
        usable_beats=usable_beats,
        excluded_beat_count=excluded_count,
    )


def _validate_beat_list(beats: list[Beat]) -> None:
    """Reject malformed beat data before alignment starts."""
    if not beats:
        raise ValueError("Beat list cannot be empty.")

    for beat in beats:
        if beat is None:
            raise ValueError("Beat entry cannot be None.")
        if beat.timestamp < 0.0:
            raise ValueError(f"Beat timestamp cannot be negative: {beat.timestamp}")
        if not math.isfinite(beat.timestamp):
            raise ValueError(f"Beat timestamp must be finite: {beat.timestamp}")

    if any(earlier.timestamp > later.timestamp for earlier, later in zip(beats, beats[1:])):
        raise ValueError("Beat timestamps must remain ordered.")
