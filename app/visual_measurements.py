"""Measure basic visual properties of candidate video windows."""

from dataclasses import dataclass
import math
from pathlib import Path
import subprocess

try:
    from .candidate_windows import CandidateClip
except ImportError:  # pragma: no cover
    from candidate_windows import CandidateClip

try:
    from .ffmpeg import run_ffmpeg_version
except ImportError:  # pragma: no cover
    from ffmpeg import run_ffmpeg_version

try:
    from .video_inspector import inspect_video_file
except ImportError:  # pragma: no cover
    from video_inspector import inspect_video_file


DEFAULT_SAMPLE_COUNT = 5


@dataclass
class VisualMeasurements:
    """Numeric visual measurements for one candidate window."""

    candidate_index: int
    sampled_frame_count: int
    average_brightness: float
    average_motion: float
    average_sharpness: float


@dataclass
class VisualMeasurementResult:
    """The result of measuring one candidate window."""

    success: bool
    video_file: str
    candidate_index: int
    measurements: VisualMeasurements | None = None
    error: str | None = None


def measure_candidate(
    video_file: str | Path,
    candidate: CandidateClip,
    sample_count: int = DEFAULT_SAMPLE_COUNT,
    ffmpeg_name: str = "ffmpeg",
) -> VisualMeasurementResult:
    """Measure a candidate by decoding a small deterministic set of video frames."""
    video_path = Path(video_file)
    candidate_error = _validate_candidate(candidate, sample_count)
    if candidate_error is not None:
        return _failure(video_path, candidate, candidate_error)

    if not video_path.is_file():
        return _failure(video_path, candidate, f"Video file not found: {video_path}")

    inspection = inspect_video_file(video_path)
    if not inspection.success or inspection.metadata is None:
        return _failure(
            video_path,
            candidate,
            inspection.error or "Could not inspect the source video.",
        )

    duration = inspection.metadata.duration_seconds
    if duration is None or not math.isfinite(duration) or duration <= 0:
        return _failure(video_path, candidate, "Source video duration must be positive and finite.")
    if candidate.end_seconds > duration + _boundary_tolerance(duration):
        return _failure(
            video_path,
            candidate,
            f"Candidate ends outside the source video duration: {candidate.end_seconds} > {duration}.",
        )

    ffmpeg_result = run_ffmpeg_version(ffmpeg_name)
    if not ffmpeg_result.available or not ffmpeg_result.succeeded or not ffmpeg_result.executable:
        return _failure(video_path, candidate, ffmpeg_result.error or "FFmpeg version check failed.")

    timestamps = _sample_timestamps(candidate, sample_count)
    frames: list[tuple[int, int, bytes]] = []
    for timestamp in timestamps:
        frame, error = _decode_frame(
            ffmpeg_result.executable,
            video_path,
            timestamp,
        )
        if frame is None:
            return _failure(video_path, candidate, error or "FFmpeg returned an invalid sampled frame.")
        frames.append(frame)

    try:
        measurements = _build_measurements(candidate, frames)
    except ValueError as error:
        return _failure(video_path, candidate, str(error))

    return VisualMeasurementResult(
        success=True,
        video_file=str(video_path),
        candidate_index=candidate.index,
        measurements=measurements,
        error=None,
    )


def calculate_brightness(width: int, height: int, rgb_bytes: bytes) -> float:
    """Return mean Rec. 709 luminance normalized to the range 0..1."""
    _validate_rgb_frame(width, height, rgb_bytes)
    pixel_count = width * height
    luminance_total = sum(
        0.2126 * red + 0.7152 * green + 0.0722 * blue
        for red, green, blue in _rgb_pixels(rgb_bytes)
    )
    return luminance_total / (pixel_count * 255.0)


def calculate_motion(
    width: int,
    height: int,
    previous_rgb_bytes: bytes,
    current_rgb_bytes: bytes,
) -> float:
    """Return mean absolute RGB change between two frames normalized to 0..1."""
    _validate_rgb_frame(width, height, previous_rgb_bytes)
    _validate_rgb_frame(width, height, current_rgb_bytes)
    if len(previous_rgb_bytes) != len(current_rgb_bytes):
        raise ValueError("Motion frames must have identical dimensions.")

    channel_difference = sum(
        abs(previous_value - current_value)
        for previous_value, current_value in zip(previous_rgb_bytes, current_rgb_bytes)
    )
    return channel_difference / (len(previous_rgb_bytes) * 255.0)


def calculate_sharpness(width: int, height: int, rgb_bytes: bytes) -> float:
    """Return normalized variance of the four-neighbor grayscale Laplacian."""
    _validate_rgb_frame(width, height, rgb_bytes)
    if width < 3 or height < 3:
        return 0.0

    grayscale = [
        0.2126 * red + 0.7152 * green + 0.0722 * blue
        for red, green, blue in _rgb_pixels(rgb_bytes)
    ]
    laplacians: list[float] = []
    for row in range(1, height - 1):
        for column in range(1, width - 1):
            center = grayscale[row * width + column]
            laplacian = (
                grayscale[(row - 1) * width + column]
                + grayscale[(row + 1) * width + column]
                + grayscale[row * width + column - 1]
                + grayscale[row * width + column + 1]
                - 4 * center
            )
            laplacians.append(laplacian)

    mean = sum(laplacians) / len(laplacians)
    variance = sum((value - mean) ** 2 for value in laplacians) / len(laplacians)
    return variance / (255.0**2)


