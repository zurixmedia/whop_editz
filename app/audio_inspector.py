"""Inspect audio media with FFprobe and return simple structured metadata."""

from dataclasses import dataclass
import json
from pathlib import Path
import shutil
import subprocess


@dataclass
class AudioMetadata:
    """Basic metadata extracted from an audio file."""

    filename: str
    format_name: str | None
    duration_seconds: float | None
    codec: str | None
    sample_rate: int | None
    channels: int | None
    bitrate: int | None


@dataclass
class AudioInspectionResult:
    """The result of attempting to inspect an audio file."""

    success: bool
    ffprobe_available: bool
    audio_file_found: bool
    metadata: AudioMetadata | None
    error: str


def inspect_audio_file(
    audio_path: str | Path,
    ffprobe_name: str = "ffprobe",
) -> AudioInspectionResult:
    """Inspect one audio file with FFprobe's machine-readable JSON output."""
    file_path = Path(audio_path)

    if not file_path.is_file():
        return AudioInspectionResult(
            success=False,
            ffprobe_available=shutil.which(ffprobe_name) is not None,
            audio_file_found=False,
            metadata=None,
            error=f"Audio file not found: {file_path}",
        )

    ffprobe_path = shutil.which(ffprobe_name)
    if ffprobe_path is None:
        return AudioInspectionResult(
            success=False,
            ffprobe_available=False,
            audio_file_found=True,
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
        return AudioInspectionResult(
            success=False,
            ffprobe_available=False,
            audio_file_found=True,
            metadata=None,
            error=f"FFprobe executable could not be started: {ffprobe_path}",
        )

    if completed_process.returncode != 0:
        return AudioInspectionResult(
            success=False,
            ffprobe_available=True,
            audio_file_found=True,
            metadata=None,
            error=completed_process.stderr.strip() or "FFprobe could not inspect the audio file.",
        )

    try:
        probe_data = json.loads(completed_process.stdout)
        format_data = probe_data.get("format", {})
        audio_stream = next(
            stream
            for stream in probe_data.get("streams", [])
            if stream.get("codec_type") == "audio"
        )
    except (json.JSONDecodeError, StopIteration):
        return AudioInspectionResult(
            success=False,
            ffprobe_available=True,
            audio_file_found=True,
            metadata=None,
            error="FFprobe returned no readable audio metadata.",
        )

    metadata = AudioMetadata(
        filename=file_path.name,
        format_name=format_data.get("format_name"),
        duration_seconds=_as_float(format_data.get("duration")),
        codec=audio_stream.get("codec_name"),
        sample_rate=_as_int(audio_stream.get("sample_rate")),
        channels=_as_int(audio_stream.get("channels")),
        bitrate=_as_int(audio_stream.get("bit_rate") or format_data.get("bit_rate")),
    )
    return AudioInspectionResult(
        success=True,
        ffprobe_available=True,
        audio_file_found=True,
        metadata=metadata,
        error="",
    )


def _as_float(value: object) -> float | None:
    """Convert optional FFprobe numeric text to a float."""
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _as_int(value: object) -> int | None:
    """Convert optional FFprobe numeric text to an integer."""
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None