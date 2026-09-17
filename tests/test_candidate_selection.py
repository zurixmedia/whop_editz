import math
import unittest

from app.candidate_scoring import CandidateScore, ScoringWeights
from app.candidate_selection import SelectionResult, select_candidates


class CandidateSelectionTests(unittest.TestCase):
    def scored(self, index, start, end, score):
        return CandidateScore(
            candidate_index=index,
            start_seconds=start,
            end_seconds=end,
            motion=score,
            brightness=score,
            sharpness=score,
            weights=ScoringWeights(),
            score=score,
        )

    def indices(self, result):
        return [candidate.candidate_index for candidate in result.selected_candidates]

    def test_highest_scoring_candidate_is_selected(self):
        result = select_candidates(
            [self.scored(1, 0.0, 1.0, 0.4), self.scored(2, 3.0, 4.0, 0.9)],
            count=1,
            minimum_gap_seconds=0.0,
        )

        self.assertEqual(self.indices(result), [2])

    def test_requested_count_is_respected(self):
        candidates = [self.scored(index, index * 3.0, index * 3.0 + 1.0, 0.9 - index * 0.1) for index in range(3)]

        result = select_candidates(candidates, count=2, minimum_gap_seconds=0.0)

        self.assertEqual(self.indices(result), [0, 1])

    def test_overlapping_candidates_are_not_selected_together(self):
        candidates = [self.scored(1, 0.0, 3.0, 0.9), self.scored(2, 2.0, 4.0, 0.8)]

        result = select_candidates(candidates, count=2, minimum_gap_seconds=0.0)

        self.assertEqual(self.indices(result), [1])

    def test_candidates_at_minimum_gap_can_coexist(self):
        candidates = [self.scored(1, 0.0, 2.0, 0.9), self.scored(2, 5.0, 6.0, 0.8)]

        result = select_candidates(candidates, count=2, minimum_gap_seconds=3.0)

        self.assertEqual(self.indices(result), [1, 2])

    def test_candidates_closer_than_minimum_gap_are_rejected(self):
        candidates = [self.scored(1, 0.0, 2.0, 0.9), self.scored(2, 4.9, 6.0, 0.8)]

        result = select_candidates(candidates, count=2, minimum_gap_seconds=3.0)

        self.assertEqual(self.indices(result), [1])

    def test_lower_score_is_selected_when_higher_score_conflicts(self):
        candidates = [
            self.scored(1, 0.0, 2.0, 0.9),
            self.scored(2, 1.0, 3.0, 0.8),
            self.scored(3, 5.0, 6.0, 0.7),
        ]

        result = select_candidates(candidates, count=2, minimum_gap_seconds=0.0)

        self.assertEqual(self.indices(result), [1, 3])

    def test_equal_scores_use_candidate_index_as_tie_breaker(self):
        candidates = [self.scored(3, 6.0, 7.0, 0.5), self.scored(1, 0.0, 1.0, 0.5)]

        result = select_candidates(candidates, count=2, minimum_gap_seconds=0.0)

        self.assertEqual(self.indices(result), [1, 3])

    def test_different_candidate_durations_are_handled(self):
        candidates = [self.scored(1, 0.0, 5.0, 0.9), self.scored(2, 8.0, 9.0, 0.8)]

        result = select_candidates(candidates, count=2, minimum_gap_seconds=3.0)

        self.assertEqual(self.indices(result), [1, 2])

    def test_requesting_more_candidates_returns_eligible_candidates(self):
        candidates = [self.scored(1, 0.0, 2.0, 0.9), self.scored(2, 1.0, 3.0, 0.8)]

        result = select_candidates(candidates, count=5, minimum_gap_seconds=0.0)

        self.assertEqual(self.indices(result), [1])

    def test_empty_input_returns_empty_result(self):
        result = select_candidates([], count=1, minimum_gap_seconds=0.0)

        self.assertIsInstance(result, SelectionResult)
        self.assertEqual(result.selected_candidates, [])

    def test_invalid_count_is_rejected(self):
        for count in (0, -1, 1.5, True):
            with self.subTest(count=count):
                with self.assertRaises(ValueError):
                    select_candidates([], count=count, minimum_gap_seconds=0.0)

    def test_invalid_minimum_gap_is_rejected(self):
        for gap in (-1.0, math.nan, math.inf, -math.inf, True):
            with self.subTest(gap=gap):
                with self.assertRaises(ValueError):
                    select_candidates([], count=1, minimum_gap_seconds=gap)

    def test_invalid_candidate_timing_is_rejected(self):
        invalid_candidates = [
            self.scored(1, -1.0, 1.0, 0.5),
            self.scored(2, 2.0, 2.0, 0.5),
            self.scored(3, 3.0, 2.0, 0.5),
            self.scored(4, math.nan, 2.0, 0.5),
        ]

        for candidate in invalid_candidates:
            with self.subTest(candidate=candidate):
                with self.assertRaises(ValueError):
                    select_candidates([candidate], count=1, minimum_gap_seconds=0.0)

    def test_invalid_scores_are_rejected(self):
        for score in (-0.1, 1.1, math.nan, math.inf, -math.inf):
            with self.subTest(score=score):
                with self.assertRaises(ValueError):
                    select_candidates([self.scored(1, 0.0, 1.0, score)], 1, 0.0)

    def test_duplicate_candidate_identities_are_rejected(self):
        candidates = [self.scored(1, 0.0, 1.0, 0.9), self.scored(1, 3.0, 4.0, 0.8)]

        with self.assertRaises(ValueError):
            select_candidates(candidates, 2, 0.0)

    def test_inputs_are_not_mutated(self):
        candidates = [self.scored(2, 3.0, 4.0, 0.8), self.scored(1, 0.0, 1.0, 0.9)]
        original = list(candidates)

        select_candidates(candidates, 2, 0.0)

        self.assertEqual(candidates, original)

    def test_repeated_identical_inputs_produce_identical_selections(self):
        candidates = [self.scored(2, 3.0, 4.0, 0.8), self.scored(1, 0.0, 1.0, 0.9)]

        first = select_candidates(candidates, 2, 0.0)
        second = select_candidates(candidates, 2, 0.0)

        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
