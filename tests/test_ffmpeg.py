import unittest
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

from app.beat_detector import analyze_beats
from app.beat_detector import BeatAnalysisResult
from app.beat_timeline import Beat, BeatTimeline, build_beat_timeline, get_beat_intervals
from app.ffmpeg import run_ffmpeg_version
from app.ffmpeg import FFmpegResult
from app.audio_inspector import inspect_audio_file
from app.video_inspector import inspect_video_file
from app.video_inspector import validate_video_decodes
from app.video_timeline import build_video_timeline
from app.timeline_alignment import align_beats_to_video
from app.edit_plan import build_edit_plan
from app.edit_plan import EditSegment
from app.clip_extractor import extract_clip
from app.edit_plan import EditPlan
from app.batch_extractor import extract_plan_clips
from app.clip_assembler import assemble_clips
from app.final_renderer import render_final_video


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


class VideoDecodeValidationTests(unittest.TestCase):
    def test_real_video_decodes_into_frames(self):
        result = validate_video_decodes(VIDEO_PATH)

        self.assertTrue(result.success)
        self.assertTrue(result.ffmpeg_available)
        self.assertGreaterEqual(result.decoded_frames, 1)
        self.assertIn("frame", result.error.lower())

    def test_missing_video_is_rejected_before_decode(self):
        result = validate_video_decodes(Path("assets/video/missing.mp4"))

        self.assertFalse(result.success)
        self.assertFalse(result.video_file_found)
        self.assertIn("not found", result.error.lower())

    def test_missing_ffmpeg_is_handled_gracefully(self):
        result = validate_video_decodes(VIDEO_PATH, "definitely-missing-ffmpeg-executable")

        self.assertFalse(result.success)
        self.assertTrue(result.video_file_found)
        self.assertFalse(result.ffmpeg_available)
        self.assertIn("not found", result.error.lower())

    def test_successful_ffmpeg_without_reported_frames_fails(self):
        with tempfile.NamedTemporaryFile(suffix=".mp4") as temporary_file:
            with patch("app.video_inspector.shutil.which", return_value="ffmpeg.exe"):
                with patch(
                    "app.video_inspector.subprocess.run",
                    return_value=subprocess.CompletedProcess(
                        args=["ffmpeg.exe"],
                        returncode=0,
                        stdout="progress=end\n",
                        stderr="",
                    ),
                ):
                    result = validate_video_decodes(temporary_file.name)

        self.assertFalse(result.success)
        self.assertIsNone(result.decoded_frames)
        self.assertIn("did not report", result.error.lower())

    def test_invalid_video_decode_fails(self):
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as temporary_file:
            temporary_file.write(b"not a valid video file")
            invalid_video_path = Path(temporary_file.name)

        try:
            result = validate_video_decodes(invalid_video_path)
        finally:
            invalid_video_path.unlink()

        self.assertFalse(result.success)
        self.assertTrue(result.video_file_found)
        self.assertIn("decode", result.error.lower())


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


