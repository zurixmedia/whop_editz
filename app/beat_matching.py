"""Match detected beats to temporally relevant visual candidate windows."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
import math

try:
    from .beat_timeline import Beat, BeatTimeline
except ImportError:  # pragma: no cover
    from beat_timeline import Beat, BeatTimeline

try:
    from .candidate_scoring import CandidateScore
except ImportError:  # pragma: no cover
    from candidate_scoring import CandidateScore


@dataclass(frozen=True)
class BeatMatch:
    """A beat-to-candidate temporal match produced without changing either input."""

    beat_index: int
    beat_timestamp: float
    candidate_index: int
    candidate_start_seconds: float
    candidate_end_seconds: float
    candidate_score: float
    temporal_distance_seconds: float


def match_beats_to_candidates(
    beat_timeline: BeatTimeline,
    scored_candidates: Iterable[CandidateScore],
    max_distance_seconds: float,
) -> list[BeatMatch]:
    """Return all beat-to-candidate matches within the configured temporal threshold."""
    _validate_max_distance_seconds(max_distance_seconds)
    validated_timeline = _validate_beat_timeline(beat_timeline)
    candidates = _validate_scored_candidates(scored_candidates)

    if not validated_timeline.beats or not candidates:
        return []

    matches: list[BeatMatch] = []
    for beat in validated_timeline.beats:
        for candidate in candidates:
            distance = _temporal_distance_seconds(beat.timestamp, candidate.start_seconds, candidate.end_seconds)
            if distance <= max_distance_seconds:
                matches.append(
                    BeatMatch(
                        beat_index=beat.index,
                        beat_timestamp=beat.timestamp,
                        candidate_index=candidate.candidate_index,
                        candidate_start_seconds=candidate.start_seconds,
                        candidate_end_seconds=candidate.end_seconds,
                        candidate_score=candidate.score,
                        temporal_distance_seconds=distance,
                    )
                )

    matches.sort(
        key=lambda item: (
            item.beat_index,
            item.temporal_distance_seconds,
            -item.candidate_score,
            item.candidate_index,
        )
    )
    return matches


def _validate_max_distance_seconds(max_distance_seconds: float) -> None:
    if (
        not isinstance(max_distance_seconds, (int, float))
        or isinstance(max_distance_seconds, bool)
        or not math.isfinite(max_distance_seconds)
        or max_distance_seconds < 0
    ):
        raise ValueError("max_distance_seconds must be a finite non-negative number.")


def _validate_beat_timeline(beat_timeline: BeatTimeline) -> BeatTimeline:
    if beat_timeline is None:
        raise ValueError("beat_timeline is required.")
    if not isinstance(beat_timeline, BeatTimeline):
        raise ValueError("beat_timeline must be a BeatTimeline.")

    beats = list(beat_timeline.beats)
    seen_indices: set[int] = set()
    for beat in beats:
        if not isinstance(beat, Beat):
            raise ValueError("Beat timeline contains non-Beat entries.")
        if not isinstance(beat.index, int) or isinstance(beat.index, bool):
            raise ValueError(f"Beat index must be an integer: {beat!r}")
        if beat.index < 0:
            raise ValueError(f"Beat index must be non-negative: {beat.index}")
        if beat.index in seen_indices:
            raise ValueError(f"Duplicate beat index: {beat.index}")
        seen_indices.add(beat.index)
        if not isinstance(beat.timestamp, (int, float)) or isinstance(beat.timestamp, bool):
            raise ValueError(f"Beat timestamp must be numeric: {beat.timestamp}")
        if not math.isfinite(beat.timestamp):
            raise ValueError(f"Beat timestamp must be finite: {beat.timestamp}")
        if beat.timestamp < 0:
            raise ValueError(f"Beat timestamp cannot be negative: {beat.timestamp}")

    if any(previous.timestamp > current.timestamp for previous, current in zip(beats, beats[1:])):
        raise ValueError("Beat timestamps must remain ordered.")

    return beat_timeline


def _validate_scored_candidates(scored_candidates: Iterable[CandidateScore]) -> list[CandidateScore]:
    if scored_candidates is None:
        raise ValueError("scored_candidates is required.")

    if isinstance(scored_candidates, (str, bytes)):
        raise ValueError("scored_candidates must be an iterable of CandidateScore objects.")

    try:
        candidates = list(scored_candidates)
    except TypeError as error:
        raise ValueError("scored_candidates must be an iterable of CandidateScore objects.") from error

    seen_indexes: set[int] = set()
    for candidate in candidates:
        if not isinstance(candidate, CandidateScore):
            raise ValueError("scored_candidates must contain only CandidateScore objects.")

        if not isinstance(candidate.candidate_index, int) or isinstance(candidate.candidate_index, bool):
            raise ValueError("Candidate index must be an integer.")
        if candidate.candidate_index < 0:
            raise ValueError("Candidate index must be non-negative.")
        if candidate.candidate_index in seen_indexes:
            raise ValueError(f"Duplicate candidate identity: {candidate.candidate_index}.")
        seen_indexes.add(candidate.candidate_index)

        for name, value in (
            ("start_seconds", candidate.start_seconds),
            ("end_seconds", candidate.end_seconds),
            ("score", candidate.score),
        ):
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
                raise ValueError(f"Candidate {name} must be finite.")

        if candidate.start_seconds < 0:
            raise ValueError("Candidate start_seconds must be non-negative.")
        if candidate.end_seconds <= candidate.start_seconds:
            raise ValueError("Candidate end_seconds must be greater than start_seconds.")
        if candidate.score < 0 or candidate.score > 1:
            raise ValueError("Candidate score must be within 0..1.")

    return candidates


def _temporal_distance_seconds(beat_timestamp: float, candidate_start_seconds: float, candidate_end_seconds: float) -> float:
    if candidate_start_seconds <= beat_timestamp <= candidate_end_seconds:
        return 0.0
    return min(
        abs(beat_timestamp - candidate_start_seconds),
        abs(beat_timestamp - candidate_end_seconds),
    )
