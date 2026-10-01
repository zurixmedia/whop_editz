import math
import unittest

from app.beat_ranking import BeatCandidateRank
from app.beat_selection import BeatCandidateSet
from app.beat_decision import BeatEditDecision, DecisionConfig, make_beat_edit_decisions


class BeatDecisionTests(unittest.TestCase):
    def rank(
        self,
        beat_index=0,
        beat_timestamp=1.0,
        candidate_index=10,
        start=0.0,
        end=2.0,
        rank_score=0.9,
        distance=0.0,
        visual_score=0.8,
        temporal_score=1.0,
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

    def candidate_set(self, beat_index, beat_timestamp, *candidates):
        return BeatCandidateSet(
            beat_index=beat_index,
            beat_timestamp=beat_timestamp,
            candidates=list(candidates),
        )

    def test_one_beat_with_one_candidate(self):
        candidate = self.rank(beat_index=4, beat_timestamp=8.0, candidate_index=12)

        result = make_beat_edit_decisions([self.candidate_set(4, 8.0, candidate)], DecisionConfig(2))

        self.assertEqual(result, [BeatEditDecision(4, 8.0, 12, 0.0, 2.0, 0.9, 1, 0, 1, False)])

    def test_highest_ranked_candidate_is_selected(self):
        candidates = [
            self.rank(candidate_index=10, rank_score=0.9),
            self.rank(candidate_index=11, rank_score=0.8),
        ]

        result = make_beat_edit_decisions([self.candidate_set(0, 1.0, *candidates)], DecisionConfig(2))

        self.assertEqual(result[0].candidate_index, 10)
        self.assertEqual(result[0].selection_rank, 1)

    def test_lower_ranked_eligible_candidate_is_chosen_when_top_candidate_is_at_limit(self):
        first_beat = self.candidate_set(
            0,
            1.0,
            self.rank(beat_index=0, beat_timestamp=1.0, candidate_index=10, rank_score=0.9),
        )
        second_beat = self.candidate_set(
            1,
            2.0,
            self.rank(beat_index=1, beat_timestamp=2.0, candidate_index=10, rank_score=0.95),
            self.rank(beat_index=1, beat_timestamp=2.0, candidate_index=20, rank_score=0.8),
        )

        result = make_beat_edit_decisions([first_beat, second_beat], DecisionConfig(1))

        self.assertEqual([decision.candidate_index for decision in result], [10, 20])
        self.assertEqual(result[1].selection_rank, 2)

    def test_reuse_counts_before_and_after_selection(self):
        candidate_sets = [
            self.candidate_set(index, float(index + 1), self.rank(beat_index=index, beat_timestamp=float(index + 1)))
            for index in range(3)
        ]

        result = make_beat_edit_decisions(candidate_sets, DecisionConfig(3))

        self.assertEqual([(decision.reuse_count_before, decision.reuse_count_after) for decision in result], [(0, 1), (1, 2), (2, 3)])

    def test_reuse_limit_reached_flag(self):
        candidate_sets = [
            self.candidate_set(index, float(index + 1), self.rank(beat_index=index, beat_timestamp=float(index + 1)))
            for index in range(3)
        ]

        result = make_beat_edit_decisions(candidate_sets, DecisionConfig(2))

        self.assertEqual([decision.reuse_limit_reached for decision in result], [False, True, True])

    def test_multiple_beats_are_processed_chronologically(self):
        candidate_sets = [
            self.candidate_set(3, 4.0, self.rank(beat_index=3, beat_timestamp=4.0, candidate_index=13)),
            self.candidate_set(1, 2.0, self.rank(beat_index=1, beat_timestamp=2.0, candidate_index=11)),
            self.candidate_set(2, 3.0, self.rank(beat_index=2, beat_timestamp=3.0, candidate_index=12)),
        ]

        result = make_beat_edit_decisions(candidate_sets, DecisionConfig(1))

        self.assertEqual([decision.beat_index for decision in result], [1, 2, 3])

    def test_candidate_reuse_is_tracked_across_beats(self):
        candidate_sets = [
            self.candidate_set(index, float(index), self.rank(beat_index=index, beat_timestamp=float(index), candidate_index=10))
            for index in (1, 2, 3)
        ]

        result = make_beat_edit_decisions(candidate_sets, DecisionConfig(2))

        self.assertEqual([decision.candidate_index for decision in result], [10, 10, 10])
        self.assertEqual([decision.reuse_count_before for decision in result], [0, 1, 2])
        self.assertEqual([decision.reuse_count_after for decision in result], [1, 2, 3])
        self.assertEqual([decision.reuse_limit_reached for decision in result], [False, True, True])

    def test_maximum_reuse_one(self):
        candidate_sets = [
            self.candidate_set(index, float(index), self.rank(beat_index=index, beat_timestamp=float(index), candidate_index=10))
            for index in (1, 2)
        ]

        result = make_beat_edit_decisions(candidate_sets, DecisionConfig(1))

        self.assertEqual([decision.reuse_limit_reached for decision in result], [True, True])

    def test_maximum_reuse_greater_than_one_uses_alternate_first(self):
        candidate_sets = [
            self.candidate_set(index, float(index), self.rank(beat_index=index, beat_timestamp=float(index), candidate_index=10))
            for index in (1, 2)
        ]

        result = make_beat_edit_decisions(candidate_sets, DecisionConfig(3))

        self.assertEqual([decision.reuse_limit_reached for decision in result], [False, False])

    def test_all_candidates_at_limit_falls_back_to_highest_ranked(self):
        first = self.candidate_set(
            0,
            1.0,
            self.rank(beat_index=0, beat_timestamp=1.0, candidate_index=10, rank_score=0.9),
            self.rank(beat_index=0, beat_timestamp=1.0, candidate_index=20, rank_score=0.8),
        )
        second = self.candidate_set(
            1,
            2.0,
            self.rank(beat_index=1, beat_timestamp=2.0, candidate_index=10, rank_score=0.9),
            self.rank(beat_index=1, beat_timestamp=2.0, candidate_index=20, rank_score=0.8),
        )
        third = self.candidate_set(
            2,
            3.0,
            self.rank(beat_index=2, beat_timestamp=3.0, candidate_index=10, rank_score=0.95),
            self.rank(beat_index=2, beat_timestamp=3.0, candidate_index=20, rank_score=0.9),
        )

        result = make_beat_edit_decisions([first, second, third], DecisionConfig(1))

        self.assertEqual(result[2].candidate_index, 10)
        self.assertEqual(result[2].selection_rank, 1)
        self.assertEqual((result[2].reuse_count_before, result[2].reuse_count_after), (1, 2))
        self.assertTrue(result[2].reuse_limit_reached)

    def test_fallback_records_reuse_limit_state_when_every_candidate_is_exhausted(self):
        candidate = self.rank(beat_index=2, beat_timestamp=3.0, candidate_index=10)
        other = self.rank(beat_index=2, beat_timestamp=3.0, candidate_index=20, rank_score=0.8)
        candidate_sets = [
            self.candidate_set(
                0,
                1.0,
                self.rank(beat_index=0, beat_timestamp=1.0, candidate_index=10),
                self.rank(beat_index=0, beat_timestamp=1.0, candidate_index=20, rank_score=0.8),
            ),
            self.candidate_set(
                1,
                2.0,
                self.rank(beat_index=1, beat_timestamp=2.0, candidate_index=10),
                self.rank(beat_index=1, beat_timestamp=2.0, candidate_index=20, rank_score=0.8),
            ),
            self.candidate_set(2, 3.0, candidate, other),
        ]

        result = make_beat_edit_decisions(candidate_sets, DecisionConfig(1))

        self.assertEqual(result[2].candidate_index, 10)
        self.assertEqual(result[2].selection_rank, 1)
        self.assertEqual(result[2].reuse_count_before, 1)
        self.assertEqual(result[2].reuse_count_after, 2)
        self.assertTrue(result[2].reuse_limit_reached)

    def test_empty_input_returns_empty_list(self):
        self.assertEqual(make_beat_edit_decisions([], DecisionConfig(1)), [])

    def test_invalid_config_values_are_rejected(self):
        for value in (0, -1, 1.5, True, math.inf, "2"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    DecisionConfig(value)

    def test_wrong_config_type_is_rejected(self):
        with self.assertRaises(ValueError):
            make_beat_edit_decisions([], object())

    def test_wrong_candidate_set_inputs_are_rejected(self):
        for candidate_sets in (None, object(), "invalid", [object()]):
            with self.subTest(candidate_sets=candidate_sets):
                with self.assertRaises(ValueError):
                    make_beat_edit_decisions(candidate_sets, DecisionConfig(1))

    def test_empty_candidate_set_is_rejected(self):
        with self.assertRaises(ValueError):
            make_beat_edit_decisions([BeatCandidateSet(0, 1.0, [])], DecisionConfig(1))

    def test_duplicate_beat_indices_are_rejected(self):
        candidate_sets = [
            self.candidate_set(1, 2.0, self.rank(beat_index=1, beat_timestamp=2.0, candidate_index=10)),
            self.candidate_set(1, 2.0, self.rank(beat_index=1, beat_timestamp=2.0, candidate_index=11)),
        ]

        with self.assertRaises(ValueError):
            make_beat_edit_decisions(candidate_sets, DecisionConfig(1))

    def test_invalid_candidate_data_is_rejected(self):
        invalid_ranks = [
            self.rank(beat_index=-1),
            self.rank(beat_index=1.5),
            self.rank(beat_timestamp=-1.0),
            self.rank(beat_timestamp=math.nan),
            self.rank(candidate_index=-1),
            self.rank(candidate_index=1.5),
            self.rank(start=-1.0),
            self.rank(start=2.0, end=2.0),
            self.rank(start=math.inf),
            self.rank(rank_score=-0.1),
            self.rank(rank_score=1.1),
            self.rank(rank_score=math.nan),
            self.rank(distance=-0.1),
            self.rank(temporal_score=math.nan),
            self.rank(visual_score=math.inf),
        ]

        for candidate in invalid_ranks:
            with self.subTest(candidate=candidate):
                with self.assertRaises(ValueError):
                    make_beat_edit_decisions([self.candidate_set(0, 1.0, candidate)], DecisionConfig(1))

    def test_beat_set_identity_and_timestamp_must_match_candidate_ranks(self):
        invalid_sets = [
            BeatCandidateSet(0, 1.0, [self.rank(beat_index=1, beat_timestamp=1.0)]),
            BeatCandidateSet(0, 1.0, [self.rank(beat_index=0, beat_timestamp=2.0)]),
            BeatCandidateSet(-1, 1.0, [self.rank(beat_index=-1, beat_timestamp=1.0)]),
            BeatCandidateSet(0, math.inf, [self.rank(beat_index=0, beat_timestamp=math.inf)]),
        ]

        for candidate_set in invalid_sets:
            with self.subTest(candidate_set=candidate_set):
                with self.assertRaises(ValueError):
                    make_beat_edit_decisions([candidate_set], DecisionConfig(1))

    def test_input_candidate_sets_and_candidates_are_not_mutated(self):
        candidates = [
            self.rank(candidate_index=11, rank_score=0.8),
            self.rank(candidate_index=10, rank_score=0.9),
        ]
        candidate_set = self.candidate_set(0, 1.0, *candidates)
        original_set_candidates = list(candidate_set.candidates)

        make_beat_edit_decisions([candidate_set], DecisionConfig(1))

        self.assertEqual(candidate_set.candidates, original_set_candidates)
        self.assertEqual(candidates, original_set_candidates)

    def test_repeated_identical_inputs_produce_identical_decisions(self):
        candidate_sets = [
            self.candidate_set(index, float(index + 1), self.rank(beat_index=index, beat_timestamp=float(index + 1)))
            for index in (1, 0, 2)
        ]

        first = make_beat_edit_decisions(candidate_sets, DecisionConfig(2))
        second = make_beat_edit_decisions(candidate_sets, DecisionConfig(2))

        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
