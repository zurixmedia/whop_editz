import unittest

from app.ffmpeg import run_ffmpeg_version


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


if __name__ == "__main__":
    unittest.main()