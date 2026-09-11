"""Represent detected beats as a simple timeline."""

from dataclasses import dataclass

try:
    from .beat_detector import BeatAnalysisResult
except ImportError:
    from beat_detector import BeatAnalysisResult


@dataclass
class Beat:
    """One detected beat and its timestamp in seconds."""

    index: int
    timestamp: float


@dataclass
class BeatTimeline:
    """The ordered beat timeline for one audio file."""

    audio_file: str
    duration_seconds: float | None
    tempo_bpm: float | None
    beats: list[Beat]


def build_beat_timeline(
    beat_analysis: BeatAnalysisResult,
    duration_seconds: float | None = None,
) -> BeatTimeline:
    """Convert a successful beat analysis into a validated timeline."""
    if not beat_analysis.success:
        raise ValueError(beat_analysis.error or "Beat analysis was not successful.")

    if duration_seconds is not None and duration_seconds < 0:
        raise ValueError("Audio duration cannot be negative.")

    if not beat_analysis.beat_times:
        raise ValueError("Beat analysis did not return any beats.")

    _validate_timestamps(beat_analysis.beat_times)

    beats = [
        Beat(index=index, timestamp=timestamp)
        for index, timestamp in enumerate(beat_analysis.beat_times)
    ]
    return BeatTimeline(
        audio_file=beat_analysis.audio_file,
        duration_seconds=duration_seconds,
        tempo_bpm=beat_analysis.tempo_bpm,
        beats=beats,
    )


def get_beat_intervals(timeline: BeatTimeline) -> list[float]:
    """Return intervals between consecutive beats, excluding the final beat."""
    return [
        later.timestamp - earlier.timestamp
        for earlier, later in zip(timeline.beats, timeline.beats[1:])
    ]


def _validate_timestamps(beat_times: list[float]) -> None:
    """Reject negative or unordered timestamps without modifying them."""
    if any(timestamp < 0 for timestamp in beat_times):
        raise ValueError("Beat timestamps cannot be negative.")

    if any(earlier > later for earlier, later in zip(beat_times, beat_times[1:])):
        raise ValueError("Beat timestamps must be chronological.")