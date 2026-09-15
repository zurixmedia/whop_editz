import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from app.candidate_windows import CandidateClip
from app.video_inspector import VideoMetadata, VideoInspectionResult
from app.visual_measurements import (
    VisualMeasurements,
    calculate_brightness,
    calculate_motion,
    calculate_sharpness,
    measure_candidate,
)


class VisualMeasurementTests(unittest.TestCase):
    def _frame(self, pixels, width=3, height=3):
        return bytes(channel for pixel in pixels for channel in pixel), width, height

    def _ppm(self, width, height, pixels):
        rgb_bytes = bytes(channel for pixel in pixels for channel in pixel)
        return f"P6\n{width} {height}\n255\n".encode() + rgb_bytes

    def _inspection(self, duration=10.0):
        return VideoInspectionResult(
            success=True,
            ffprobe_available=True,
            video_file_found=True,
            metadata=VideoMetadata(
                filename="source.mp4",
                format_name="mp4",
                duration_seconds=duration,
                width=3,
                height=3,
                frame_rate=30.0,
                video_codec="h264",
                pixel_format="rgb24",
                has_audio=False,
            ),
            error="",
        )

    def test_brightness_calculation(self):
        pixels = [(255, 255, 255)] * 9
        rgb_bytes, width, height = self._frame(pixels)

        self.assertAlmostEqual(calculate_brightness(width, height, rgb_bytes), 1.0)

    def test_motion_calculation(self):
        black = bytes([0] * 27)
        white = bytes([255] * 27)

        self.assertAlmostEqual(calculate_motion(3, 3, black, white), 1.0)
        self.assertEqual(calculate_motion(3, 3, black, black), 0.0)

    def test_sharpness_calculation(self):
        flat = bytes([128] * 48)
        edge_pixels = [
            (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0),
            (0, 0, 0), (255, 255, 255), (0, 0, 0), (0, 0, 0),
            (0, 0, 0), (0, 0, 0), (0, 0, 0), (255, 255, 255),
            (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0),
        ]
        edge, width, height = self._frame(edge_pixels, width=4, height=4)

        self.assertEqual(calculate_sharpness(4, 4, flat), 0.0)
        self.assertGreater(calculate_sharpness(width, height, edge), 0.0)

    def test_valid_candidate_measurement(self):
        pixels = [(index * 10, index * 10, index * 10) for index in range(9)]
        ppm = self._ppm(3, 3, pixels)
        candidate = CandidateClip(4, 2.0, 4.0)
        completed = subprocess.CompletedProcess(["ffmpeg"], 0, ppm, b"")

        with patch("app.visual_measurements.Path.is_file", return_value=True), patch(
            "app.visual_measurements.inspect_video_file", return_value=self._inspection()
        ), patch(
            "app.visual_measurements.run_ffmpeg_version",
            return_value=type("FFmpeg", (), {"available": True, "succeeded": True, "executable": "ffmpeg", "error": ""})(),
        ), patch("app.visual_measurements.subprocess.run", return_value=completed) as run_mock:
            result = measure_candidate("source.mp4", candidate, sample_count=3)

        self.assertTrue(result.success)
        self.assertIsInstance(result.measurements, VisualMeasurements)
        self.assertEqual(result.measurements.candidate_index, 4)
        self.assertEqual(result.measurements.sampled_frame_count, 3)
        self.assertEqual(result.measurements.average_motion, 0.0)
        self.assertEqual(run_mock.call_count, 3)

    def test_measurement_is_deterministic(self):
        ppm = self._ppm(3, 3, [(80, 80, 80)] * 9)
        completed = subprocess.CompletedProcess(["ffmpeg"], 0, ppm, b"")
        candidate = CandidateClip(0, 0.0, 2.0)

        with patch("app.visual_measurements.Path.is_file", return_value=True), patch(
            "app.visual_measurements.inspect_video_file", return_value=self._inspection()
        ), patch(
            "app.visual_measurements.run_ffmpeg_version",
            return_value=type("FFmpeg", (), {"available": True, "succeeded": True, "executable": "ffmpeg", "error": ""})(),
        ), patch("app.visual_measurements.subprocess.run", return_value=completed):
            first = measure_candidate("source.mp4", candidate, sample_count=2)
            second = measure_candidate("source.mp4", candidate, sample_count=2)

        self.assertEqual(first.measurements, second.measurements)

    def test_invalid_candidate_timing_is_rejected(self):
        result = measure_candidate("source.mp4", CandidateClip(0, 2.0, 2.0))

        self.assertFalse(result.success)
        self.assertIn("greater than", result.error)

    def test_candidate_outside_video_duration_is_rejected(self):
        candidate = CandidateClip(0, 8.0, 12.0)

        with patch("app.visual_measurements.Path.is_file", return_value=True), patch(
            "app.visual_measurements.inspect_video_file", return_value=self._inspection(duration=10.0)
        ):
            result = measure_candidate("source.mp4", candidate)

        self.assertFalse(result.success)
        self.assertIn("outside", result.error)

    def test_insufficient_sample_count_is_rejected(self):
        result = measure_candidate("source.mp4", CandidateClip(0, 0.0, 1.0), sample_count=0)

        self.assertFalse(result.success)
        self.assertIn("sample_count", result.error)

    def test_invalid_sampled_frame_is_rejected(self):
        completed = subprocess.CompletedProcess(["ffmpeg"], 0, b"not ppm", b"")
        with patch("app.visual_measurements.Path.is_file", return_value=True), patch(
            "app.visual_measurements.inspect_video_file", return_value=self._inspection()
        ), patch(
            "app.visual_measurements.run_ffmpeg_version",
            return_value=type("FFmpeg", (), {"available": True, "succeeded": True, "executable": "ffmpeg", "error": ""})(),
        ), patch("app.visual_measurements.subprocess.run", return_value=completed):
            result = measure_candidate("source.mp4", CandidateClip(0, 0.0, 1.0), sample_count=1)

        self.assertFalse(result.success)
        self.assertIn("invalid", result.error.lower())

    def test_ffmpeg_failure_is_reported(self):
        completed = subprocess.CompletedProcess(["ffmpeg"], 1, b"", b"decoder failed")
        with patch("app.visual_measurements.Path.is_file", return_value=True), patch(
            "app.visual_measurements.inspect_video_file", return_value=self._inspection()
        ), patch(
            "app.visual_measurements.run_ffmpeg_version",
            return_value=type("FFmpeg", (), {"available": True, "succeeded": True, "executable": "ffmpeg", "error": ""})(),
        ), patch("app.visual_measurements.subprocess.run", return_value=completed):
            result = measure_candidate("source.mp4", CandidateClip(0, 0.0, 1.0), sample_count=1)

        self.assertFalse(result.success)
        self.assertIn("decoder failed", result.error)

    def test_missing_video_is_reported(self):
        result = measure_candidate(Path("missing.mp4"), CandidateClip(0, 0.0, 1.0))

        self.assertFalse(result.success)
        self.assertIn("not found", result.error.lower())

    def test_temporary_file_cleanup_is_not_needed(self):
        ppm = self._ppm(3, 3, [(0, 0, 0)] * 9)
        completed = subprocess.CompletedProcess(["ffmpeg"], 0, ppm, b"")
        candidate = CandidateClip(0, 0.0, 1.0)

        with patch("app.visual_measurements.Path.is_file", return_value=True), patch(
            "app.visual_measurements.inspect_video_file", return_value=self._inspection()
        ), patch(
            "app.visual_measurements.run_ffmpeg_version",
            return_value=type("FFmpeg", (), {"available": True, "succeeded": True, "executable": "ffmpeg", "error": ""})(),
        ), patch("app.visual_measurements.subprocess.run", return_value=completed):
            result = measure_candidate("source.mp4", candidate, sample_count=2)

        self.assertTrue(result.success)
        self.assertFalse(any(Path(".").glob("motif_visual_*.mp4")))


if __name__ == "__main__":
    unittest.main()
