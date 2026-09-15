import unittest

from app.candidate_windows import CandidateClip, generate_candidate_windows
from app.video_timeline import VideoTimeline


class CandidateWindowTests(unittest.TestCase):
    def timeline(self, duration):
        return VideoTimeline(
            video_file="test.mp4",
            duration_seconds=duration,
            start_seconds=0.0,
            end_seconds=duration,
        )

    def test_normal_non_overlapping_windows(self):
        result = generate_candidate_windows(self.timeline(10.0), 2.0, 2.0)

        self.assertEqual(
            result,
            [
                CandidateClip(0, 0.0, 2.0),
                CandidateClip(1, 2.0, 4.0),
                CandidateClip(2, 4.0, 6.0),
                CandidateClip(3, 6.0, 8.0),
                CandidateClip(4, 8.0, 10.0),
            ],
        )

    def test_overlapping_windows(self):
        result = generate_candidate_windows(self.timeline(10.0), 3.0, 1.0)

        self.assertEqual(
            [(clip.start_seconds, clip.end_seconds) for clip in result],
            [(index, index + 3.0) for index in range(8)],
        )

    def test_final_partial_window_is_excluded(self):
        result = generate_candidate_windows(self.timeline(9.0), 2.0, 2.0)

        self.assertEqual(result[-1], CandidateClip(3, 6.0, 8.0))
        self.assertEqual(len(result), 4)

    def test_exact_duration_video(self):
        result = generate_candidate_windows(self.timeline(10.0), 2.0, 2.0)

        self.assertEqual(result[-1].end_seconds, 10.0)

    def test_window_duration_equal_to_video_duration(self):
        result = generate_candidate_windows(self.timeline(10.0), 10.0, 1.0)

        self.assertEqual(result, [CandidateClip(0, 0.0, 10.0)])

    def test_window_duration_greater_than_video_duration(self):
        result = generate_candidate_windows(self.timeline(10.0), 10.1, 1.0)

        self.assertEqual(result, [])

    def test_stride_greater_than_window_duration(self):
        result = generate_candidate_windows(self.timeline(10.0), 2.0, 3.0)

        self.assertEqual(
            result,
            [
                CandidateClip(0, 0.0, 2.0),
                CandidateClip(1, 3.0, 5.0),
                CandidateClip(2, 6.0, 8.0),
            ],
        )

    def test_invalid_window_duration_is_rejected(self):
        for value in (0.0, -1.0):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    generate_candidate_windows(self.timeline(10.0), value, 1.0)

    def test_invalid_stride_is_rejected(self):
        for value in (0.0, -1.0):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    generate_candidate_windows(self.timeline(10.0), 2.0, value)

    def test_deterministic_ordering_and_indexing(self):
        first = generate_candidate_windows(self.timeline(10.0), 2.5, 1.25)
        second = generate_candidate_windows(self.timeline(10.0), 2.5, 1.25)

        self.assertEqual(first, second)
        self.assertEqual([clip.index for clip in first], list(range(len(first))))
        self.assertEqual(
            [clip.start_seconds for clip in first],
            sorted(clip.start_seconds for clip in first),
        )

    def test_video_timeline_is_not_mutated(self):
        timeline = self.timeline(10.0)
        original = (timeline.video_file, timeline.duration_seconds, timeline.start_seconds, timeline.end_seconds)

        generate_candidate_windows(timeline, 2.0, 1.0)

        self.assertEqual(
            (timeline.video_file, timeline.duration_seconds, timeline.start_seconds, timeline.end_seconds),
            original,
        )

    def test_floating_point_duration_boundaries(self):
        result = generate_candidate_windows(self.timeline(0.3), 0.1, 0.1)

        self.assertEqual(len(result), 3)
        self.assertEqual(result[-1].end_seconds, 0.3)
        self.assertTrue(all(clip.end_seconds <= 0.3 for clip in result))

    def test_invalid_video_timeline_is_rejected(self):
        for timeline in (None, VideoTimeline("test.mp4", 0.0, 0.0, 0.0)):
            with self.subTest(timeline=timeline):
                with self.assertRaises(ValueError):
                    generate_candidate_windows(timeline, 1.0, 1.0)


if __name__ == "__main__":
    unittest.main()
