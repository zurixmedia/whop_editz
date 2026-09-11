"""Assemble already-extracted clips into one ordered video."""

from dataclasses import dataclass
from pathlib import Path
import subprocess
import tempfile

try:
    from .clip_extractor import ClipExtractionResult
except ImportError:  # pragma: no cover
    from clip_extractor import ClipExtractionResult

try:
    from .ffmpeg import run_ffmpeg_version
except ImportError:  # pragma: no cover
    from ffmpeg import run_ffmpeg_version

try:
    from .video_inspector import inspect_video_file, validate_video_decodes
except ImportError:  # pragma: no cover
    from video_inspector import inspect_video_file, validate_video_decodes


@dataclass
class ClipAssemblyResult:
    """The result of assembling ordered clip files."""

    success: bool
    output_file: str
    input_count: int
    assembled_duration_seconds: float | None
    error: str | None = None


def assemble_clips(
    clips: list[str | Path],
    output_file: str | Path,
    ffmpeg_name: str = "ffmpeg",
) -> ClipAssemblyResult:
    """Assemble existing clips sequentially using the concat demuxer."""
    output_path = Path(output_file)
    output_text = str(output_path)

    try:
        input_paths = list(clips)
    except TypeError as error:
        return _failure(output_text, 0, f"Invalid clip list: {error}")

    if not input_paths:
        return _failure(output_text, 0, "Clip list cannot be empty.")

    normalized_paths: list[Path] = []
    for clip in input_paths:
        try:
            clip_path = Path(clip)
        except TypeError as error:
            return _failure(output_text, len(input_paths), f"Invalid clip path: {error}")
        if not clip_path.is_file():
            return _failure(
                output_text,
                len(input_paths),
                f"Input clip file not found: {clip_path}",
            )
        normalized_paths.append(clip_path)

    if output_path.exists():
        return _failure(
            output_text,
            len(normalized_paths),
            f"Output file already exists: {output_path}",
        )

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        return _failure(
            output_text,
            len(normalized_paths),
            f"Could not create output directory: {error}",
        )

    ffmpeg_result = run_ffmpeg_version(ffmpeg_name)
    if not ffmpeg_result.available or not ffmpeg_result.succeeded or not ffmpeg_result.executable:
        return _failure(
            output_text,
            len(normalized_paths),
            ffmpeg_result.error or "FFmpeg version check failed.",
        )

    try:
        with tempfile.TemporaryDirectory(prefix="whop_concat_") as temporary_directory:
            manifest_path = Path(temporary_directory) / "clips.txt"
            manifest_path.write_text(
                "\n".join(_manifest_line(path) for path in normalized_paths) + "\n",
                encoding="utf-8",
            )
            command = [
                ffmpeg_result.executable,
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(manifest_path),
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                "-n",
                str(output_path),
            ]
            completed_process = subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=False,
            )
    except (OSError, subprocess.SubprocessError) as error:
        return _failure(
            output_text,
            len(normalized_paths),
            f"FFmpeg could not be started: {error}",
        )

    if completed_process.returncode != 0:
        error_message = completed_process.stderr.strip() or "FFmpeg failed to assemble the clips."
        return _failure(
            output_text,
            len(normalized_paths),
            f"FFmpeg assembly failed: {error_message}",
        )

    if not output_path.is_file():
        return _failure(
            output_text,
            len(normalized_paths),
            "FFmpeg reported success but did not create the output file.",
        )

    decode_result = validate_video_decodes(output_path, ffmpeg_name=ffmpeg_name)
    if not decode_result.success:
        return _failure(
            output_text,
            len(normalized_paths),
            decode_result.error or "Assembled video failed real-frame decode verification.",
        )

    inspection = inspect_video_file(output_path)
    if not inspection.success or inspection.metadata is None:
        return _failure(
            output_text,
            len(normalized_paths),
            inspection.error or "FFprobe could not verify the assembled video.",
        )

    return ClipAssemblyResult(
        success=True,
        output_file=output_text,
        input_count=len(normalized_paths),
        assembled_duration_seconds=inspection.metadata.duration_seconds,
        error=None,
    )


def _manifest_line(path: Path) -> str:
    """Format a concat manifest entry with FFmpeg-compatible quoting."""
    escaped_path = str(path.resolve()).replace("'", "'\\''")
    return f"file '{escaped_path}'"


def _failure(output_file: str, input_count: int, error: str) -> ClipAssemblyResult:
    """Create a controlled assembly failure result."""
    return ClipAssemblyResult(
        success=False,
        output_file=output_file,
        input_count=input_count,
        assembled_duration_seconds=None,
        error=error,
    )
