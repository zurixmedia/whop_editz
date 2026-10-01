"""Rank beat-candidate matches using visual quality and temporal proximity."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
import math

try:
    from .beat_matching import BeatMatch
except ImportError:  # pragma: no cover
    from beat_matching import BeatMatch


_WEIGHT_SUM_TOLERANCE = 1e-9
_SCORE_BOUNDARY_TOLERANCE = 1e-9


@dataclass(frozen=True)
class RankingWeights:
    """Immutable weights for visual quality and temporal proximity."""

    visual_weight: float
    temporal_weight: float

    def __post_init__(self) -> None:
        _validate_weights(self)


@dataclass(frozen=True)
class BeatCandidateRank:
    """A ranked beat-candidate relationship with its source and derived scores."""

    beat_index: int
    beat_timestamp: float
    candidate_index: int
    candidate_start_seconds: float
    candidate_end_seconds: float
    visual_score: float
    temporal_distance_seconds: float
    temporal_score: float
    rank_score: float


def rank_beat_candidates(
    beat_matches: Iterable[BeatMatch],
    max_distance_seconds: float,
    weights: RankingWeights,
) -> list[BeatCandidateRank]:
    """Rank every supplied match independently within its beat group."""
    _validate_max_distance_seconds(max_distance_seconds)
    _validate_weights(weights)
    matches = _validate_beat_matches(beat_matches, max_distance_seconds)

    ranked_candidates: list[BeatCandidateRank] = []
    for match in matches:
        temporal_score = _calculate_temporal_score(
            match.temporal_distance_seconds,
            max_distance_seconds,
        )
        rank_score = (
            match.candidate_score * weights.visual_weight
            + temporal_score * weights.temporal_weight
        )
        rank_score = _clamp_roundoff(rank_score, "rank_score")

        ranked_candidates.append(
            BeatCandidateRank(
                beat_index=match.beat_index,
                beat_timestamp=match.beat_timestamp,
                candidate_index=match.candidate_index,
                candidate_start_seconds=match.candidate_start_seconds,
                candidate_end_seconds=match.candidate_end_seconds,
                visual_score=match.candidate_score,
                temporal_distance_seconds=match.temporal_distance_seconds,
                temporal_score=temporal_score,
                rank_score=rank_score,
            )
        )

    ranked_candidates.sort(
        key=lambda item: (
            item.beat_index,
            -item.rank_score,
            item.temporal_distance_seconds,
            item.candidate_index,
        )
    )
    return ranked_candidates


def _validate_weights(weights: RankingWeights) -> None:
    if not isinstance(weights, RankingWeights):
        raise ValueError("weights must be a RankingWeights instance.")

    for name, value in (
        ("visual_weight", weights.visual_weight),
        ("temporal_weight", weights.temporal_weight),
    ):
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            raise ValueError(f"{name} must be a finite number.")
        if value < 0:
            raise ValueError(f"{name} must be non-negative.")

    total = weights.visual_weight + weights.temporal_weight
    if not math.isfinite(total) or abs(total - 1.0) > _WEIGHT_SUM_TOLERANCE:
        raise ValueError("Ranking weights must sum to 1.0 within a floating-point tolerance.")


def _validate_max_distance_seconds(max_distance_seconds: float) -> None:
    if (
        not isinstance(max_distance_seconds, (int, float))
        or isinstance(max_distance_seconds, bool)
        or not math.isfinite(max_distance_seconds)
        or max_distance_seconds < 0
    ):
        raise ValueError("max_distance_seconds must be a finite non-negative number.")


def _validate_beat_matches(
    beat_matches: Iterable[BeatMatch],
    max_distance_seconds: float,
) -> list[BeatMatch]:
    if beat_matches is None or isinstance(beat_matches, (str, bytes)):
        raise ValueError("beat_matches must be an iterable of BeatMatch objects.")

    try:
        matches = list(beat_matches)
    except TypeError as error:
        raise ValueError("beat_matches must be an iterable of BeatMatch objects.") from error

    identities: set[tuple[int, int]] = set()
    for match in matches:
        if not isinstance(match, BeatMatch):
            raise ValueError("beat_matches must contain only BeatMatch objects.")

        for name, value in (("beat_index", match.beat_index), ("candidate_index", match.candidate_index)):
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(f"{name} must be an integer.")
            if value < 0:
                raise ValueError(f"{name} must be non-negative.")

        identity = (match.beat_index, match.candidate_index)
        if identity in identities:
            raise ValueError(f"Duplicate beat/candidate identity: {identity}.")
        identities.add(identity)

        for name, value in (
            ("beat_timestamp", match.beat_timestamp),
            ("candidate_start_seconds", match.candidate_start_seconds),
            ("candidate_end_seconds", match.candidate_end_seconds),
            ("candidate_score", match.candidate_score),
            ("temporal_distance_seconds", match.temporal_distance_seconds),
        ):
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
                raise ValueError(f"{name} must be a finite number.")

        if match.beat_timestamp < 0:
            raise ValueError("beat_timestamp must be non-negative.")
        if match.candidate_start_seconds < 0:
            raise ValueError("candidate_start_seconds must be non-negative.")
        if match.candidate_end_seconds <= match.candidate_start_seconds:
            raise ValueError("candidate_end_seconds must be greater than candidate_start_seconds.")
        if not 0.0 <= match.candidate_score <= 1.0:
            raise ValueError("candidate_score must be within 0..1.")
        if match.temporal_distance_seconds < 0:
            raise ValueError("temporal_distance_seconds must be non-negative.")
        if match.temporal_distance_seconds > max_distance_seconds:
            raise ValueError("temporal_distance_seconds cannot exceed max_distance_seconds.")

    return matches


def _calculate_temporal_score(distance: float, max_distance_seconds: float) -> float:
    if max_distance_seconds == 0.0:
        return 1.0
    return _clamp_roundoff(1.0 - distance / max_distance_seconds, "temporal_score")


def _clamp_roundoff(value: float, name: str) -> float:
    if value < 0.0:
        if value >= -_SCORE_BOUNDARY_TOLERANCE:
            return 0.0
        raise ValueError(f"{name} is outside the valid range 0..1.")
    if value > 1.0:
        if value <= 1.0 + _SCORE_BOUNDARY_TOLERANCE:
            return 1.0
        raise ValueError(f"{name} is outside the valid range 0..1.")
    return value
