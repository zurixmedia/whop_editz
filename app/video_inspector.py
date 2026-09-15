"""Inspect video files with FFprobe and return simple structured metadata."""

from dataclasses import dataclass
import json
from pathlib import Path
import re
import shutil
import subprocess


@dataclass
class VideoMetadata:
    """Basic metadata extracted from a video file."""

    filename: str
    format_name: str | None
    duration_seconds: float | None
    width: int | None
    height: int | None
    frame_rate: float | None
    video_codec: str | None
    pixel_format: str | None
    has_audio: bool
    video_stream_count: int = 1
    audio_stream_count: int = 0


@dataclass
class VideoInspectionResult:
    """The result of attempting to inspect a video file."""

    success: bool
    ffprobe_available: bool
    video_file_found: bool
    metadata: VideoMetadata | None
    error: str


@dataclass
class VideoDecodeValidationResult:
    """The result of attempting to decode actual video frames with FFmpeg."""

    success: bool
    video_file: str
    ffmpeg_available: bool
    video_file_found: bool = True
    decoded_frames: int | None = None
    error: str = ""
    ffprobe_available: bool = True


def inspect_video_file(
    video_path: str | Path,
    ffprobe_name: str = "ffprobe",
) -> VideoInspectionResult:
    """Inspect one video file with FFprobe and return structured metadata."""
    file_path = Path(video_path)

    if not file_path.is_file():
        return VideoInspectionResult(
            success=False,
            ffprobe_available=shutil.which(ffprobe_name) is not None,
            video_file_found=False,
            metadata=None,
            error=f"Video file not found: {file_path}",
        )

    ffprobe_path = shutil.which(ffprobe_name)
    if ffprobe_path is None:
        return VideoInspectionResult(
            success=False,
            ffprobe_available=False,
            video_file_found=True,
            metadata=None,
            error=f"FFprobe executable not found on PATH: {ffprobe_name}",
        )

    command = [
        ffprobe_path,
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(file_path),
    ]

    try:
        completed_process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return VideoInspectionResult(
            success=False,
            ffprobe_available=False,
            video_file_found=True,
            metadata=None,
            error=f"FFprobe executable could not be started: {ffprobe_path}",
        )

    if completed_process.returncode != 0:
        error_message = completed_process.stderr.strip() or "FFprobe could not inspect the video file."
        return VideoInspectionResult(
            success=False,
            ffprobe_available=True,
            video_file_found=True,
            metadata=None,
            error=f"Video inspection failed: {error_message}",
        )

    try:
        probe_data = json.loads(completed_process.stdout)
    except json.JSONDecodeError:
        return VideoInspectionResult(
            success=False,
            ffprobe_available=True,
            video_file_found=True,
            metadata=None,
            error="Video inspection failed: FFprobe returned malformed JSON.",
        )

    streams = probe_data.get("streams") or []
    video_stream = next(
        (stream for stream in streams if stream.get("codec_type") == "video"),
        None,
    )
    if video_stream is None:
        return VideoInspectionResult(
            success=False,
            ffprobe_available=True,
            video_file_found=True,
            metadata=None,
            error="Video inspection failed: no video stream was found in the file.",
        )

    format_data = probe_data.get("format", {})
    width = _as_int(video_stream.get("width"))
    height = _as_int(video_stream.get("height"))
    duration_seconds = _coalesce_float(
        [
            format_data.get("duration"),
            video_stream.get("duration"),
        ]
    )
    frame_rate = _parse_frame_rate(
        video_stream.get("r_frame_rate")
        or video_stream.get("avg_frame_rate")
        or video_stream.get("frame_rate")
    )
    has_audio = any(stream.get("codec_type") == "audio" for stream in streams)
    video_stream_count = sum(stream.get("codec_type") == "video" for stream in streams)
    audio_stream_count = sum(stream.get("codec_type") == "audio" for stream in streams)

    metadata = VideoMetadata(
        filename=file_path.name,
        format_name=format_data.get("format_name"),
        duration_seconds=duration_seconds,
        width=width,
        height=height,
        frame_rate=frame_rate,
        video_codec=video_stream.get("codec_name"),
        pixel_format=video_stream.get("pix_fmt"),
        has_audio=has_audio,
        video_stream_count=video_stream_count,
        audio_stream_count=audio_stream_count,
    )

    return VideoInspectionResult(
        success=True,
        ffprobe_available=True,
        video_file_found=True,
        metadata=metadata,
        error="",
    )


