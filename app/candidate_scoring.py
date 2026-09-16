"""Pure scoring for candidate video windows based on visual measurements."""

from __future__ import annotations

from dataclasses import dataclass
import math

try:
    from .candidate_windows import CandidateClip
except ImportError:  # pragma: no cover
    from candidate_windows import CandidateClip

try:
    from .visual_measurements import VisualMeasurements
except ImportError:  # pragma: no cover
    from visual_measurements import VisualMeasurements


_DEFAULT_WEIGHT_TOLERANCE = 1e-9


@dataclass(frozen=True)
class ScoringWeights:
    """Immutable weight configuration for the candidate scoring model."""

    motion: float = 0.50
    brightness: float = 0.20
    sharpness: float = 0.30

    def __post_init__(self) -> None:
        self._validate_weights()

    def _validate_weights(self) -> None:
        for name, value in (
            ("motion", self.motion),
            ("brightness", self.brightness),
            ("sharpness", self.sharpness),
        ):
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
                raise ValueError(f"Weight {name} must be a finite number.")
            if value < 0:
                raise ValueError(f"Weight {name} must be non-negative.")

        total = self.motion + self.brightness + self.sharpness
        if not math.isfinite(total):
            raise ValueError("Weights must sum to a finite number.")
        if abs(total - 1.0) > _DEFAULT_WEIGHT_TOLERANCE:
            raise ValueError("Weights must sum to 1.0 within a floating-point tolerance.")


@dataclass(frozen=True)
class CandidateScore:
    """The weighted score for one candidate window and its underlying measurements."""

    candidate_index: int
    start_seconds: float
    end_seconds: float
    motion: float
    brightness: float
    sharpness: float
    weights: ScoringWeights
    score: float


def score_candidate(
    candidate: CandidateClip,
    measurements: VisualMeasurements,
    weights: ScoringWeights | None = None,
) -> CandidateScore:
    """Score a candidate using normalized visual measurements and explicit weights."""
    _validate_candidate(candidate)
    _validate_measurements(measurements)

    scoring_weights = weights if weights is not None else ScoringWeights()
    if not isinstance(scoring_weights, ScoringWeights):
        raise ValueError("weights must be a ScoringWeights instance or None.")

    motion_score = measurements.average_motion * scoring_weights.motion
    brightness_score = measurements.average_brightness * scoring_weights.brightness
    sharpness_score = measurements.average_sharpness * scoring_weights.sharpness
    total_score = motion_score + brightness_score + sharpness_score

    return CandidateScore(
        candidate_index=candidate.index,
        start_seconds=candidate.start_seconds,
        end_seconds=candidate.end_seconds,
        motion=measurements.average_motion,
        brightness=measurements.average_brightness,
        sharpness=measurements.average_sharpness,
        weights=scoring_weights,
        score=total_score,
    )


def _validate_candidate(candidate: CandidateClip) -> None:
    if not isinstance(candidate, CandidateClip):
        raise ValueError("candidate must be a CandidateClip.")

    for name, value in (
        ("start_seconds", candidate.start_seconds),
        ("end_seconds", candidate.end_seconds),
    ):
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            raise ValueError(f"Candidate {name} must be a finite number.")

    if candidate.start_seconds < 0:
        raise ValueError("Candidate start_seconds must be non-negative.")
    if candidate.end_seconds <= candidate.start_seconds:
        raise ValueError("Candidate end_seconds must be greater than start_seconds.")

    if not isinstance(candidate.index, int) or isinstance(candidate.index, bool):
        raise ValueError("Candidate index must be an integer.")


def _validate_measurements(measurements: VisualMeasurements) -> None:
    if not isinstance(measurements, VisualMeasurements):
        raise ValueError("measurements must be a VisualMeasurements instance.")

    for name, value in (
        ("average_motion", measurements.average_motion),
        ("average_brightness", measurements.average_brightness),
        ("average_sharpness", measurements.average_sharpness),
    ):
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            raise ValueError(f"Measurement {name} must be finite.")
        if value < 0 or value > 1:
            raise ValueError(f"Measurement {name} must be within 0..1.")
