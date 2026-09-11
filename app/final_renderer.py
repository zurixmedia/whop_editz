"""Add one source music track to an assembled video."""

from dataclasses import dataclass
import math
from pathlib import Path
import subprocess

try:
    from .audio_inspector import inspect_audio_file
except ImportError:  # pragma: no cover
    from audio_inspector import inspect_audio_file

try:
    from .ffmpeg import run_ffmpeg_version
except ImportError:  # pragma: no cover
    from ffmpeg import run_ffmpeg_version

try:
    from .video_inspector import inspect_video_file, validate_video_decodes
except ImportError:  # pragma: no cover
    from video_inspector import inspect_video_file, validate_video_decodes


@dataclass
class FinalRenderResult:
    """The result of adding source music to an assembled video."""

    success: bool
    input_video: str
    input_music: str
    output_file: str
    final_duration_seconds: float | None
    error: str | None = None


def render_final_video(
    assembled_video: str | Path,
    music_file: str | Path,
    output_file: str | Path,
    ffmpeg_name: str = "ffmpeg",
) -> FinalRenderResult:
    """Render an assembled video with music as its only audio stream."""
    try:
        video_path = Path(assembled_video)
        music_path = Path(music_file)
        output_path = Path(output_file)
    except TypeError as error:
        return _failure(str(assembled_video), str(music_file), str(output_file), f"Invalid media path: {error}")

    video_text = str(video_path)
    music_text = str(music_path)
    output_text = str(output_path)

    if not video_path.is_file():
        return _failure(video_text, music_text, output_text, f"Input video file not found: {video_path}")
    if not music_path.is_file():
        return _failure(video_text, music_text, output_text, f"Input music file not found: {music_path}")
    if output_path.exists():
        return _failure(video_text, music_text, output_text, f"Output file already exists: {output_path}")

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        return _failure(video_text, music_text, output_text, f"Could not create output directory: {error}")

    video_inspection = inspect_video_file(video_path)
    if not video_inspection.success or video_inspection.metadata is None:
        return _failure(video_text, music_text, output_text, video_inspection.error or "Could not inspect input video.")

    music_inspection = inspect_audio_file(music_path)
    if not music_inspection.success or music_inspection.metadata is None:
        return _failure(video_text, music_text, output_text, music_inspection.error or "Could not inspect input music.")

    video_duration = video_inspection.metadata.duration_seconds
    music_duration = music_inspection.metadata.duration_seconds
    if video_duration is None or not math.isfinite(video_duration) or video_duration <= 0:
        return _failure(video_text, music_text, output_text, "Input video duration must be positive and finite.")
    if music_duration is None or not math.isfinite(music_duration) or music_duration <= 0:
        return _failure(video_text, music_text, output_text, "Input music duration must be positive and finite.")
    if music_duration < video_duration:
        return _failure(
            video_text,
            music_text,
            output_text,
            "Input music is shorter than the assembled video; looping is not enabled.",
        )

    ffmpeg_result = run_ffmpeg_version(ffmpeg_name)
    if not ffmpeg_result.available or not ffmpeg_result.succeeded or not ffmpeg_result.executable:
        return _failure(
            video_text,
            music_text,
            output_text,
            ffmpeg_result.error or "FFmpeg version check failed.",
        )

    command = [
        ffmpeg_result.executable,
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(video_path),
        "-i",
        str(music_path),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-t",
        str(video_duration),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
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
        return _failure(video_text, music_text, output_text, f"FFmpeg could not be started: {error}")

    if completed_process.returncode != 0:
        error_message = completed_process.stderr.strip() or "FFmpeg failed to render the final video."
        return _failure(video_text, music_text, output_text, f"FFmpeg final render failed: {error_message}")

    if not output_path.is_file():
        return _failure(
            video_text,
            music_text,
            output_text,
            "FFmpeg reported success but did not create the output file.",
        )

    decode_result = validate_video_decodes(output_path, ffmpeg_name=ffmpeg_name)
    if not decode_result.success:
        return _failure(
            video_text,
            music_text,
            output_text,
            decode_result.error or "Final video failed real-frame decode verification.",
        )

    output_inspection = inspect_video_file(output_path)
    if not output_inspection.success or output_inspection.metadata is None:
        return _failure(
            video_text,
            music_text,
            output_text,
            output_inspection.error or "FFprobe could not verify the final video.",
        )

    metadata = output_inspection.metadata
    if metadata.duration_seconds is None or not math.isfinite(metadata.duration_seconds) or metadata.duration_seconds <= 0:
        return _failure(video_text, music_text, output_text, "Final video duration must be positive and finite.")
    if metadata.video_stream_count != 1:
        return _failure(video_text, music_text, output_text, "Final video must contain exactly one video stream.")
    if metadata.audio_stream_count != 1:
        return _failure(video_text, music_text, output_text, "Final video must contain exactly one audio stream.")

    return FinalRenderResult(
        success=True,
        input_video=video_text,
        input_music=music_text,
        output_file=output_text,
        final_duration_seconds=metadata.duration_seconds,
        error=None,
    )


def _failure(
    input_video: str,
    input_music: str,
    output_file: str,
    error: str,
) -> FinalRenderResult:
    """Create a controlled final-render failure result."""
    return FinalRenderResult(
        success=False,
        input_video=input_video,
        input_music=input_music,
        output_file=output_file,
        final_duration_seconds=None,
        error=error,
    )
