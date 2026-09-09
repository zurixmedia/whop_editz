import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()