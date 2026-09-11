import unittest
from pathlib import Path
import tempfile

from app.beat_detector import analyze_beats
from app.beat_detector import BeatAnalysisResult
from app.beat_timeline import Beat, BeatTimeline, build_beat_timeline, get_beat_intervals
from app.ffmpeg import run_ffmpeg_version
from app.audio_inspector import inspect_audio_file
from app.video_inspector import inspect_video_file
from app.video_timeline import build_video_timeline


AUDIO_PATH = Path(__file__).resolve().parent.parent / "assets" / "audio" / "dreams.mp3"
VIDEO_PATH = Path(__file__).resolve().parent.parent / "assets" / "video" / "Hannah & Garrett _ Off campus Scenepack 4k.mp4"


class FFmpegIntegrationTests(unittest.TestCase):
    def test_ffmpeg_version_command_succeeds(self):
        result = run_ffmpeg_version()

        self.assertTrue(result.available)
        self.assertTrue(result.succeeded)
        self.assertEqual(result.returncode, 0)
        self.assertIn("ffmpeg version", result.output.lower())

    def test_missing_ffmpeg_is_handled_gracefully(self):
        result = run_ffmpeg_version("definitely-missing-ffmpeg-executable")

        self.assertFalse(result.available)
        self.assertFalse(result.succeeded)
        self.assertIsNone(result.returncode)
        self.assertIn("not found", result.error.lower())


class AudioInspectionTests(unittest.TestCase):
    def test_ffprobe_version_command_is_available(self):
        result = inspect_audio_file(AUDIO_PATH)

        self.assertTrue(result.ffprobe_available)

    def test_real_audio_file_is_inspected(self):
        result = inspect_audio_file(AUDIO_PATH)

        self.assertTrue(result.success)
        self.assertTrue(result.audio_file_found)
        self.assertIsNotNone(result.metadata)

    def test_audio_metadata_contains_basic_fields(self):
        result = inspect_audio_file(AUDIO_PATH)

        self.assertIsNotNone(result.metadata)
        metadata = result.metadata
        self.assertEqual(metadata.filename, "dreams.mp3")
        self.assertIsNotNone(metadata.format_name)
        self.assertIsNotNone(metadata.duration_seconds)
        self.assertIsNotNone(metadata.codec)
        self.assertIsNotNone(metadata.sample_rate)
        self.assertIsNotNone(metadata.channels)

    def test_missing_audio_file_is_handled_gracefully(self):
        result = inspect_audio_file(Path("assets/audio/missing.mp3"))

        self.assertFalse(result.success)
        self.assertFalse(result.audio_file_found)
        self.assertIn("not found", result.error.lower())

    def test_missing_ffprobe_is_handled_gracefully(self):
        result = inspect_audio_file(AUDIO_PATH, "definitely-missing-ffprobe-executable")

        self.assertFalse(result.success)
        self.assertTrue(result.audio_file_found)
        self.assertFalse(result.ffprobe_available)
        self.assertIn("not found", result.error.lower())


class BeatDetectionTests(unittest.TestCase):
    def test_real_audio_file_is_analyzed(self):
        result = analyze_beats(AUDIO_PATH)

        self.assertTrue(result.success)
        self.assertGreater(result.beat_count, 0)

    def test_beat_analysis_returns_tempo_and_timestamps(self):
        result = analyze_beats(AUDIO_PATH)

        self.assertIsNotNone(result.tempo_bpm)
        self.assertGreater(result.tempo_bpm, 0)
        self.assertGreater(len(result.beat_times), 0)
        self.assertEqual(result.beat_count, len(result.beat_times))

    def test_beat_timestamps_are_numeric_and_ordered(self):
        result = analyze_beats(AUDIO_PATH)
        inspection = inspect_audio_file(AUDIO_PATH)

        self.assertTrue(all(isinstance(timestamp, float) for timestamp in result.beat_times))
        self.assertTrue(all(timestamp >= 0 for timestamp in result.beat_times))
        self.assertEqual(result.beat_times, sorted(result.beat_times))
        self.assertIsNotNone(inspection.metadata)
        self.assertLessEqual(max(result.beat_times), inspection.metadata.duration_seconds)

    def test_missing_audio_is_handled_gracefully(self):
        result = analyze_beats(Path("assets/audio/missing.mp3"))

        self.assertFalse(result.success)
        self.assertEqual(result.beat_count, 0)
        self.assertIn("not found", result.error.lower())

    def test_invalid_audio_is_handled_gracefully(self):
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as temporary_file:
            temporary_file.write(b"not a valid audio file")
            invalid_audio_path = Path(temporary_file.name)

        try:
            result = analyze_beats(invalid_audio_path)
        finally:
            invalid_audio_path.unlink()

        self.assertFalse(result.success)
        self.assertEqual(result.beat_count, 0)
        self.assertIn("failed", result.error.lower())