class BeatVideoAlignmentTests(unittest.TestCase):
    def test_real_alignment_uses_existing_timeline_data(self):
        audio_inspection = inspect_audio_file(AUDIO_PATH)
        beat_analysis = analyze_beats(AUDIO_PATH)
        beat_timeline = build_beat_timeline(beat_analysis, audio_inspection.metadata.duration_seconds)
        video_inspection = inspect_video_file(VIDEO_PATH)
        video_timeline = build_video_timeline(video_inspection)

        alignment = align_beats_to_video(beat_timeline, video_timeline)
        expected_usable = sum(
            1
            for beat in beat_timeline.beats
            if 0.0 <= beat.timestamp <= video_timeline.end_seconds
        )

        self.assertEqual(alignment.total_input_beats, len(beat_timeline.beats))
        self.assertEqual(len(alignment.usable_beats), expected_usable)
        self.assertEqual(alignment.excluded_beat_count, alignment.total_input_beats - len(alignment.usable_beats))
        self.assertGreater(alignment.total_input_beats, 0)
        self.assertGreater(len(alignment.usable_beats), 0)

    def test_all_usable_beats_are_within_video_range(self):
        alignment = align_beats_to_video(
            BeatTimeline(
                audio_file="test.mp3",
                duration_seconds=10.0,
                tempo_bpm=120.0,
                beats=[
                    Beat(0, 0.0),
                    Beat(1, 1.5),
                    Beat(2, 2.0),
                    Beat(3, 11.0),
                ],
            ),
            build_video_timeline(inspect_video_file(VIDEO_PATH)),
        )

        self.assertTrue(all(0.0 <= beat.timestamp <= 384.416463 for beat in alignment.usable_beats))

    def test_indices_and_timestamps_are_preserved(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 0.2), Beat(7, 1.5), Beat(9, 2.8)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))

        alignment = align_beats_to_video(beat_timeline, video_timeline)

        self.assertEqual([beat.index for beat in alignment.usable_beats], [0, 7, 9])
        self.assertEqual([beat.timestamp for beat in alignment.usable_beats], [0.2, 1.5, 2.8])

    def test_beat_order_is_preserved(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 0.2), Beat(1, 2.0), Beat(2, 3.8), Beat(3, 4.1)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))

        alignment = align_beats_to_video(beat_timeline, video_timeline)

        self.assertEqual([beat.timestamp for beat in alignment.usable_beats], [0.2, 2.0, 3.8, 4.1])

    def test_beat_after_video_end_is_excluded(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 0.2), Beat(1, 385.0)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))

        alignment = align_beats_to_video(beat_timeline, video_timeline)

        self.assertEqual(len(alignment.usable_beats), 1)
        self.assertEqual(alignment.usable_beats[0].timestamp, 0.2)
        self.assertEqual(alignment.excluded_beat_count, 1)

    def test_beat_exactly_at_video_end_is_included(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 384.416463)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))

        alignment = align_beats_to_video(beat_timeline, video_timeline)

        self.assertEqual(len(alignment.usable_beats), 1)
        self.assertEqual(alignment.usable_beats[0].timestamp, 384.416463)

    def test_negative_beat_timestamp_is_rejected(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, -0.1)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))

        with self.assertRaises(ValueError):
            align_beats_to_video(beat_timeline, video_timeline)

    def test_nan_beat_timestamp_is_rejected(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, float("nan"))],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))

        with self.assertRaises(ValueError):
            align_beats_to_video(beat_timeline, video_timeline)

    def test_infinite_beat_timestamp_is_rejected(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, float("inf"))],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))

        with self.assertRaises(ValueError):
            align_beats_to_video(beat_timeline, video_timeline)

    def test_unordered_beats_are_rejected(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 1.0), Beat(1, 0.5)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))

        with self.assertRaises(ValueError):
            align_beats_to_video(beat_timeline, video_timeline)

    def test_empty_beat_list_is_rejected(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))

        with self.assertRaises(ValueError):
            align_beats_to_video(beat_timeline, video_timeline)

    def test_invalid_video_timeline_is_rejected(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 0.5)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))
        video_timeline.duration_seconds = 0

        with self.assertRaises(ValueError):
            align_beats_to_video(beat_timeline, video_timeline)

    def test_original_beat_timeline_remains_unchanged_after_alignment(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 0.2), Beat(1, 1.0), Beat(2, 385.0)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))

        original = [beat.timestamp for beat in beat_timeline.beats]
        align_beats_to_video(beat_timeline, video_timeline)

        self.assertEqual([beat.timestamp for beat in beat_timeline.beats], original)


