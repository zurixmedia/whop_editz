import unittest
from pathlib import Path
import tempfile

from app.beat_detector import analyze_beats
from app.ffmpeg import run_ffmpeg_version
from app.audio_inspector import inspect_audio_file


AUDIO_PATH = Path(__file__).resolve().parent.parent / "assets" / "audio" / "dreams.mp3"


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


if __name__ == "__main__":
    unittest.main()