class VideoInspectionTests(unittest.TestCase):
    def test_real_video_file_is_inspected(self):
        result = inspect_video_file(VIDEO_PATH)

        self.assertTrue(result.success)
        self.assertTrue(result.video_file_found)
        self.assertIsNotNone(result.metadata)
        self.assertEqual(result.metadata.filename, VIDEO_PATH.name)
        self.assertIsNotNone(result.metadata.duration_seconds)
        self.assertIsNotNone(result.metadata.width)
        self.assertIsNotNone(result.metadata.height)
        self.assertIsNotNone(result.metadata.frame_rate)
        self.assertIsNotNone(result.metadata.video_codec)
        self.assertIsNotNone(result.metadata.pixel_format)
        self.assertIsInstance(result.metadata.has_audio, bool)

    def test_video_dimensions_are_positive_integers(self):
        result = inspect_video_file(VIDEO_PATH)

        self.assertTrue(result.success)
        self.assertGreater(result.metadata.width, 0)
        self.assertGreater(result.metadata.height, 0)

    def test_frame_rate_is_numeric_and_positive_when_available(self):
        result = inspect_video_file(VIDEO_PATH)

        self.assertTrue(result.success)
        self.assertIsNotNone(result.metadata.frame_rate)
        self.assertGreater(result.metadata.frame_rate, 0)

    def test_audio_detection_is_a_boolean(self):
        result = inspect_video_file(VIDEO_PATH)

        self.assertTrue(result.success)
        self.assertIsInstance(result.metadata.has_audio, bool)

    def test_missing_video_is_handled_gracefully(self):
        result = inspect_video_file(Path("assets/video/missing.mp4"))

        self.assertFalse(result.success)
        self.assertFalse(result.video_file_found)
        self.assertIn("not found", result.error.lower())

    def test_missing_ffprobe_is_handled_gracefully(self):
        result = inspect_video_file(VIDEO_PATH, "definitely-missing-ffprobe-executable")

        self.assertFalse(result.success)
        self.assertTrue(result.video_file_found)
        self.assertFalse(result.ffprobe_available)
        self.assertIn("not found", result.error.lower())

    def test_invalid_video_is_handled_gracefully(self):
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as temporary_file:
            temporary_file.write(b"not a valid video file")
            invalid_video_path = Path(temporary_file.name)

        try:
            result = inspect_video_file(invalid_video_path)
        finally:
            invalid_video_path.unlink()

        self.assertFalse(result.success)
        self.assertTrue(result.video_file_found)
        self.assertIn("video", result.error.lower())


