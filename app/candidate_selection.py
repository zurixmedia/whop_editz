"""Select scored candidate windows while enforcing temporal diversity."""

from dataclasses import dataclass
import math
from collections.abc import Iterable

try:
    from .candidate_scoring import CandidateScore
except ImportError:  # pragma: no cover
    from candidate_scoring import CandidateScore


@dataclass(frozen=True)
class SelectionResult:
    """Candidates selected in score-priority order."""

    selected_candidates: list[CandidateScore]


def select_candidates(
    scored_candidates: Iterable[CandidateScore],
    count: int,
    minimum_gap_seconds: float,
) -> SelectionResult:
    """Select up to ``count`` scored candidates with temporal separation.

    Candidates are considered by descending score, then ascending candidate
    index. The returned list uses that same deterministic selection order.
    """
    _validate_count(count)
    _validate_minimum_gap(minimum_gap_seconds)
    candidates = _validated_candidates(scored_candidates)
    ordered_candidates = sorted(
        candidates,
        key=lambda candidate: (-candidate.score, candidate.candidate_index),
    )

    selected: list[CandidateScore] = []
    for candidate in ordered_candidates:
        if all(
            not _intervals_conflict(candidate, chosen, minimum_gap_seconds)
            for chosen in selected
        ):
            selected.append(candidate)
            if len(selected) == count:
                break

    return SelectionResult(selected_candidates=selected)


def _validate_count(count: int) -> None:
    if not isinstance(count, int) or isinstance(count, bool) or count <= 0:
        raise ValueError("count must be a positive integer.")


def _validate_minimum_gap(minimum_gap_seconds: float) -> None:
    if (
        not isinstance(minimum_gap_seconds, (int, float))
        or isinstance(minimum_gap_seconds, bool)
        or not math.isfinite(minimum_gap_seconds)
        or minimum_gap_seconds < 0
    ):
        raise ValueError("minimum_gap_seconds must be a finite non-negative number.")


def _validated_candidates(scored_candidates: Iterable[CandidateScore]) -> list[CandidateScore]:
    if isinstance(scored_candidates, (str, bytes)):
        raise ValueError("scored_candidates must be an iterable of CandidateScore objects.")

    try:
        candidates = list(scored_candidates)
    except TypeError as error:
        raise ValueError("scored_candidates must be an iterable of CandidateScore objects.") from error

    identities: set[int] = set()
    for candidate in candidates:
        _validate_scored_candidate(candidate)
        if candidate.candidate_index in identities:
            raise ValueError(f"Duplicate candidate identity: {candidate.candidate_index}.")
        identities.add(candidate.candidate_index)
    return candidates


def _validate_scored_candidate(candidate: CandidateScore) -> None:
    if not isinstance(candidate, CandidateScore):
        raise ValueError("scored_candidates must contain only CandidateScore objects.")

    if not isinstance(candidate.candidate_index, int) or isinstance(candidate.candidate_index, bool):
        raise ValueError("Candidate index must be an integer.")
    if candidate.candidate_index < 0:
        raise ValueError("Candidate index must be non-negative.")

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


def _intervals_conflict(
    first: CandidateScore,
    second: CandidateScore,
    minimum_gap_seconds: float,
) -> bool:
    """Return whether interval separation is less than the configured gap."""
    if first.end_seconds <= second.start_seconds:
        separation = second.start_seconds - first.end_seconds
    elif second.end_seconds <= first.start_seconds:
        separation = first.start_seconds - second.end_seconds
    else:
        return True
    return separation < minimum_gap_seconds