def _decode_frame(
    ffmpeg_executable: str,
    video_path: Path,
    timestamp: float,
) -> tuple[tuple[int, int, bytes] | None, str | None]:
    """Decode one timestamp to a temporary-free PPM frame on stdout."""
    command = [
        ffmpeg_executable,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{timestamp:.12f}",
        "-i",
        str(video_path),
        "-map",
        "0:v:0",
        "-frames:v",
        "1",
        "-f",
        "image2pipe",
        "-vcodec",
        "ppm",
        "-",
    ]
    try:
        completed_process = subprocess.run(
            command,
            capture_output=True,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return None, f"FFmpeg frame decode failed: {error}"

    if completed_process.returncode != 0:
        error = completed_process.stderr.decode(errors="replace").strip()
        return None, f"FFmpeg frame decode failed: {error or 'unknown FFmpeg error.'}"

    try:
        return _parse_ppm(completed_process.stdout), None
    except ValueError as error:
        return None, f"Sampled frame was invalid: {error}"


def _parse_ppm(data: bytes) -> tuple[int, int, bytes]:
    """Parse the binary P6 PPM format emitted by FFmpeg."""
    position = 0
    tokens: list[bytes] = []
    while len(tokens) < 4:
        while position < len(data) and data[position] in b" \t\r\n":
            position += 1
        if position >= len(data):
            raise ValueError("incomplete PPM header")
        if data[position:position + 1] == b"#":
            newline = data.find(b"\n", position)
            if newline < 0:
                raise ValueError("unterminated PPM comment")
            position = newline + 1
            continue
        end = position
        while end < len(data) and data[end] not in b" \t\r\n":
            end += 1
        tokens.append(data[position:end])
        position = end

    if tokens[0] != b"P6":
        raise ValueError("expected binary PPM data")
    try:
        width, height, maximum = (int(token) for token in tokens[1:])
    except ValueError as error:
        raise ValueError("invalid PPM dimensions") from error
    if width <= 0 or height <= 0 or maximum != 255:
        raise ValueError("unsupported PPM dimensions or color depth")

    if position >= len(data) or data[position] not in b" \t\r\n":
        raise ValueError("missing PPM pixel-data separator")
    if data[position] == 13 and position + 1 < len(data) and data[position + 1] == 10:
        position += 2
    else:
        position += 1
    pixel_bytes = data[position:]
    expected_size = width * height * 3
    if len(pixel_bytes) != expected_size:
        raise ValueError(f"expected {expected_size} RGB bytes, received {len(pixel_bytes)}")
    return width, height, pixel_bytes


def _build_measurements(
    candidate: CandidateClip,
    frames: list[tuple[int, int, bytes]],
) -> VisualMeasurements:
    """Aggregate frame-level measurements without changing the candidate."""
    if not frames:
        raise ValueError("At least one valid sampled frame is required.")

    first_width, first_height, _ = frames[0]
    if any(width != first_width or height != first_height for width, height, _ in frames):
        raise ValueError("Sampled frames must have identical dimensions.")

    brightness_values = [calculate_brightness(width, height, pixels) for width, height, pixels in frames]
    sharpness_values = [calculate_sharpness(width, height, pixels) for width, height, pixels in frames]
    motion_values = [
        calculate_motion(first_width, first_height, previous[2], current[2])
        for previous, current in zip(frames, frames[1:])
    ]
    return VisualMeasurements(
        candidate_index=candidate.index,
        sampled_frame_count=len(frames),
        average_brightness=sum(brightness_values) / len(brightness_values),
        average_motion=sum(motion_values) / len(motion_values) if motion_values else 0.0,
        average_sharpness=sum(sharpness_values) / len(sharpness_values),
    )


def _sample_timestamps(candidate: CandidateClip, sample_count: int) -> list[float]:
    """Use evenly spaced sample centers, avoiding the exclusive end boundary."""
    duration = candidate.end_seconds - candidate.start_seconds
    return [candidate.start_seconds + duration * (index + 0.5) / sample_count for index in range(sample_count)]


def _validate_candidate(candidate: CandidateClip, sample_count: int) -> str | None:
    if not isinstance(candidate, CandidateClip):
        return "candidate must be a CandidateClip."
    for name, value in (
        ("start_seconds", candidate.start_seconds),
        ("end_seconds", candidate.end_seconds),
    ):
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            return f"Candidate {name} must be a finite number."
    if candidate.start_seconds < 0:
        return "Candidate start_seconds must be non-negative."
    if candidate.end_seconds <= candidate.start_seconds:
        return "Candidate end_seconds must be greater than start_seconds."
    if not isinstance(sample_count, int) or isinstance(sample_count, bool) or sample_count <= 0:
        return "sample_count must be a positive integer."
    return None


def _validate_rgb_frame(width: int, height: int, rgb_bytes: bytes) -> None:
    if width <= 0 or height <= 0:
        raise ValueError("Frame dimensions must be positive.")
    if len(rgb_bytes) != width * height * 3:
        raise ValueError("RGB data length does not match frame dimensions.")


def _rgb_pixels(rgb_bytes: bytes):
    return zip(rgb_bytes[0::3], rgb_bytes[1::3], rgb_bytes[2::3])


def _boundary_tolerance(duration: float) -> float:
    return max(1e-9, abs(duration) * 1e-9)


def _failure(video_path: Path, candidate: CandidateClip, error: str) -> VisualMeasurementResult:
    return VisualMeasurementResult(
        success=False,
        video_file=str(video_path),
        candidate_index=candidate.index if isinstance(candidate, CandidateClip) else -1,
        measurements=None,
        error=error,
    )
