"""Create deterministic beat-by-beat candidate assignment decisions."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
import math

try:
    from .beat_ranking import BeatCandidateRank
except ImportError:  # pragma: no cover
    from beat_ranking import BeatCandidateRank

try:
    from .beat_selection import BeatCandidateSet
except ImportError:  # pragma: no cover
    from beat_selection import BeatCandidateSet


@dataclass(frozen=True)
class DecisionConfig:
    """Immutable configuration for candidate reuse during beat assignment."""

    max_candidate_reuse: int

    def __post_init__(self) -> None:
        _validate_max_candidate_reuse(self.max_candidate_reuse)


@dataclass(frozen=True)
class BeatEditDecision:
    """One beat's assigned candidate and the reuse context for that decision."""

    beat_index: int
    beat_timestamp: float
    candidate_index: int
    candidate_start_seconds: float
    candidate_end_seconds: float
    rank_score: float
    selection_rank: int
    reuse_count_before: int
    reuse_count_after: int
    reuse_limit_reached: bool


def make_beat_edit_decisions(
    candidate_sets: Iterable[BeatCandidateSet],
    config: DecisionConfig,
) -> list[BeatEditDecision]:
    """Choose one ranked candidate per beat, honoring reuse limits when possible."""
    if not isinstance(config, DecisionConfig):
        raise ValueError("config must be a DecisionConfig instance.")
    _validate_max_candidate_reuse(config.max_candidate_reuse)
    validated_sets = _validate_candidate_sets(candidate_sets)

    reuse_counts: dict[int, int] = {}
    decisions: list[BeatEditDecision] = []
    for candidate_set in sorted(validated_sets, key=lambda item: item.beat_index):
        selected_candidate = None
        selection_rank = 0
        for position, candidate in enumerate(candidate_set.candidates, start=1):
            if reuse_counts.get(candidate.candidate_index, 0) < config.max_candidate_reuse:
                selected_candidate = candidate
                selection_rank = position
                break

        if selected_candidate is None:
            selected_candidate = candidate_set.candidates[0]
            selection_rank = 1

        reuse_count_before = reuse_counts.get(selected_candidate.candidate_index, 0)
        reuse_count_after = reuse_count_before + 1
        reuse_counts[selected_candidate.candidate_index] = reuse_count_after
        decisions.append(
            BeatEditDecision(
                beat_index=candidate_set.beat_index,
                beat_timestamp=candidate_set.beat_timestamp,
                candidate_index=selected_candidate.candidate_index,
                candidate_start_seconds=selected_candidate.candidate_start_seconds,
                candidate_end_seconds=selected_candidate.candidate_end_seconds,
                rank_score=selected_candidate.rank_score,
                selection_rank=selection_rank,
                reuse_count_before=reuse_count_before,
                reuse_count_after=reuse_count_after,
                reuse_limit_reached=reuse_count_after >= config.max_candidate_reuse,
            )
        )

    return decisions


def _validate_max_candidate_reuse(max_candidate_reuse: int) -> None:
    if (
        not isinstance(max_candidate_reuse, int)
        or isinstance(max_candidate_reuse, bool)
        or max_candidate_reuse < 1
    ):
        raise ValueError("max_candidate_reuse must be an integer greater than or equal to 1.")


def _validate_candidate_sets(candidate_sets: Iterable[BeatCandidateSet]) -> list[BeatCandidateSet]:
    if candidate_sets is None or isinstance(candidate_sets, (str, bytes)):
        raise ValueError("candidate_sets must be an iterable of BeatCandidateSet objects.")

    try:
        validated_sets = list(candidate_sets)
    except TypeError as error:
        raise ValueError("candidate_sets must be an iterable of BeatCandidateSet objects.") from error

    beat_indices: set[int] = set()
    for candidate_set in validated_sets:
        if not isinstance(candidate_set, BeatCandidateSet):
            raise ValueError("candidate_sets must contain only BeatCandidateSet objects.")

        _validate_index(candidate_set.beat_index, "beat_index")
        _validate_finite_non_negative(candidate_set.beat_timestamp, "beat_timestamp")

        if candidate_set.beat_index in beat_indices:
            raise ValueError(f"Duplicate beat_index: {candidate_set.beat_index}.")
        beat_indices.add(candidate_set.beat_index)

        if not isinstance(candidate_set.candidates, list):
            raise ValueError("BeatCandidateSet candidates must be a list.")
        if not candidate_set.candidates:
            raise ValueError(f"BeatCandidateSet {candidate_set.beat_index} has no candidates.")

        candidate_indices: set[int] = set()
        for candidate in candidate_set.candidates:
            _validate_ranked_candidate(candidate)
            if candidate.beat_index != candidate_set.beat_index:
                raise ValueError("Candidate beat_index does not match its BeatCandidateSet.")
            if candidate.beat_timestamp != candidate_set.beat_timestamp:
                raise ValueError("Candidate beat_timestamp does not match its BeatCandidateSet.")
            if candidate.candidate_index in candidate_indices:
                raise ValueError(
                    f"Duplicate candidate_index {candidate.candidate_index} for beat {candidate_set.beat_index}."
                )
            candidate_indices.add(candidate.candidate_index)

    return validated_sets


def _validate_ranked_candidate(candidate: BeatCandidateRank) -> None:
    if not isinstance(candidate, BeatCandidateRank):
        raise ValueError("BeatCandidateSet candidates must contain only BeatCandidateRank objects.")

    _validate_index(candidate.beat_index, "beat_index")
    _validate_index(candidate.candidate_index, "candidate_index")
    _validate_finite_non_negative(candidate.beat_timestamp, "beat_timestamp")
    _validate_finite_non_negative(candidate.candidate_start_seconds, "candidate_start_seconds")
    _validate_finite_non_negative(candidate.candidate_end_seconds, "candidate_end_seconds")
    _validate_finite_non_negative(candidate.temporal_distance_seconds, "temporal_distance_seconds")
    _validate_unit_score(candidate.visual_score, "visual_score")
    _validate_unit_score(candidate.temporal_score, "temporal_score")
    _validate_unit_score(candidate.rank_score, "rank_score")

    if candidate.candidate_end_seconds <= candidate.candidate_start_seconds:
        raise ValueError("candidate_end_seconds must be greater than candidate_start_seconds.")


def _validate_index(value: int, name: str) -> None:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{name} must be an integer.")
    if value < 0:
        raise ValueError(f"{name} must be non-negative.")


def _validate_finite_non_negative(value: float, name: str) -> None:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number.")
    if value < 0:
        raise ValueError(f"{name} must be non-negative.")


def _validate_unit_score(value: float, name: str) -> None:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number.")
    if value < 0 or value > 1:
        raise ValueError(f"{name} must be within 0..1.")
