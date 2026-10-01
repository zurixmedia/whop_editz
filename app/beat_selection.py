"""Build bounded, deterministic candidate pools for each beat."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
import math

try:
    from .beat_ranking import BeatCandidateRank
except ImportError:  # pragma: no cover
    from beat_ranking import BeatCandidateRank


@dataclass(frozen=True)
class BeatCandidateSet:
    """A beat and its ordered candidates currently eligible for consideration."""

    beat_index: int
    beat_timestamp: float
    candidates: list[BeatCandidateRank]

    def __post_init__(self) -> None:
        object.__setattr__(self, "candidates", list(self.candidates))


def select_beat_candidates(
    ranked_candidates: Iterable[BeatCandidateRank],
    max_candidates_per_beat: int,
) -> list[BeatCandidateSet]:
    """Group ranked candidates by beat and retain the best bounded pool per beat."""
    _validate_max_candidates(max_candidates_per_beat)
    candidates = _validate_ranked_candidates(ranked_candidates)

    grouped: dict[int, tuple[float, list[BeatCandidateRank]]] = {}
    identities: set[tuple[int, int]] = set()
    for candidate in candidates:
        identity = (candidate.beat_index, candidate.candidate_index)
        if identity in identities:
            raise ValueError(f"Duplicate beat/candidate identity: {identity}.")
        identities.add(identity)

        if candidate.beat_index not in grouped:
            grouped[candidate.beat_index] = (candidate.beat_timestamp, [])
        elif grouped[candidate.beat_index][0] != candidate.beat_timestamp:
            raise ValueError(
                f"Beat timestamp must be consistent for beat_index {candidate.beat_index}."
            )
        grouped[candidate.beat_index][1].append(candidate)

    beat_sets: list[BeatCandidateSet] = []
    for beat_index in sorted(grouped):
        beat_timestamp, beat_candidates = grouped[beat_index]
        beat_candidates.sort(
            key=lambda candidate: (
                -candidate.rank_score,
                candidate.temporal_distance_seconds,
                candidate.candidate_index,
            )
        )
        beat_sets.append(
            BeatCandidateSet(
                beat_index=beat_index,
                beat_timestamp=beat_timestamp,
                candidates=beat_candidates[:max_candidates_per_beat],
            )
        )

    return beat_sets


def _validate_max_candidates(max_candidates_per_beat: int) -> None:
    if (
        not isinstance(max_candidates_per_beat, int)
        or isinstance(max_candidates_per_beat, bool)
        or max_candidates_per_beat <= 0
    ):
        raise ValueError("max_candidates_per_beat must be a positive integer.")


def _validate_ranked_candidates(
    ranked_candidates: Iterable[BeatCandidateRank],
) -> list[BeatCandidateRank]:
    if ranked_candidates is None or isinstance(ranked_candidates, (str, bytes)):
        raise ValueError("ranked_candidates must be an iterable of BeatCandidateRank objects.")

    try:
        candidates = list(ranked_candidates)
    except TypeError as error:
        raise ValueError("ranked_candidates must be an iterable of BeatCandidateRank objects.") from error

    for candidate in candidates:
        if not isinstance(candidate, BeatCandidateRank):
            raise ValueError("ranked_candidates must contain only BeatCandidateRank objects.")

        for name, value in (("beat_index", candidate.beat_index), ("candidate_index", candidate.candidate_index)):
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(f"{name} must be an integer.")
            if value < 0:
                raise ValueError(f"{name} must be non-negative.")

        for name, value in (
            ("beat_timestamp", candidate.beat_timestamp),
            ("candidate_start_seconds", candidate.candidate_start_seconds),
            ("candidate_end_seconds", candidate.candidate_end_seconds),
            ("visual_score", candidate.visual_score),
            ("temporal_distance_seconds", candidate.temporal_distance_seconds),
            ("temporal_score", candidate.temporal_score),
            ("rank_score", candidate.rank_score),
        ):
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
                raise ValueError(f"{name} must be a finite number.")

        if candidate.beat_timestamp < 0:
            raise ValueError("beat_timestamp must be non-negative.")
        if candidate.candidate_start_seconds < 0:
            raise ValueError("candidate_start_seconds must be non-negative.")
        if candidate.candidate_end_seconds <= candidate.candidate_start_seconds:
            raise ValueError("candidate_end_seconds must be greater than candidate_start_seconds.")
        if not 0.0 <= candidate.visual_score <= 1.0:
            raise ValueError("visual_score must be within 0..1.")
        if candidate.temporal_distance_seconds < 0:
            raise ValueError("temporal_distance_seconds must be non-negative.")
        if not 0.0 <= candidate.temporal_score <= 1.0:
            raise ValueError("temporal_score must be within 0..1.")
        if not 0.0 <= candidate.rank_score <= 1.0:
            raise ValueError("rank_score must be within 0..1.")

    return candidates
