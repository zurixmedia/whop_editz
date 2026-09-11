"""Create a simple edit plan from validated beat and video timelines."""

from dataclasses import dataclass
import math

try:
    from .beat_timeline import BeatTimeline
except ImportError:  # pragma: no cover
    from beat_timeline import BeatTimeline

try:
    from .timeline_alignment import BeatVideoAlignment
except ImportError:  # pragma: no cover
    from timeline_alignment import BeatVideoAlignment

try:
    from .video_timeline import VideoTimeline
except ImportError:  # pragma: no cover
    from video_timeline import VideoTimeline


@dataclass
class EditSegment:
    """One planned time span for a beat-based edit."""

    index: int
    start_seconds: float
    end_seconds: float
    duration_seconds: float


@dataclass
class EditPlan:
    """A simple time-based edit plan produced from a beat timeline and video timeline."""

    video_file: str
    duration_seconds: float
    segments: list[EditSegment]


def build_edit_plan(
    beat_timeline: BeatTimeline,
    video_timeline: VideoTimeline,
    alignment: BeatVideoAlignment,
) -> EditPlan:
    """Build a simple planning layer from aligned beats and usable video duration."""
    if beat_timeline is None:
        raise ValueError("Missing beat timeline.")
    if video_timeline is None:
        raise ValueError("Missing video timeline.")
    if alignment is None:
        raise ValueError("Missing beat-to-video alignment.")

    if beat_timeline.duration_seconds is None:
        raise ValueError("Audio duration is missing.")
    if not math.isfinite(beat_timeline.duration_seconds):
        raise ValueError("Audio duration must be finite.")
    if beat_timeline.duration_seconds <= 0:
        raise ValueError("Audio duration must be positive.")

    if video_timeline.duration_seconds is None:
        raise ValueError("Video duration is missing.")
    if not math.isfinite(video_timeline.duration_seconds):
        raise ValueError("Video duration must be finite.")
    if video_timeline.duration_seconds <= 0:
        raise ValueError("Video duration must be positive.")

    if video_timeline.start_seconds != 0.0:
        raise ValueError("Video timeline start must be 0.0.")
    if video_timeline.end_seconds != video_timeline.duration_seconds:
        raise ValueError("Video timeline end must match duration.")

    if alignment.video_file != video_timeline.video_file:
        raise ValueError("Alignment video file does not match the video timeline.")
    if alignment.video_duration_seconds != video_timeline.duration_seconds:
        raise ValueError("Alignment video duration does not match the video timeline.")
    if alignment.total_input_beats != len(beat_timeline.beats):
        raise ValueError("Alignment beat count does not match the beat timeline.")
    if alignment.excluded_beat_count < 0:
        raise ValueError("Alignment excluded beat count cannot be negative.")
    if alignment.total_input_beats != len(alignment.usable_beats) + alignment.excluded_beat_count:
        raise ValueError("Alignment beat counts are inconsistent.")

    if not alignment.usable_beats:
        raise ValueError("No usable aligned beats were found.")

    _validate_alignment(alignment)

    usable_duration = min(beat_timeline.duration_seconds, video_timeline.duration_seconds)
    usable_beats = alignment.usable_beats
    segments: list[EditSegment] = []

    if usable_beats[0].timestamp > 0.0:
        segments.append(
            EditSegment(
                index=0,
                start_seconds=0.0,
                end_seconds=usable_beats[0].timestamp,
                duration_seconds=usable_beats[0].timestamp - 0.0,
            )
        )

    for previous, current in zip(usable_beats, usable_beats[1:]):
        start = previous.timestamp
        end = current.timestamp
        duration = end - start
        if duration <= 0:
            raise ValueError("Zero-length or negative segment detected.")
        if not (0.0 <= start < end <= usable_duration):
            raise ValueError("Segment bounds exceed the usable edit duration.")
        segments.append(
            EditSegment(
                index=len(segments),
                start_seconds=start,
                end_seconds=end,
                duration_seconds=duration,
            )
        )

    final_start = usable_beats[-1].timestamp
    final_end = usable_duration
    final_duration = final_end - final_start
    if final_duration > 0:
        if not (0.0 <= final_start < final_end <= usable_duration):
            raise ValueError("Final segment bounds exceed the usable edit duration.")
        segments.append(
            EditSegment(
                index=len(segments),
                start_seconds=final_start,
                end_seconds=final_end,
                duration_seconds=final_duration,
            )
        )

    if not segments:
        raise ValueError("No valid edit segments could be created.")

    for segment in segments:
        if segment.duration_seconds <= 0:
            raise ValueError("Edit segments must have positive duration.")
        if not (0.0 <= segment.start_seconds < segment.end_seconds <= usable_duration):
            raise ValueError("Edit segment violates the allowed range.")

    return EditPlan(
        video_file=video_timeline.video_file,
        duration_seconds=usable_duration,
        segments=segments,
    )


def _validate_alignment(alignment: BeatVideoAlignment) -> None:
    """Ensure aligned beats are usable, ordered, and finite before planning."""
    if alignment.total_input_beats <= 0:
        raise ValueError("Alignment contains no beats.")

    if not alignment.usable_beats:
        raise ValueError("Alignment contains no usable beats.")

    for beat in alignment.usable_beats:
        if beat.timestamp < 0.0:
            raise ValueError(f"Aligned beat timestamp cannot be negative: {beat.timestamp}")
        if not math.isfinite(beat.timestamp):
            raise ValueError(f"Aligned beat timestamp must be finite: {beat.timestamp}")

    if any(previous.timestamp > current.timestamp for previous, current in zip(alignment.usable_beats, alignment.usable_beats[1:])):
        raise ValueError("Aligned beats must remain ordered.")

    max_timestamp = max(beat.timestamp for beat in alignment.usable_beats)
    if max_timestamp > alignment.video_duration_seconds:
        raise ValueError("Aligned beat exceeds the usable video duration.")
