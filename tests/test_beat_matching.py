import math
import unittest

from app.beat_timeline import Beat, BeatTimeline
from app.candidate_scoring import CandidateScore, ScoringWeights
from app.beat_matching import BeatMatch, match_beats_to_candidates


class BeatMatchingTests(unittest.TestCase):
    def candidate(self, index, start, end, score=0.5):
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

    def timeline(self, beats):
        return BeatTimeline(
            audio_file="source.wav",
            duration_seconds=max((beat for beat in beats), default=0.0) + 1.0,
            tempo_bpm=120.0,
            beats=[Beat(index=index, timestamp=value) for index, value in enumerate(beats)],
        )

    def test_beat_inside_candidate_window_distance_zero(self):
        timeline = self.timeline([11.0])
        candidates = [self.candidate(1, 10.0, 12.0, 0.9)]

        result = match_beats_to_candidates(timeline, candidates, 5.0)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].temporal_distance_seconds, 0.0)

    def test_beat_before_candidate_distance_is_correct(self):
        timeline = self.timeline([8.5])
        candidates = [self.candidate(2, 10.0, 12.0, 0.8)]

        result = match_beats_to_candidates(timeline, candidates, 5.0)

        self.assertEqual(len(result), 1)
        self.assertAlmostEqual(result[0].temporal_distance_seconds, 1.5)

    def test_beat_after_candidate_distance_is_correct(self):
        timeline = self.timeline([13.0])
        candidates = [self.candidate(3, 10.0, 12.0, 0.7)]

        result = match_beats_to_candidates(timeline, candidates, 5.0)

        self.assertEqual(len(result), 1)
        self.assertAlmostEqual(result[0].temporal_distance_seconds, 1.0)

    def test_candidate_exactly_at_max_distance_is_included(self):
        timeline = self.timeline([3.0])
        candidates = [self.candidate(4, 0.0, 2.0, 0.6)]

        result = match_beats_to_candidates(timeline, candidates, 1.0)

        self.assertEqual(len(result), 1)
        self.assertAlmostEqual(result[0].temporal_distance_seconds, 1.0)

    def test_candidate_just_beyond_max_distance_is_excluded(self):
        timeline = self.timeline([3.1])
        candidates = [self.candidate(5, 0.0, 2.0, 0.5)]

        result = match_beats_to_candidates(timeline, candidates, 1.0)

        self.assertEqual(result, [])

    def test_multiple_candidates_for_one_beat(self):
        timeline = self.timeline([5.0])
        candidates = [
            self.candidate(10, 3.0, 6.0, 0.4),
            self.candidate(11, 4.0, 8.0, 0.9),
        ]

        result = match_beats_to_candidates(timeline, candidates, 5.0)

        self.assertEqual([match.candidate_index for match in result], [11, 10])

    def test_multiple_beats_for_one_candidate(self):
        timeline = self.timeline([9.5, 10.5, 13.0])
        candidates = [self.candidate(20, 10.0, 12.0, 0.75)]

        result = match_beats_to_candidates(timeline, candidates, 2.0)

        self.assertEqual([match.beat_index for match in result], [0, 1, 2])

    def test_beat_with_no_matching_candidates(self):
        timeline = self.timeline([20.0])
        candidates = [self.candidate(1, 0.0, 2.0, 0.5)]

        result = match_beats_to_candidates(timeline, candidates, 2.0)

        self.assertEqual(result, [])

    def test_empty_candidate_input(self):
        result = match_beats_to_candidates(self.timeline([1.0]), [], 2.0)

        self.assertEqual(result, [])

    def test_empty_beat_input(self):
        timeline = BeatTimeline(
            audio_file="source.wav",
            duration_seconds=0.0,
            tempo_bpm=120.0,
            beats=[],
        )

        result = match_beats_to_candidates(timeline, [self.candidate(1, 0.0, 1.0, 0.3)], 2.0)

        self.assertEqual(result, [])

    def test_deterministic_ordering(self):
        timeline = self.timeline([10.0, 15.0])
        candidates = [
            self.candidate(3, 9.0, 11.0, 0.9),
            self.candidate(2, 13.0, 16.0, 0.8),
        ]

        result = match_beats_to_candidates(timeline, candidates, 5.0)

        self.assertEqual(
            [(match.beat_index, match.candidate_index) for match in result],
            [(0, 3), (0, 2), (1, 2), (1, 3)],
        )

    def test_candidate_score_tie_breaking(self):
        timeline = self.timeline([5.0])
        candidates = [
            self.candidate(8, 3.0, 7.0, 0.5),
            self.candidate(9, 8.0, 12.0, 0.5),
        ]

        result = match_beats_to_candidates(timeline, candidates, 5.0)

        self.assertEqual([match.candidate_index for match in result], [8, 9])

    def test_candidate_index_tie_breaking(self):
        timeline = self.timeline([5.0])
        candidates = [
            self.candidate(9, 3.0, 7.0, 0.9),
            self.candidate(8, 3.0, 7.0, 0.9),
        ]

        result = match_beats_to_candidates(timeline, candidates, 5.0)

        self.assertEqual([match.candidate_index for match in result], [8, 9])

    def test_duplicate_candidate_identity(self):
        timeline = self.timeline([5.0])
        candidates = [self.candidate(1, 0.0, 2.0, 0.9), self.candidate(1, 4.0, 6.0, 0.8)]

        with self.assertRaises(ValueError):
            match_beats_to_candidates(timeline, candidates, 5.0)

    def test_invalid_max_distance(self):
        timeline = self.timeline([1.0])
        candidates = [self.candidate(1, 0.0, 2.0, 0.5)]

        for value in (-1.0, math.nan, math.inf, -math.inf, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    match_beats_to_candidates(timeline, candidates, value)

    def test_invalid_candidate_score(self):
        timeline = self.timeline([1.0])
        for value in (-0.1, 1.1, math.nan, math.inf, -math.inf):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    match_beats_to_candidates(timeline, [self.candidate(1, 0.0, 2.0, value)], 2.0)

    def test_invalid_candidate_timing(self):
        timeline = self.timeline([1.0])
        invalid = [
            self.candidate(1, -1.0, 2.0, 0.5),
            self.candidate(2, 2.0, 2.0, 0.5),
            self.candidate(3, 3.0, 2.0, 0.5),
            self.candidate(4, math.nan, 4.0, 0.5),
        ]

        for candidate in invalid:
            with self.subTest(candidate=candidate):
                with self.assertRaises(ValueError):
                    match_beats_to_candidates(timeline, [candidate], 2.0)

    def test_input_objects_are_not_mutated(self):
        timeline = self.timeline([5.0, 10.0])
        candidates = [self.candidate(2, 0.0, 2.0, 0.7), self.candidate(1, 8.0, 12.0, 0.9)]
        original_timeline = BeatTimeline(
            audio_file=timeline.audio_file,
            duration_seconds=timeline.duration_seconds,
            tempo_bpm=timeline.tempo_bpm,
            beats=[Beat(index=beat.index, timestamp=beat.timestamp) for beat in timeline.beats],
        )
        original_candidates = [
            CandidateScore(
                candidate_index=candidate.candidate_index,
                start_seconds=candidate.start_seconds,
                end_seconds=candidate.end_seconds,
                motion=candidate.motion,
                brightness=candidate.brightness,
                sharpness=candidate.sharpness,
                weights=candidate.weights,
                score=candidate.score,
            )
            for candidate in candidates
        ]

        match_beats_to_candidates(timeline, candidates, 2.0)

        self.assertEqual(timeline, original_timeline)
        self.assertEqual(candidates, original_candidates)


if __name__ == "__main__":
    unittest.main()