class EditPlanTests(unittest.TestCase):
    def test_normal_segment_generation(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 0.5), Beat(1, 1.5), Beat(2, 2.5)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))
        alignment = align_beats_to_video(beat_timeline, video_timeline)

        plan = build_edit_plan(beat_timeline, video_timeline, alignment)

        self.assertGreater(len(plan.segments), 0)
        self.assertEqual(plan.video_file, video_timeline.video_file)
        self.assertEqual(plan.duration_seconds, min(beat_timeline.duration_seconds, video_timeline.duration_seconds))
        self.assertEqual(len(plan.segments), len(alignment.usable_beats) + 1)

    def test_leading_segment_behavior(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 1.0), Beat(1, 2.0)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))
        alignment = align_beats_to_video(beat_timeline, video_timeline)

        plan = build_edit_plan(beat_timeline, video_timeline, alignment)

        self.assertEqual(plan.segments[0].start_seconds, 0.0)
        self.assertEqual(plan.segments[0].end_seconds, 1.0)
        self.assertEqual(plan.segments[0].duration_seconds, 1.0)

    def test_consecutive_beat_segments(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 0.5), Beat(1, 1.5), Beat(2, 2.5)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))
        alignment = align_beats_to_video(beat_timeline, video_timeline)

        plan = build_edit_plan(beat_timeline, video_timeline, alignment)

        self.assertEqual(plan.segments[1].start_seconds, 0.5)
        self.assertEqual(plan.segments[1].end_seconds, 1.5)
        self.assertEqual(plan.segments[1].duration_seconds, 1.0)

    def test_final_segment_behavior(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 0.5), Beat(1, 1.5)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))
        alignment = align_beats_to_video(beat_timeline, video_timeline)

        plan = build_edit_plan(beat_timeline, video_timeline, alignment)

        self.assertTrue(any(segment.start_seconds == 1.5 and segment.end_seconds == min(beat_timeline.duration_seconds, video_timeline.duration_seconds) for segment in plan.segments))

    def test_audio_shorter_than_video(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=2.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 0.5), Beat(1, 1.5)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))
        alignment = align_beats_to_video(beat_timeline, video_timeline)

        plan = build_edit_plan(beat_timeline, video_timeline, alignment)

        self.assertEqual(plan.duration_seconds, 2.0)

    def test_video_shorter_than_audio(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=500.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 0.5), Beat(1, 100.0), Beat(2, 200.0)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))
        alignment = align_beats_to_video(beat_timeline, video_timeline)

        plan = build_edit_plan(beat_timeline, video_timeline, alignment)

        self.assertEqual(plan.duration_seconds, video_timeline.duration_seconds)

    def test_zero_length_segments_are_rejected(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 0.0), Beat(1, 0.0)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))
        alignment = align_beats_to_video(beat_timeline, video_timeline)

        with self.assertRaises(ValueError):
            build_edit_plan(beat_timeline, video_timeline, alignment)

    def test_unordered_beats_are_rejected(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 1.0), Beat(1, 0.5)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))

        with self.assertRaises(ValueError):
            align_beats_to_video(beat_timeline, video_timeline)

    def test_negative_timestamps_are_rejected(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, -0.1), Beat(1, 1.0)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))

        with self.assertRaises(ValueError):
            align_beats_to_video(beat_timeline, video_timeline)

    def test_non_finite_timestamps_are_rejected(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, float("nan")), Beat(1, 1.0)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))

        with self.assertRaises(ValueError):
            align_beats_to_video(beat_timeline, video_timeline)

    def test_missing_invalid_duration_is_rejected(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=None,
            tempo_bpm=120.0,
            beats=[Beat(0, 0.5), Beat(1, 1.5)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))
        alignment = align_beats_to_video(beat_timeline, video_timeline)

        with self.assertRaises(ValueError):
            build_edit_plan(beat_timeline, video_timeline, alignment)

    def test_empty_aligned_beats_are_rejected(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))

        with self.assertRaises(ValueError):
            build_edit_plan(beat_timeline, video_timeline, align_beats_to_video(beat_timeline, video_timeline))

    def test_input_objects_are_not_mutated(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 0.5), Beat(1, 1.5)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))
        alignment = align_beats_to_video(beat_timeline, video_timeline)

        original_audio_duration = beat_timeline.duration_seconds
        original_video_duration = video_timeline.duration_seconds
        original_alignment = [beat.timestamp for beat in alignment.usable_beats]

        build_edit_plan(beat_timeline, video_timeline, alignment)

        self.assertEqual(beat_timeline.duration_seconds, original_audio_duration)
        self.assertEqual(video_timeline.duration_seconds, original_video_duration)
        self.assertEqual([beat.timestamp for beat in alignment.usable_beats], original_alignment)

    def test_mismatched_alignment_is_rejected(self):
        beat_timeline = BeatTimeline(
            audio_file="test.mp3",
            duration_seconds=10.0,
            tempo_bpm=120.0,
            beats=[Beat(0, 0.5)],
        )
        video_timeline = build_video_timeline(inspect_video_file(VIDEO_PATH))
        alignment = align_beats_to_video(beat_timeline, video_timeline)
        alignment.video_file = "different-video.mp4"

        with self.assertRaises(ValueError):
            build_edit_plan(beat_timeline, video_timeline, alignment)


