"""Extract one validated edit-plan segment into a playable video clip."""

from dataclasses import dataclass
import math
from pathlib import Path
import subprocess

try:
    from .edit_plan import EditSegment
except ImportError:  # pragma: no cover
    from edit_plan import EditSegment

try:
    from .ffmpeg import run_ffmpeg_version
except ImportError:  # pragma: no cover
    from ffmpeg import run_ffmpeg_version

try:
    from .video_inspector import validate_video_decodes
except ImportError:  # pragma: no cover
    from video_inspector import validate_video_decodes


@dataclass
class ClipExtractionResult:
    """The result of extracting one video segment."""

    success: bool
    source_video: str
    output_file: str
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    error: str | None = None


def extract_clip(
    source_video: str | Path,
    segment: EditSegment,
    output_file: str | Path,
    ffmpeg_name: str = "ffmpeg",
) -> ClipExtractionResult:
    """Extract one segment with accurate seeking and re-encoding."""
    source_path = Path(source_video)
    output_path = Path(output_file)
    source_text = str(source_path)
    output_text = str(output_path)

    try:
        start_seconds = segment.start_seconds
        end_seconds = segment.end_seconds
        duration_seconds = segment.duration_seconds
    except AttributeError as error:
        return _failure(
            source_text,
            output_text,
            0.0,
            0.0,
            0.0,
            f"Invalid edit segment: {error}",
        )

    timing_error = _validate_timing(start_seconds, end_seconds, duration_seconds)
    if timing_error is not None:
        return _failure(
            source_text,
            output_text,
            start_seconds,
            end_seconds,
            duration_seconds,
            timing_error,
        )

    if not source_path.is_file():
        return _failure(
            source_text,
            output_text,
            start_seconds,
            end_seconds,
            duration_seconds,
            f"Source video file not found: {source_path}",
        )

    if output_path.exists():
        return _failure(
            source_text,
            output_text,
            start_seconds,
            end_seconds,
            duration_seconds,
            f"Output file already exists: {output_path}",
        )

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        return _failure(
            source_text,
            output_text,
            start_seconds,
            end_seconds,
            duration_seconds,
            f"Could not create output directory: {error}",
        )

    ffmpeg_result = run_ffmpeg_version(ffmpeg_name)
    if not ffmpeg_result.available or not ffmpeg_result.succeeded or not ffmpeg_result.executable:
        return _failure(
            source_text,
            output_text,
            start_seconds,
            end_seconds,
            duration_seconds,
            ffmpeg_result.error or "FFmpeg version check failed.",
        )

    command = [
        ffmpeg_result.executable,
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(source_path),
        "-ss",
        str(start_seconds),
        "-t",
        str(duration_seconds),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0?",
        "-c:v",
        "libx264",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        "-n",
        str(output_path),
    ]

    try:
        completed_process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return _failure(
            source_text,
            output_text,
            start_seconds,
            end_seconds,
            duration_seconds,
            f"FFmpeg could not be started: {error}",
        )

    if completed_process.returncode != 0:
        error_message = completed_process.stderr.strip() or "FFmpeg failed to extract the clip."
        return _failure(
            source_text,
            output_text,
            start_seconds,
            end_seconds,
            duration_seconds,
            f"FFmpeg extraction failed: {error_message}",
        )

    if not output_path.is_file():
        return _failure(
            source_text,
            output_text,
            start_seconds,
            end_seconds,
            duration_seconds,
            "FFmpeg reported success but did not create the output file.",
        )

    decode_result = validate_video_decodes(output_path, ffmpeg_name=ffmpeg_name)
    if not decode_result.success:
        return _failure(
            source_text,
            output_text,
            start_seconds,
            end_seconds,
            duration_seconds,
            decode_result.error or "Generated clip failed real-frame decode verification.",
        )

    return ClipExtractionResult(
        success=True,
        source_video=source_text,
        output_file=output_text,
        start_seconds=start_seconds,
        end_seconds=end_seconds,
        duration_seconds=duration_seconds,
        error=None,
    )


def _validate_timing(
    start_seconds: float,
    end_seconds: float,
    duration_seconds: float,
) -> str | None:
    """Validate segment timing without changing any supplied values."""
    values = (
        ("start_seconds", start_seconds),
        ("end_seconds", end_seconds),
        ("duration_seconds", duration_seconds),
    )
    for name, value in values:
        try:
            finite = math.isfinite(value)
        except TypeError:
            return f"{name} must be a finite number."
        if not finite:
            return f"{name} must be finite."

    if start_seconds < 0:
        return "start_seconds must be greater than or equal to zero."
    if end_seconds <= start_seconds:
        return "end_seconds must be greater than start_seconds."
    if duration_seconds <= 0:
        return "duration_seconds must be greater than zero."
    if duration_seconds != end_seconds - start_seconds:
        return "duration_seconds must equal end_seconds - start_seconds."
    return None


def _failure(
    source_video: str,
    output_file: str,
    start_seconds: float,
    end_seconds: float,
    duration_seconds: float,
    error: str,
) -> ClipExtractionResult:
    """Create a controlled failure result."""
    return ClipExtractionResult(
        success=False,
        source_video=source_video,
        output_file=output_file,
        start_seconds=start_seconds,
        end_seconds=end_seconds,
        duration_seconds=duration_seconds,
        error=error,
    )
