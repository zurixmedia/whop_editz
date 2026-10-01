import math
import unittest

from app.beat_matching import BeatMatch
from app.beat_ranking import BeatCandidateRank, RankingWeights, rank_beat_candidates


class BeatRankingTests(unittest.TestCase):
    def match(
        self,
        beat_index=0,
        beat_timestamp=5.0,
        candidate_index=1,
        start=4.0,
        end=6.0,
        visual_score=0.8,
        distance=0.0,
    ):
        return BeatMatch(
            beat_index=beat_index,
            beat_timestamp=beat_timestamp,
            candidate_index=candidate_index,
            candidate_start_seconds=start,
            candidate_end_seconds=end,
            candidate_score=visual_score,
            temporal_distance_seconds=distance,
        )

    def test_zero_temporal_distance_produces_temporal_score_one(self):
        result = rank_beat_candidates([self.match(distance=0.0)], 2.0, RankingWeights(0.5, 0.5))

        self.assertEqual(result[0].temporal_score, 1.0)

    def test_maximum_distance_produces_temporal_score_zero(self):
        result = rank_beat_candidates([self.match(distance=2.0)], 2.0, RankingWeights(0.5, 0.5))

        self.assertEqual(result[0].temporal_score, 0.0)

    def test_halfway_distance_produces_expected_temporal_score(self):
        result = rank_beat_candidates([self.match(distance=0.5)], 2.0, RankingWeights(0.5, 0.5))

        self.assertAlmostEqual(result[0].temporal_score, 0.75)

    def test_visual_only_contribution(self):
        result = rank_beat_candidates([self.match(visual_score=0.7, distance=1.0)], 2.0, RankingWeights(1.0, 0.0))

        self.assertEqual(result[0].rank_score, 0.7)

    def test_temporal_only_contribution(self):
        result = rank_beat_candidates([self.match(visual_score=0.2, distance=0.5)], 2.0, RankingWeights(0.0, 1.0))

        self.assertAlmostEqual(result[0].rank_score, 0.75)

    def test_equal_weighting(self):
        result = rank_beat_candidates([self.match(visual_score=0.8, distance=0.5)], 2.0, RankingWeights(0.5, 0.5))

        self.assertAlmostEqual(result[0].rank_score, 0.775)

    def test_custom_valid_weighting(self):
        result = rank_beat_candidates([self.match(visual_score=0.8, distance=1.0)], 2.0, RankingWeights(0.25, 0.75))

        self.assertAlmostEqual(result[0].rank_score, 0.575)

    def test_invalid_weights_are_rejected(self):
        invalid = [(-0.1, 1.1), (math.nan, 1.0), (math.inf, 0.0), (0.5, -0.5), (True, 0.0)]
        for visual_weight, temporal_weight in invalid:
            with self.subTest(weights=(visual_weight, temporal_weight)):
                with self.assertRaises(ValueError):
                    RankingWeights(visual_weight, temporal_weight)

    def test_weights_that_do_not_sum_to_one_are_rejected(self):
        with self.assertRaises(ValueError):
            RankingWeights(0.4, 0.4)

    def test_invalid_max_distance_is_rejected(self):
        for value in (-1.0, math.nan, math.inf, -math.inf, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    rank_beat_candidates([], value, RankingWeights(0.5, 0.5))

    def test_zero_max_distance_accepts_only_zero_distance_and_scores_it_one(self):
        result = rank_beat_candidates([self.match(distance=0.0)], 0.0, RankingWeights(0.5, 0.5))

        self.assertEqual(result[0].temporal_score, 1.0)

    def test_invalid_beat_match_values_are_rejected(self):
        invalid = [
            self.match(beat_index=-1),
            self.match(beat_index=1.5),
            self.match(beat_index=True),
            self.match(beat_timestamp=-0.1),
            self.match(beat_timestamp=math.nan),
            self.match(candidate_index=-1),
            self.match(candidate_index=1.5),
            self.match(candidate_index=True),
            self.match(start=-1.0),
            self.match(start=6.0, end=6.0),
            self.match(start=math.inf),
            self.match(visual_score=-0.1),
            self.match(visual_score=1.1),
            self.match(visual_score=math.nan),
            self.match(distance=-0.1),
            self.match(distance=math.inf),
            self.match(distance=2.1),
        ]

        for beat_match in invalid:
            with self.subTest(beat_match=beat_match):
                with self.assertRaises(ValueError):
                    rank_beat_candidates([beat_match], 2.0, RankingWeights(0.5, 0.5))

    def test_wrong_input_types_are_rejected(self):
        with self.assertRaises(ValueError):
            rank_beat_candidates([object()], 2.0, RankingWeights(0.5, 0.5))
        with self.assertRaises(ValueError):
            rank_beat_candidates([self.match()], 2.0, object())
        with self.assertRaises(ValueError):
            rank_beat_candidates(None, 2.0, RankingWeights(0.5, 0.5))

    def test_duplicate_beat_candidate_identity_is_rejected(self):
        with self.assertRaises(ValueError):
            rank_beat_candidates(
                [self.match(beat_index=2, candidate_index=3), self.match(beat_index=2, candidate_index=3, distance=0.5)],
                2.0,
                RankingWeights(0.5, 0.5),
            )

    def test_multiple_candidates_for_one_beat_are_retained(self):
        matches = [
            self.match(beat_index=4, candidate_index=1, visual_score=0.6),
            self.match(beat_index=4, candidate_index=2, visual_score=0.8, distance=1.0),
            self.match(beat_index=4, candidate_index=3, visual_score=0.5, distance=0.5),
        ]

        result = rank_beat_candidates(matches, 2.0, RankingWeights(0.5, 0.5))

        self.assertEqual(len(result), 3)
        self.assertEqual({rank.candidate_index for rank in result}, {1, 2, 3})

    def test_multiple_beats_for_one_candidate_are_retained(self):
        matches = [
            self.match(beat_index=2, candidate_index=7),
            self.match(beat_index=1, candidate_index=7, beat_timestamp=4.5),
        ]

        result = rank_beat_candidates(matches, 2.0, RankingWeights(0.5, 0.5))

        self.assertEqual([rank.beat_index for rank in result], [1, 2])

    def test_output_is_sorted_by_beat_then_rank_score(self):
        matches = [
            self.match(beat_index=2, candidate_index=1, visual_score=0.9),
            self.match(beat_index=1, candidate_index=1, visual_score=0.5),
            self.match(beat_index=2, candidate_index=2, visual_score=0.6, distance=1.0),
        ]

        result = rank_beat_candidates(matches, 2.0, RankingWeights(1.0, 0.0))

        self.assertEqual(
            [(rank.beat_index, rank.candidate_index) for rank in result],
            [(1, 1), (2, 1), (2, 2)],
        )

    def test_rank_score_tie_is_broken_by_temporal_distance(self):
        matches = [
            self.match(candidate_index=1, visual_score=0.5, distance=1.0),
            self.match(candidate_index=2, visual_score=0.5, distance=0.5),
        ]

        result = rank_beat_candidates(matches, 2.0, RankingWeights(1.0, 0.0))

        self.assertEqual([rank.candidate_index for rank in result], [2, 1])

    def test_temporal_distance_tie_is_broken_by_candidate_index(self):
        matches = [
            self.match(candidate_index=9, visual_score=0.5, distance=0.5),
            self.match(candidate_index=3, visual_score=0.5, distance=0.5),
        ]

        result = rank_beat_candidates(matches, 2.0, RankingWeights(1.0, 0.0))

        self.assertEqual([rank.candidate_index for rank in result], [3, 9])

    def test_candidate_index_tie_breaking_after_equal_rank_and_distance(self):
        matches = [
            self.match(candidate_index=8, visual_score=0.5, distance=0.5),
            self.match(candidate_index=2, visual_score=0.5, distance=0.5),
        ]

        result = rank_beat_candidates(matches, 2.0, RankingWeights(0.0, 1.0))

        self.assertEqual([rank.candidate_index for rank in result], [2, 8])

    def test_empty_input_returns_empty_list(self):
        self.assertEqual(rank_beat_candidates([], 2.0, RankingWeights(0.5, 0.5)), [])

    def test_inputs_are_not_mutated(self):
        matches = [self.match(candidate_index=2, distance=0.5), self.match(candidate_index=1, distance=0.0)]
        original = list(matches)

        rank_beat_candidates(matches, 2.0, RankingWeights(0.5, 0.5))

        self.assertEqual(matches, original)

    def test_result_preserves_source_values_and_is_immutable(self):
        match = self.match(beat_index=6, beat_timestamp=8.0, candidate_index=4, start=7.0, end=9.0, visual_score=0.8, distance=0.5)

        result = rank_beat_candidates([match], 2.0, RankingWeights(0.5, 0.5))

        self.assertIsInstance(result[0], BeatCandidateRank)
        self.assertEqual(
            (
                result[0].beat_index,
                result[0].beat_timestamp,
                result[0].candidate_index,
                result[0].candidate_start_seconds,
                result[0].candidate_end_seconds,
                result[0].visual_score,
                result[0].temporal_distance_seconds,
            ),
            (6, 8.0, 4, 7.0, 9.0, 0.8, 0.5),
        )
        with self.assertRaises(AttributeError):
            result[0].rank_score = 0.0

    def test_rank_scores_remain_in_unit_interval(self):
        matches = [
            self.match(visual_score=0.0, distance=2.0),
            self.match(candidate_index=2, visual_score=1.0, distance=0.0),
        ]

        result = rank_beat_candidates(matches, 2.0, RankingWeights(0.5, 0.5))

        self.assertTrue(all(0.0 <= rank.rank_score <= 1.0 for rank in result))
        self.assertEqual([rank.rank_score for rank in result], [1.0, 0.0])


if __name__ == "__main__":
    unittest.main()