class ClipExtractionTests(unittest.TestCase):
    def _successful_ffmpeg(self):
        return FFmpegResult(
            available=True,
            succeeded=True,
            executable="ffmpeg",
            returncode=0,
            output="ffmpeg version test",
            error="",
        )

    def _create_source(self, directory):
        source = Path(directory) / "source.mp4"
        source.write_bytes(b"source fixture")
        return source

    def _create_output_on_run(self, command, **kwargs):
        if "-progress" in command:
            return subprocess.CompletedProcess(command, 0, "frame=1\nprogress=end\n", "")
        Path(command[-1]).write_bytes(b"extracted fixture")
        return subprocess.CompletedProcess(command, 0, "", "")

    def test_valid_extraction_request(self):
        with tempfile.TemporaryDirectory() as directory:
            source = self._create_source(directory)
            output = Path(directory) / "nested" / "clip.mp4"
            segment = EditSegment(0, 0.0, 2.0, 2.0)

            with patch("app.clip_extractor.run_ffmpeg_version", return_value=self._successful_ffmpeg()), patch(
                "app.clip_extractor.subprocess.run", side_effect=self._create_output_on_run
            ) as run_mock:
                result = extract_clip(source, segment, output)

            self.assertTrue(result.success)
            self.assertIsNone(result.error)
            self.assertTrue(output.is_file())
            extract_command = next(
                call.args[0]
                for call in run_mock.call_args_list
                if isinstance(call.args[0], list) and "-ss" in call.args[0] and "-t" in call.args[0]
            )
            self.assertIsInstance(extract_command, list)
            self.assertIn("-ss", extract_command)
            self.assertIn("-t", extract_command)
            self.assertIn("-map", extract_command)
            self.assertIn("-n", extract_command)
            self.assertNotIn("shell", run_mock.call_args.kwargs)

    def test_missing_source_video(self):
        with tempfile.TemporaryDirectory() as directory:
            result = extract_clip(
                Path(directory) / "missing.mp4",
                EditSegment(0, 0.0, 1.0, 1.0),
                Path(directory) / "clip.mp4",
            )

        self.assertFalse(result.success)
        self.assertIn("not found", result.error.lower())

    def test_invalid_segment_timing_is_rejected(self):
        invalid_segments = (
            EditSegment(0, -0.1, 1.0, 1.1),
            EditSegment(0, 1.0, 1.0, 0.0),
            EditSegment(0, 0.0, 1.0, -1.0),
            EditSegment(0, 0.0, 1.0, float("nan")),
            EditSegment(0, 0.0, float("inf"), 1.0),
        )

        with tempfile.TemporaryDirectory() as directory:
            source = self._create_source(directory)
            for segment in invalid_segments:
                result = extract_clip(source, segment, Path(directory) / f"{segment.index}-{id(segment)}.mp4")
                self.assertFalse(result.success)
                self.assertIsNotNone(result.error)

    def test_missing_ffmpeg(self):
        with tempfile.TemporaryDirectory() as directory:
            source = self._create_source(directory)
            with patch(
                "app.clip_extractor.run_ffmpeg_version",
                return_value=FFmpegResult(False, False, None, None, "", "FFmpeg executable not found on PATH"),
            ):
                result = extract_clip(source, EditSegment(0, 0.0, 1.0, 1.0), Path(directory) / "clip.mp4")

        self.assertFalse(result.success)
        self.assertIn("not found", result.error.lower())

    def test_ffmpeg_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            source = self._create_source(directory)
            failed_process = subprocess.CompletedProcess(["ffmpeg"], 1, "", "encoder failed")
            with patch("app.clip_extractor.run_ffmpeg_version", return_value=self._successful_ffmpeg()), patch(
                "app.clip_extractor.subprocess.run", return_value=failed_process
            ):
                result = extract_clip(source, EditSegment(0, 0.0, 1.0, 1.0), Path(directory) / "clip.mp4")

        self.assertFalse(result.success)
        self.assertIn("encoder failed", result.error)

    def test_existing_output_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            source = self._create_source(directory)
            output = Path(directory) / "clip.mp4"
            output.write_bytes(b"existing")

            result = extract_clip(source, EditSegment(0, 0.0, 1.0, 1.0), output)

            self.assertFalse(result.success)
            self.assertIn("already exists", result.error.lower())
            self.assertEqual(output.read_bytes(), b"existing")

    def test_output_directory_is_created(self):
        with tempfile.TemporaryDirectory() as directory:
            source = self._create_source(directory)
            output = Path(directory) / "new" / "path" / "clip.mp4"
            with patch("app.clip_extractor.run_ffmpeg_version", return_value=self._successful_ffmpeg()), patch(
                "app.clip_extractor.subprocess.run", side_effect=self._create_output_on_run
            ):
                result = extract_clip(source, EditSegment(0, 0.0, 1.0, 1.0), output)

            self.assertTrue(result.success)
            self.assertTrue(output.is_file())

    def test_input_segment_is_not_mutated(self):
        with tempfile.TemporaryDirectory() as directory:
            source = self._create_source(directory)
            output = Path(directory) / "clip.mp4"
            segment = EditSegment(3, 0.25, 1.75, 1.5)
            original = (segment.index, segment.start_seconds, segment.end_seconds, segment.duration_seconds)
            with patch("app.clip_extractor.run_ffmpeg_version", return_value=self._successful_ffmpeg()), patch(
                "app.clip_extractor.subprocess.run", side_effect=self._create_output_on_run
            ):
                result = extract_clip(source, segment, output)

        self.assertTrue(result.success)
        self.assertEqual((segment.index, segment.start_seconds, segment.end_seconds, segment.duration_seconds), original)


