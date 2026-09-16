import math
import unittest

from app.candidate_windows import CandidateClip
from app.visual_measurements import VisualMeasurements
from app.candidate_scoring import CandidateScore, ScoringWeights, score_candidate


class CandidateScoringTests(unittest.TestCase):
    def build_measurements(self, motion=0.5, brightness=0.5, sharpness=0.5):
        return VisualMeasurements(
            candidate_index=3,
            sampled_frame_count=2,
            average_brightness=brightness,
            average_motion=motion,
            average_sharpness=sharpness,
        )

    def test_default_weights_produce_expected_result(self):
        candidate = CandidateClip(index=3, start_seconds=2.0, end_seconds=5.0)
        measurements = self.build_measurements(motion=0.2, brightness=0.4, sharpness=0.6)

        result = score_candidate(candidate, measurements)

        self.assertAlmostEqual(result.score, 0.2 * 0.5 + 0.4 * 0.2 + 0.6 * 0.3)
        self.assertEqual(result.weights, ScoringWeights())

    def test_custom_valid_weights_produce_expected_result(self):
        candidate = CandidateClip(index=1, start_seconds=0.0, end_seconds=2.0)
        measurements = self.build_measurements(motion=0.25, brightness=0.5, sharpness=0.75)
        weights = ScoringWeights(motion=0.2, brightness=0.3, sharpness=0.5)

        result = score_candidate(candidate, measurements, weights)

        self.assertAlmostEqual(result.score, 0.25 * 0.2 + 0.5 * 0.3 + 0.75 * 0.5)

    def test_equal_measurements_produce_same_score_regardless_of_valid_weighting(self):
        candidate = CandidateClip(index=5, start_seconds=4.0, end_seconds=7.0)
        measurements = self.build_measurements(motion=0.42, brightness=0.42, sharpness=0.42)

        first = score_candidate(candidate, measurements, ScoringWeights(0.5, 0.2, 0.3))
        second = score_candidate(candidate, measurements, ScoringWeights(0.7, 0.1, 0.2))

        self.assertAlmostEqual(first.score, 0.42)
        self.assertAlmostEqual(first.score, second.score)

    def test_all_measurements_at_zero_produce_score_zero(self):
        result = score_candidate(
            CandidateClip(index=0, start_seconds=0.0, end_seconds=1.0),
            self.build_measurements(motion=0.0, brightness=0.0, sharpness=0.0),
        )

        self.assertEqual(result.score, 0.0)

    def test_all_measurements_at_one_produce_score_one(self):
        result = score_candidate(
            CandidateClip(index=0, start_seconds=0.0, end_seconds=1.0),
            self.build_measurements(motion=1.0, brightness=1.0, sharpness=1.0),
        )

        self.assertEqual(result.score, 1.0)

    def test_negative_measurements_are_rejected(self):
        for name in ("average_motion", "average_brightness", "average_sharpness"):
            with self.subTest(name=name):
                values = {"average_motion": 0.5, "average_brightness": 0.5, "average_sharpness": 0.5}
                values[name] = -0.01
                measurements = VisualMeasurements(
                    candidate_index=1,
                    sampled_frame_count=1,
                    average_brightness=values["average_brightness"],
                    average_motion=values["average_motion"],
                    average_sharpness=values["average_sharpness"],
                )
                with self.assertRaises(ValueError):
                    score_candidate(CandidateClip(1, 0.0, 1.0), measurements)

    def test_measurements_greater_than_one_are_rejected(self):
        measurements = self.build_measurements(motion=1.01, brightness=0.5, sharpness=0.5)
        with self.assertRaises(ValueError):
            score_candidate(CandidateClip(1, 0.0, 1.0), measurements)

    def test_nan_and_infinite_measurements_are_rejected(self):
        for value in (math.nan, math.inf, -math.inf):
            with self.subTest(value=value):
                measurements = self.build_measurements(motion=value)
                with self.assertRaises(ValueError):
                    score_candidate(CandidateClip(1, 0.0, 1.0), measurements)

    def test_negative_weights_are_rejected(self):
        with self.assertRaises(ValueError):
            ScoringWeights(motion=-0.1, brightness=0.6, sharpness=0.5)

    def test_weights_that_do_not_sum_to_one_are_rejected(self):
        with self.assertRaises(ValueError):
            ScoringWeights(motion=0.5, brightness=0.4, sharpness=0.0)

    def test_nan_and_infinite_weights_are_rejected(self):
        for value in (math.nan, math.inf, -math.inf):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    ScoringWeights(motion=value, brightness=0.5, sharpness=0.5)

    def test_candidate_information_is_preserved_correctly(self):
        candidate = CandidateClip(index=9, start_seconds=3.5, end_seconds=6.5)
        measurements = self.build_measurements(motion=0.3, brightness=0.2, sharpness=0.5)

        result = score_candidate(candidate, measurements)

        self.assertEqual(result.candidate_index, 9)
        self.assertEqual(result.start_seconds, 3.5)
        self.assertEqual(result.end_seconds, 6.5)
        self.assertEqual(result.motion, 0.3)
        self.assertEqual(result.brightness, 0.2)
        self.assertEqual(result.sharpness, 0.5)

    def test_candidate_and_measurements_are_not_mutated(self):
        candidate = CandidateClip(index=2, start_seconds=1.0, end_seconds=3.0)
        measurements = self.build_measurements(motion=0.2, brightness=0.3, sharpness=0.4)
        original_candidate = CandidateClip(candidate.index, candidate.start_seconds, candidate.end_seconds)
        original_measurements = VisualMeasurements(
            candidate_index=measurements.candidate_index,
            sampled_frame_count=measurements.sampled_frame_count,
            average_brightness=measurements.average_brightness,
            average_motion=measurements.average_motion,
            average_sharpness=measurements.average_sharpness,
        )

        score_candidate(candidate, measurements)

        self.assertEqual(candidate, original_candidate)
        self.assertEqual(measurements, original_measurements)

    def test_repeated_identical_inputs_produce_identical_scores(self):
        candidate = CandidateClip(index=4, start_seconds=5.0, end_seconds=9.0)
        measurements = self.build_measurements(motion=0.1, brightness=0.7, sharpness=0.9)

        first = score_candidate(candidate, measurements)
        second = score_candidate(candidate, measurements)

        self.assertEqual(first, second)
        self.assertAlmostEqual(first.score, second.score)


if __name__ == "__main__":
    unittest.main()