class VideoTimelineTests(unittest.TestCase):
    def test_real_video_timeline_builds_from_inspection(self):
        inspection = inspect_video_file(VIDEO_PATH)

        self.assertTrue(inspection.success)
        timeline = build_video_timeline(inspection)

        self.assertEqual(timeline.start_seconds, 0.0)
        self.assertEqual(timeline.end_seconds, inspection.metadata.duration_seconds)
        self.assertEqual(timeline.duration_seconds, inspection.metadata.duration_seconds)
        self.assertGreater(timeline.duration_seconds, 0)

    def test_start_is_zero(self):
        inspection = inspect_video_file(VIDEO_PATH)
        timeline = build_video_timeline(inspection)

        self.assertEqual(timeline.start_seconds, 0.0)

    def test_end_matches_duration(self):
        inspection = inspect_video_file(VIDEO_PATH)
        timeline = build_video_timeline(inspection)

        self.assertEqual(timeline.end_seconds, timeline.duration_seconds)

    def test_duration_is_positive(self):
        inspection = inspect_video_file(VIDEO_PATH)
        timeline = build_video_timeline(inspection)

        self.assertGreater(timeline.duration_seconds, 0)

    def test_failed_inspection_result_is_rejected(self):
        failed = inspect_video_file(Path("assets/video/missing.mp4"))

        with self.assertRaises(ValueError):
            build_video_timeline(failed)

    def test_missing_metadata_is_rejected(self):
        failed = inspect_video_file(VIDEO_PATH)
        failed.metadata = None

        with self.assertRaises(ValueError):
            build_video_timeline(failed)

    def test_missing_duration_is_rejected(self):
        inspection = inspect_video_file(VIDEO_PATH)
        inspection.metadata.duration_seconds = None

        with self.assertRaises(ValueError):
            build_video_timeline(inspection)

    def test_zero_duration_is_rejected(self):
        inspection = inspect_video_file(VIDEO_PATH)
        inspection.metadata.duration_seconds = 0.0

        with self.assertRaises(ValueError):
            build_video_timeline(inspection)

    def test_negative_duration_is_rejected(self):
        inspection = inspect_video_file(VIDEO_PATH)
        inspection.metadata.duration_seconds = -1.0

        with self.assertRaises(ValueError):
            build_video_timeline(inspection)

    def test_non_finite_duration_is_rejected(self):
        inspection = inspect_video_file(VIDEO_PATH)
        inspection.metadata.duration_seconds = float("nan")

        with self.assertRaises(ValueError):
            build_video_timeline(inspection)

        inspection.metadata.duration_seconds = float("inf")

        with self.assertRaises(ValueError):
            build_video_timeline(inspection)


class BeatTimelineTests(unittest.TestCase):
    def test_real_beat_analysis_builds_timeline(self):
        analysis = analyze_beats(AUDIO_PATH)
        inspection = inspect_audio_file(AUDIO_PATH)
        duration = inspection.metadata.duration_seconds if inspection.metadata else None

        timeline = build_beat_timeline(analysis, duration)

        self.assertGreater(len(timeline.beats), 0)
        self.assertEqual(len(timeline.beats), analysis.beat_count)
        self.assertEqual(timeline.beats[0].timestamp, analysis.beat_times[0])
        self.assertEqual([beat.index for beat in timeline.beats], list(range(analysis.beat_count)))

    def test_timeline_preserves_timestamps_and_order(self):
        analysis = BeatAnalysisResult(
            success=True,
            audio_file="test.mp3",
            tempo_bpm=120.0,
            beat_times=[0.5, 1.0, 1.75],
            beat_count=3,
            error="",
        )

        timeline = build_beat_timeline(analysis, 2.0)

        self.assertEqual([beat.timestamp for beat in timeline.beats], analysis.beat_times)
        self.assertEqual(
            [beat.timestamp for beat in timeline.beats],
            sorted(beat.timestamp for beat in timeline.beats),
        )

    def test_beat_intervals_cover_only_consecutive_beats(self):
        timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=2.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 0.5), Beat(1, 1.0), Beat(2, 1.75)],
        )

        intervals = get_beat_intervals(timeline)

        self.assertEqual(len(intervals), len(timeline.beats) - 1)
        self.assertTrue(all(isinstance(interval, float) for interval in intervals))
        self.assertTrue(all(interval >= 0 for interval in intervals))
        self.assertAlmostEqual(intervals[0], 1.0 - 0.5)
        self.assertEqual(len(intervals), 2)

    def test_invalid_timestamps_are_rejected(self):
        for timestamps in ([-0.1, 0.5], [1.0, 0.5]):
            analysis = BeatAnalysisResult(
                success=True,
                audio_file="test.mp3",
                tempo_bpm=120.0,
                beat_times=timestamps,
                beat_count=len(timestamps),
                error="",
            )

            with self.assertRaises(ValueError):
                build_beat_timeline(analysis)

    def test_empty_beats_and_negative_duration_are_rejected(self):
        empty_analysis = BeatAnalysisResult(
            success=True,
            audio_file="test.mp3",
            tempo_bpm=None,
            beat_times=[],
            beat_count=0,
            error="",
        )
        with self.assertRaises(ValueError):
            build_beat_timeline(empty_analysis)

        valid_analysis = BeatAnalysisResult(
            success=True,
            audio_file="test.mp3",
            tempo_bpm=120.0,
            beat_times=[0.5],
            beat_count=1,
            error="",
        )
        with self.assertRaises(ValueError):
            build_beat_timeline(valid_analysis, -1.0)


if __name__ == "__main__":
    unittest.main()