def validate_video_decodes(
    video_path: str | Path,
    ffmpeg_name: str = "ffmpeg",
) -> VideoDecodeValidationResult:
    """Verify that the video stream can actually be decoded into frames with FFmpeg."""
    file_path = Path(video_path)

    if not file_path.is_file():
        return VideoDecodeValidationResult(
            success=False,
            video_file=str(file_path),
            ffmpeg_available=shutil.which(ffmpeg_name) is not None,
            video_file_found=False,
            decoded_frames=None,
            error=f"Video file not found: {file_path}",
        )

    ffmpeg_path = shutil.which(ffmpeg_name)
    if ffmpeg_path is None:
        return VideoDecodeValidationResult(
            success=False,
            video_file=str(file_path),
            ffmpeg_available=False,
            video_file_found=True,
            decoded_frames=None,
            error=f"FFmpeg executable not found on PATH: {ffmpeg_name}",
        )

    command = [
        ffmpeg_path,
        "-hide_banner",
        "-loglevel",
        "warning",
        "-i",
        str(file_path),
        "-map",
        "0:v:0",
        "-an",
        "-progress",
        "pipe:1",
        "-f",
        "null",
        "-",
    ]

    try:
        completed_process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return VideoDecodeValidationResult(
            success=False,
            video_file=str(file_path),
            ffmpeg_available=False,
            video_file_found=True,
            decoded_frames=None,
            error=f"FFmpeg executable could not be started: {ffmpeg_path}",
        )
    except (OSError, subprocess.SubprocessError) as error:
        return VideoDecodeValidationResult(
            success=False,
            video_file=str(file_path),
            ffmpeg_available=True,
            video_file_found=True,
            decoded_frames=None,
            error=f"FFmpeg decode process failed: {error}",
        )

    stderr = completed_process.stderr.strip()
    stdout = completed_process.stdout.strip()
    combined_output = (stderr + "\n" + stdout).strip()
    decoded_frames = _parse_decoded_frame_count(combined_output)

    if completed_process.returncode != 0:
        error_message = stderr or stdout or "FFmpeg could not decode the video file."
        return VideoDecodeValidationResult(
            success=False,
            video_file=str(file_path),
            ffmpeg_available=True,
            video_file_found=True,
            decoded_frames=decoded_frames,
            error=f"Video decode failed: {error_message}",
        )

    if decoded_frames is None or decoded_frames <= 0:
        return VideoDecodeValidationResult(
            success=False,
            video_file=str(file_path),
            ffmpeg_available=True,
            video_file_found=True,
            decoded_frames=decoded_frames,
            error=(
                "Video decode failed: FFmpeg reported success but did not report any decoded frames from "
                f"{file_path}."
            ),
        )

    return VideoDecodeValidationResult(
        success=True,
        video_file=str(file_path),
        ffmpeg_available=True,
        video_file_found=True,
        decoded_frames=decoded_frames,
        error=f"Video decoded successfully: {decoded_frames} frames were produced.",
    )


def _as_int(value: object) -> int | None:
    """Convert FFprobe numeric values to integers when valid."""
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _coalesce_float(values: list[object]) -> float | None:
    """Return the first valid float from a list of candidate values."""
    for value in values:
        try:
            return float(value)
        except (TypeError, ValueError):
            continue
    return None


def _parse_frame_rate(value: object) -> float | None:
    """Convert FFprobe rational frame rate values like 30000/1001 into a float."""
    if value is None:
        return None

    if isinstance(value, (int, float)):
        return float(value) if value > 0 else None

    text = str(value).strip()
    if not text or text == "0/0":
        return None

    if "/" in text:
        numerator_text, denominator_text = text.split("/", 1)
        try:
            numerator = float(numerator_text)
            denominator = float(denominator_text)
        except ValueError:
            return None

        if denominator == 0:
            return None
        rate = numerator / denominator
        return rate if rate > 0 else None

    try:
        rate = float(text)
    except ValueError:
        return None

    return rate if rate > 0 else None


def _parse_decoded_frame_count(output: str) -> int | None:
    """Extract the largest reported frame count from FFmpeg decode output."""
    if not output:
        return None

    matches = re.findall(r"frame\s*=\s*(\d+)", output, flags=re.IGNORECASE)
    if not matches:
        return None

    try:
        return max(int(match) for match in matches)
    except ValueError:
        return None