class BatchExtractionTests(unittest.TestCase):
    def _plan(self):
        segments = [
            EditSegment(0, 0.0, 1.0, 1.0),
            EditSegment(1, 1.0, 2.5, 1.5),
            EditSegment(2, 2.5, 4.0, 1.5),
        ]
        return EditPlan("source.mp4", 4.0, segments)

    def _successful_clip(self, source, segment, output):
        Path(output).write_bytes(b"clip fixture")
        return type("StubClipResult", (), {
            "success": True,
            "output_file": str(output),
            "error": None,
        })()

    def test_valid_batch_extraction_and_predictable_order(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.mp4"
            source.write_bytes(b"source fixture")
            output_directory = Path(directory) / "clips"

            with patch("app.batch_extractor.extract_clip", side_effect=self._successful_clip) as extract_mock:
                result = extract_plan_clips(source, self._plan(), output_directory)

            self.assertTrue(result.success)
            self.assertEqual(result.requested_count, 3)
            self.assertEqual(result.successful_count, 3)
            self.assertEqual(result.failed_count, 0)
            self.assertEqual(
                [Path(call.args[2]).name for call in extract_mock.call_args_list],
                ["clip_000.mp4", "clip_001.mp4", "clip_002.mp4"],
            )
            self.assertEqual([call.args[1] for call in extract_mock.call_args_list], self._plan().segments)

    def test_output_directory_is_created(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.mp4"
            source.write_bytes(b"source fixture")
            output_directory = Path(directory) / "nested" / "clips"

            with patch("app.batch_extractor.extract_clip", side_effect=self._successful_clip):
                result = extract_plan_clips(source, self._plan(), output_directory)

            self.assertTrue(result.success)
            self.assertTrue(output_directory.is_dir())

    def test_batch_continues_after_individual_failure(self):
        def extract_with_failure(source, segment, output):
            if segment.index == 1:
                return type("StubClipResult", (), {
                    "success": False,
                    "output_file": str(output),
                    "error": "planned failure",
                })()
            return self._successful_clip(source, segment, output)

        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.mp4"
            source.write_bytes(b"source fixture")

            with patch("app.batch_extractor.extract_clip", side_effect=extract_with_failure) as extract_mock:
                result = extract_plan_clips(source, self._plan(), Path(directory) / "clips")

            self.assertFalse(result.success)
            self.assertEqual(result.requested_count, 3)
            self.assertEqual(result.successful_count, 2)
            self.assertEqual(result.failed_count, 1)
            self.assertEqual(result.clips[1].error, "planned failure")
            self.assertEqual(extract_mock.call_count, 3)

    def test_existing_output_files_are_recorded_as_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.mp4"
            source.write_bytes(b"source fixture")
            output_directory = Path(directory) / "clips"
            output_directory.mkdir()
            existing = output_directory / "clip_001.mp4"
            existing.write_bytes(b"existing")

            def extract_with_existing_check(source_path, segment, output_path):
                if Path(output_path).exists():
                    return type("StubClipResult", (), {
                        "success": False,
                        "output_file": str(output_path),
                        "error": "Output file already exists",
                    })()
                return self._successful_clip(source_path, segment, output_path)

            with patch("app.batch_extractor.extract_clip", side_effect=extract_with_existing_check) as extract_mock:
                result = extract_plan_clips(source, self._plan(), output_directory)

            self.assertFalse(result.success)
            self.assertEqual(result.successful_count, 2)
            self.assertEqual(result.failed_count, 1)
            self.assertIn("already exists", result.clips[1].error)
            self.assertEqual(existing.read_bytes(), b"existing")
            self.assertEqual(extract_mock.call_count, 3)

    def test_empty_plan_and_missing_source_are_rejected(self):
        empty_plan = EditPlan("source.mp4", 0.0, [])
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.mp4"
            source.write_bytes(b"source fixture")
            missing_source_result = extract_plan_clips(
                Path(directory) / "missing.mp4",
                self._plan(),
                Path(directory) / "clips",
            )
            empty_plan_result = extract_plan_clips(
                source,
                empty_plan,
                Path(directory) / "clips",
            )

        self.assertFalse(missing_source_result.success)
        self.assertIn("not found", missing_source_result.error.lower())
        self.assertFalse(empty_plan_result.success)
        self.assertIn("no segments", empty_plan_result.error.lower())

    def test_plan_and_segments_remain_unchanged(self):
        plan = self._plan()
        original_plan = (plan.video_file, plan.duration_seconds, list(plan.segments))

        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.mp4"
            source.write_bytes(b"source fixture")
            with patch("app.batch_extractor.extract_clip", side_effect=self._successful_clip):
                result = extract_plan_clips(source, plan, Path(directory) / "clips")

        self.assertTrue(result.success)
        self.assertEqual((plan.video_file, plan.duration_seconds, plan.segments), original_plan)


class ClipAssemblyTests(unittest.TestCase):
    def _clips(self, directory):
        paths = []
        for index in range(3):
            path = Path(directory) / f"clip_{index}.mp4"
            path.write_bytes(f"clip {index}".encode())
            paths.append(path)
        return paths

    def _successful_ffmpeg(self):
        return FFmpegResult(True, True, "ffmpeg", 0, "ffmpeg version test", "")

    def _successful_probe(self):
        return type("StubInspection", (), {
            "success": True,
            "metadata": type("StubMetadata", (), {"duration_seconds": 3.0})(),
            "error": "",
        })()

    def _run_assembly(self, command, **kwargs):
        if "-progress" in command:
            return subprocess.CompletedProcess(command, 0, "frame=1\nprogress=end\n", "")
        output_path = Path(command[-1])
        output_path.write_bytes(b"assembled fixture")
        self.manifest = Path(command[command.index("-i") + 1]).read_text(encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    def test_successful_assembly_preserves_input_order(self):
        with tempfile.TemporaryDirectory() as directory:
            clips = self._clips(directory)
            output = Path(directory) / "assembled" / "result.mp4"
            with patch("app.clip_assembler.run_ffmpeg_version", return_value=self._successful_ffmpeg()), patch(
                "app.clip_assembler.subprocess.run", side_effect=self._run_assembly
            ), patch("app.clip_assembler.inspect_video_file", return_value=self._successful_probe()):
                result = assemble_clips(clips, output)

            self.assertTrue(result.success)
            self.assertEqual(result.input_count, 3)
            self.assertEqual(result.assembled_duration_seconds, 3.0)
            self.assertEqual(
                [line.split("'", 2)[1].replace("'\\''", "'") for line in self.manifest.splitlines()],
                [str(path.resolve()) for path in clips],
            )

    def test_empty_missing_and_invalid_inputs_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            source = self._clips(directory)[0]
            missing = Path(directory) / "missing.mp4"

            empty_result = assemble_clips([], Path(directory) / "out.mp4")
            missing_result = assemble_clips([missing], Path(directory) / "out.mp4")
            invalid_result = assemble_clips([None], Path(directory) / "out.mp4")

        self.assertFalse(empty_result.success)
        self.assertIn("empty", empty_result.error.lower())
        self.assertFalse(missing_result.success)
        self.assertIn("not found", missing_result.error.lower())
        self.assertFalse(invalid_result.success)
        self.assertIn("invalid", invalid_result.error.lower())

    def test_existing_output_and_directory_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            clips = self._clips(directory)
            existing = Path(directory) / "existing.mp4"
            existing.write_bytes(b"existing")
            existing_result = assemble_clips(clips, existing)
            output = Path(directory) / "nested" / "assembled.mp4"
            with patch("app.clip_assembler.run_ffmpeg_version", return_value=self._successful_ffmpeg()), patch(
                "app.clip_assembler.subprocess.run", side_effect=self._run_assembly
            ), patch("app.clip_assembler.inspect_video_file", return_value=self._successful_probe()):
                created_result = assemble_clips(clips, output)

            self.assertFalse(existing_result.success)
            self.assertIn("already exists", existing_result.error.lower())
            self.assertEqual(existing.read_bytes(), b"existing")
            self.assertTrue(created_result.success)
            self.assertTrue(output.is_file())

    def test_ffmpeg_unavailable_and_failure_are_controlled(self):
        with tempfile.TemporaryDirectory() as directory:
            clips = self._clips(directory)
            unavailable = FFmpegResult(False, False, None, None, "", "FFmpeg executable not found")
            with patch("app.clip_assembler.run_ffmpeg_version", return_value=unavailable):
                unavailable_result = assemble_clips(clips, Path(directory) / "unavailable.mp4")

            failed_process = subprocess.CompletedProcess(["ffmpeg"], 1, "", "concat failed")
            with patch("app.clip_assembler.run_ffmpeg_version", return_value=self._successful_ffmpeg()), patch(
                "app.clip_assembler.subprocess.run", return_value=failed_process
            ):
                failed_result = assemble_clips(clips, Path(directory) / "failed.mp4")

        self.assertFalse(unavailable_result.success)
        self.assertIn("not found", unavailable_result.error.lower())
        self.assertFalse(failed_result.success)
        self.assertIn("concat failed", failed_result.error)

    def test_input_list_remains_unchanged_and_command_is_non_shell(self):
        with tempfile.TemporaryDirectory() as directory:
            clips = self._clips(directory)
            original = list(clips)
            output = Path(directory) / "assembled.mp4"
            with patch("app.clip_assembler.run_ffmpeg_version", return_value=self._successful_ffmpeg()), patch(
                "app.clip_assembler.subprocess.run", side_effect=self._run_assembly
            ) as run_mock, patch("app.clip_assembler.inspect_video_file", return_value=self._successful_probe()):
                result = assemble_clips(clips, output)

            self.assertTrue(result.success)
            self.assertEqual(clips, original)
            assembly_command = next(
                call.args[0]
                for call in run_mock.call_args_list
                if isinstance(call.args[0], list) and "-f" in call.args[0] and "concat" in call.args[0]
            )
            self.assertIsInstance(assembly_command, list)
            self.assertNotIn("shell", run_mock.call_args.kwargs)
            self.assertIn("-c", assembly_command)
            self.assertIn("copy", assembly_command)


class FinalRendererTests(unittest.TestCase):
    def _video_inspection(self, duration=3.0, video_count=1, audio_count=1):
        return type("StubInspection", (), {
            "success": True,
            "metadata": type("StubMetadata", (), {
                "duration_seconds": duration,
                "video_stream_count": video_count,
                "audio_stream_count": audio_count,
            })(),
            "error": "",
        })()

    def _audio_inspection(self, duration=10.0):
        return type("StubInspection", (), {
            "success": True,
            "metadata": type("StubMetadata", (), {"duration_seconds": duration})(),
            "error": "",
        })()

    def _successful_ffmpeg(self):
        return FFmpegResult(True, True, "ffmpeg", 0, "ffmpeg version test", "")

    def _run_render(self, command, **kwargs):
        if "-progress" in command:
            return subprocess.CompletedProcess(command, 0, "frame=1\nprogress=end\n", "")
        Path(command[-1]).write_bytes(b"rendered fixture")
        return subprocess.CompletedProcess(command, 0, "", "")

    def _media_files(self, directory):
        video = Path(directory) / "assembled.mp4"
        music = Path(directory) / "music.mp3"
        video.write_bytes(b"video fixture")
        music.write_bytes(b"music fixture")
        return video, music

    def test_successful_render_and_deterministic_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            video, music = self._media_files(directory)
            output = Path(directory) / "nested" / "final.mp4"
            with patch("app.final_renderer.inspect_video_file", side_effect=[self._video_inspection(), self._video_inspection()]), patch(
                "app.final_renderer.inspect_audio_file", return_value=self._audio_inspection()
            ), patch("app.final_renderer.run_ffmpeg_version", return_value=self._successful_ffmpeg()), patch(
                "app.final_renderer.subprocess.run", side_effect=self._run_render
            ) as run_mock:
                result = render_final_video(video, music, output)

            self.assertTrue(result.success)
            self.assertEqual(result.final_duration_seconds, 3.0)
            render_command = next(
                call.args[0]
                for call in run_mock.call_args_list
                if isinstance(call.args[0], list) and "-map" in call.args[0] and "1:a:0" in call.args[0]
            )
            self.assertIsInstance(render_command, list)
            self.assertEqual(render_command[render_command.index("-map") + 1], "0:v:0")
            second_map = render_command.index("-map", render_command.index("-map") + 1)
            self.assertEqual(render_command[second_map + 1], "1:a:0")
            self.assertIn("copy", render_command)
            self.assertIn("aac", render_command)
            self.assertNotIn("shell", run_mock.call_args.kwargs)

    def test_missing_and_invalid_inputs_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            video, music = self._media_files(directory)
            missing_video = render_final_video(Path(directory) / "missing.mp4", music, Path(directory) / "out.mp4")
            missing_music = render_final_video(video, Path(directory) / "missing.mp3", Path(directory) / "out.mp4")
            invalid_path = render_final_video(None, music, Path(directory) / "out.mp4")

        self.assertFalse(missing_video.success)
        self.assertIn("video file not found", missing_video.error.lower())
        self.assertFalse(missing_music.success)
        self.assertIn("music file not found", missing_music.error.lower())
        self.assertFalse(invalid_path.success)
        self.assertIn("invalid", invalid_path.error.lower())

    def test_existing_output_and_directory_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            video, music = self._media_files(directory)
            existing = Path(directory) / "existing.mp4"
            existing.write_bytes(b"existing")
            existing_result = render_final_video(video, music, existing)
            output = Path(directory) / "new" / "path" / "final.mp4"
            with patch("app.final_renderer.inspect_video_file", side_effect=[self._video_inspection(), self._video_inspection()]), patch(
                "app.final_renderer.inspect_audio_file", return_value=self._audio_inspection()
            ), patch("app.final_renderer.run_ffmpeg_version", return_value=self._successful_ffmpeg()), patch(
                "app.final_renderer.subprocess.run", side_effect=self._run_render
            ):
                created_result = render_final_video(video, music, output)

            self.assertFalse(existing_result.success)
            self.assertIn("already exists", existing_result.error.lower())
            self.assertEqual(existing.read_bytes(), b"existing")
            self.assertTrue(created_result.success)
            self.assertTrue(output.is_file())

    def test_ffmpeg_unavailable_and_failure_are_controlled(self):
        with tempfile.TemporaryDirectory() as directory:
            video, music = self._media_files(directory)
            unavailable = FFmpegResult(False, False, None, None, "", "FFmpeg executable not found")
            with patch("app.final_renderer.inspect_video_file", return_value=self._video_inspection()), patch(
                "app.final_renderer.inspect_audio_file", return_value=self._audio_inspection()
            ), patch("app.final_renderer.run_ffmpeg_version", return_value=unavailable):
                unavailable_result = render_final_video(video, music, Path(directory) / "unavailable.mp4")

            failed_process = subprocess.CompletedProcess(["ffmpeg"], 1, "", "render failed")
            with patch("app.final_renderer.inspect_video_file", return_value=self._video_inspection()), patch(
                "app.final_renderer.inspect_audio_file", return_value=self._audio_inspection()
            ), patch("app.final_renderer.run_ffmpeg_version", return_value=self._successful_ffmpeg()), patch(
                "app.final_renderer.subprocess.run", return_value=failed_process
            ):
                failed_result = render_final_video(video, music, Path(directory) / "failed.mp4")

        self.assertFalse(unavailable_result.success)
        self.assertIn("not found", unavailable_result.error.lower())
        self.assertFalse(failed_result.success)
        self.assertIn("render failed", failed_result.error)

    def test_missing_output_and_failed_probe_are_controlled(self):
        with tempfile.TemporaryDirectory() as directory:
            video, music = self._media_files(directory)
            with patch("app.final_renderer.inspect_video_file", side_effect=[self._video_inspection(), self._video_inspection()]), patch(
                "app.final_renderer.inspect_audio_file", return_value=self._audio_inspection()
            ), patch("app.final_renderer.run_ffmpeg_version", return_value=self._successful_ffmpeg()), patch(
                "app.final_renderer.subprocess.run", return_value=subprocess.CompletedProcess(
                    ["ffmpeg"], 0, "frame=1\nprogress=end\n", ""
                )
            ):
                missing_output = render_final_video(video, music, Path(directory) / "missing.mp4")

            failed_probe = type("StubInspection", (), {"success": False, "metadata": None, "error": "probe failed"})()
            with patch("app.final_renderer.inspect_video_file", side_effect=[self._video_inspection(), failed_probe]), patch(
                "app.final_renderer.inspect_audio_file", return_value=self._audio_inspection()
            ), patch("app.final_renderer.run_ffmpeg_version", return_value=self._successful_ffmpeg()), patch(
                "app.final_renderer.subprocess.run", side_effect=self._run_render
            ):
                probe_failure = render_final_video(video, music, Path(directory) / "probe-failure.mp4")

        self.assertFalse(missing_output.success)
        self.assertIn("did not create", missing_output.error.lower())
        self.assertFalse(probe_failure.success)
        self.assertIn("probe failed", probe_failure.error)

    def test_short_music_and_stream_count_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            video, music = self._media_files(directory)
            with patch("app.final_renderer.inspect_video_file", return_value=self._video_inspection(duration=5.0)), patch(
                "app.final_renderer.inspect_audio_file", return_value=self._audio_inspection(duration=2.0)
            ):
                short_music = render_final_video(video, music, Path(directory) / "short.mp4")

            with patch("app.final_renderer.inspect_video_file", side_effect=[self._video_inspection(), self._video_inspection(video_count=2)]), patch(
                "app.final_renderer.inspect_audio_file", return_value=self._audio_inspection()
            ), patch("app.final_renderer.run_ffmpeg_version", return_value=self._successful_ffmpeg()), patch(
                "app.final_renderer.subprocess.run", side_effect=self._run_render
            ):
                bad_streams = render_final_video(video, music, Path(directory) / "bad-streams.mp4")

        self.assertFalse(short_music.success)
        self.assertIn("shorter", short_music.error.lower())
        self.assertFalse(bad_streams.success)
        self.assertIn("exactly one video", bad_streams.error.lower())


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