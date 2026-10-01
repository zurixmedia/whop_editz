import math
import unittest

from app.beat_ranking import BeatCandidateRank
from app.beat_selection import BeatCandidateSet, select_beat_candidates


class BeatSelectionTests(unittest.TestCase):
    def rank(
        self,
        beat_index=0,
        beat_timestamp=5.0,
        candidate_index=1,
        start=4.0,
        end=6.0,
        visual_score=0.8,
        distance=0.0,
        temporal_score=1.0,
        rank_score=0.9,
    ):
        return BeatCandidateRank(
            beat_index=beat_index,
            beat_timestamp=beat_timestamp,
            candidate_index=candidate_index,
            candidate_start_seconds=start,
            candidate_end_seconds=end,
            visual_score=visual_score,
            temporal_distance_seconds=distance,
            temporal_score=temporal_score,
            rank_score=rank_score,
        )

    def test_one_beat_with_one_candidate(self):
        ranked = [self.rank(beat_index=3, beat_timestamp=8.0, candidate_index=7)]

        result = select_beat_candidates(ranked, 2)

        self.assertEqual(len(result), 1)
        self.assertIsInstance(result[0], BeatCandidateSet)
        self.assertEqual(result[0].beat_index, 3)
        self.assertEqual(result[0].beat_timestamp, 8.0)
        self.assertEqual(result[0].candidates, ranked)

    def test_one_beat_with_multiple_candidates(self):
        ranked = [
            self.rank(candidate_index=1, rank_score=0.9),
            self.rank(candidate_index=2, rank_score=0.8),
            self.rank(candidate_index=3, rank_score=0.7),
        ]

        result = select_beat_candidates(ranked, 5)

        self.assertEqual(len(result[0].candidates), 3)

    def test_candidate_count_is_truncated_to_maximum(self):
        ranked = [self.rank(candidate_index=index, rank_score=score) for index, score in enumerate((0.9, 0.82, 0.77, 0.6))]

        result = select_beat_candidates(ranked, 3)

        self.assertEqual([candidate.rank_score for candidate in result[0].candidates], [0.9, 0.82, 0.77])

    def test_fewer_candidates_than_maximum_are_retained(self):
        ranked = [self.rank(candidate_index=1), self.rank(candidate_index=2, rank_score=0.7)]

        result = select_beat_candidates(ranked, 4)

        self.assertEqual(len(result[0].candidates), 2)

    def test_multiple_beats_are_grouped_separately(self):
        ranked = [
            self.rank(beat_index=2, beat_timestamp=9.0, candidate_index=4),
            self.rank(beat_index=1, beat_timestamp=4.0, candidate_index=4),
        ]

        result = select_beat_candidates(ranked, 2)

        self.assertEqual([beat_set.beat_index for beat_set in result], [1, 2])
        self.assertEqual([beat_set.beat_timestamp for beat_set in result], [4.0, 9.0])

    def test_beat_ordering_is_ascending(self):
        ranked = [
            self.rank(beat_index=5, beat_timestamp=10.0),
            self.rank(beat_index=1, beat_timestamp=2.0, candidate_index=2),
            self.rank(beat_index=3, beat_timestamp=6.0, candidate_index=3),
        ]

        result = select_beat_candidates(ranked, 2)

        self.assertEqual([beat_set.beat_index for beat_set in result], [1, 3, 5])

    def test_candidates_are_sorted_by_stage_26_ranking_order(self):
        ranked = [
            self.rank(candidate_index=1, rank_score=0.7, distance=0.1),
            self.rank(candidate_index=2, rank_score=0.9, distance=0.8),
            self.rank(candidate_index=3, rank_score=0.8, distance=0.2),
        ]

        result = select_beat_candidates(ranked, 3)

        self.assertEqual([candidate.candidate_index for candidate in result[0].candidates], [2, 3, 1])

    def test_rank_score_tie_is_broken_by_temporal_distance(self):
        ranked = [
            self.rank(candidate_index=1, rank_score=0.8, distance=0.5),
            self.rank(candidate_index=2, rank_score=0.8, distance=0.2),
        ]

        result = select_beat_candidates(ranked, 2)

        self.assertEqual([candidate.candidate_index for candidate in result[0].candidates], [2, 1])

    def test_temporal_distance_tie_is_broken_by_candidate_index(self):
        ranked = [
            self.rank(candidate_index=8, rank_score=0.7, distance=0.3),
            self.rank(candidate_index=3, rank_score=0.7, distance=0.3),
        ]

        result = select_beat_candidates(ranked, 2)

        self.assertEqual([candidate.candidate_index for candidate in result[0].candidates], [3, 8])

    def test_candidate_index_tie_handling(self):
        ranked = [
            self.rank(candidate_index=9, rank_score=0.7, distance=0.3),
            self.rank(candidate_index=2, rank_score=0.7, distance=0.3),
        ]

        result = select_beat_candidates(ranked, 2)

        self.assertEqual([candidate.candidate_index for candidate in result[0].candidates], [2, 9])

    def test_candidate_reuse_across_beats_is_allowed(self):
        ranked = [
            self.rank(beat_index=1, beat_timestamp=3.0, candidate_index=10),
            self.rank(beat_index=2, beat_timestamp=5.0, candidate_index=10),
            self.rank(beat_index=3, beat_timestamp=7.0, candidate_index=12),
        ]

        result = select_beat_candidates(ranked, 1)

        self.assertEqual(
            [(beat_set.beat_index, beat_set.candidates[0].candidate_index) for beat_set in result],
            [(1, 10), (2, 10), (3, 12)],
        )

    def test_empty_input_returns_empty_list(self):
        self.assertEqual(select_beat_candidates([], 1), [])

    def test_invalid_maximum_count_is_rejected(self):
        for count in (0, -1, 1.5, True):
            with self.subTest(count=count):
                with self.assertRaises(ValueError):
                    select_beat_candidates([], count)

    def test_invalid_rank_record_types_are_rejected(self):
        for ranked in (None, object(), "not ranks", [object()]):
            with self.subTest(ranked=ranked):
                with self.assertRaises(ValueError):
                    select_beat_candidates(ranked, 1)

    def test_invalid_rank_values_are_rejected(self):
        invalid = [
            self.rank(beat_index=-1),
            self.rank(beat_index=math.inf),
            self.rank(beat_index=True),
            self.rank(beat_timestamp=-1.0),
            self.rank(beat_timestamp=math.nan),
            self.rank(candidate_index=-1),
            self.rank(candidate_index=math.nan),
            self.rank(candidate_index=True),
            self.rank(start=-1.0),
            self.rank(start=6.0, end=6.0),
            self.rank(start=math.inf),
            self.rank(visual_score=-0.1),
            self.rank(visual_score=1.1),
            self.rank(visual_score=math.nan),
            self.rank(temporal_score=-0.1),
            self.rank(temporal_score=1.1),
            self.rank(temporal_score=math.inf),
            self.rank(distance=-0.1),
            self.rank(distance=math.nan),
            self.rank(rank_score=-0.1),
            self.rank(rank_score=1.1),
            self.rank(rank_score=math.inf),
        ]

        for candidate in invalid:
            with self.subTest(candidate=candidate):
                with self.assertRaises(ValueError):
                    select_beat_candidates([candidate], 1)

    def test_duplicate_beat_candidate_identity_is_rejected(self):
        ranked = [
            self.rank(beat_index=2, candidate_index=3),
            self.rank(beat_index=2, candidate_index=3, rank_score=0.8),
        ]

        with self.assertRaises(ValueError):
            select_beat_candidates(ranked, 2)

    def test_beat_timestamp_must_be_consistent_within_group(self):
        ranked = [
            self.rank(beat_index=2, beat_timestamp=5.0, candidate_index=1),
            self.rank(beat_index=2, beat_timestamp=5.1, candidate_index=2),
        ]

        with self.assertRaises(ValueError):
            select_beat_candidates(ranked, 2)

    def test_input_objects_and_order_are_not_mutated(self):
        ranked = [
            self.rank(candidate_index=2, rank_score=0.8),
            self.rank(candidate_index=1, rank_score=0.9),
        ]
        original = list(ranked)

        select_beat_candidates(ranked, 1)

        self.assertEqual(ranked, original)

    def test_results_contain_only_candidates_within_limit(self):
        ranked = [self.rank(candidate_index=index, rank_score=score) for index, score in enumerate((0.9, 0.8, 0.7, 0.6))]

        result = select_beat_candidates(ranked, 2)

        self.assertEqual([candidate.candidate_index for candidate in result[0].candidates], [0, 1])
        self.assertTrue(all(len(beat_set.candidates) <= 2 for beat_set in result))

    def test_output_is_deterministic(self):
        ranked = [
            self.rank(beat_index=2, beat_timestamp=8.0, candidate_index=5, rank_score=0.7),
            self.rank(beat_index=1, beat_timestamp=4.0, candidate_index=2, rank_score=0.8),
            self.rank(beat_index=2, beat_timestamp=8.0, candidate_index=3, rank_score=0.9),
        ]

        first = select_beat_candidates(ranked, 2)
        second = select_beat_candidates(ranked, 2)

        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
