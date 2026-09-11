"""Extract an edit plan's segments sequentially as individual clips."""

from dataclasses import dataclass
from pathlib import Path

try:
    from .clip_extractor import ClipExtractionResult, extract_clip
except ImportError:  # pragma: no cover
    from clip_extractor import ClipExtractionResult, extract_clip

try:
    from .edit_plan import EditPlan
except ImportError:  # pragma: no cover
    from edit_plan import EditPlan


@dataclass
class BatchExtractionResult:
    """The result of extracting every segment in an edit plan."""

    success: bool
    source_video: str
    output_directory: str
    requested_count: int
    successful_count: int
    failed_count: int
    clips: list[ClipExtractionResult]
    error: str | None = None


def extract_plan_clips(
    source_video: str | Path,
    edit_plan: EditPlan,
    output_directory: str | Path,
) -> BatchExtractionResult:
    """Extract plan segments sequentially and continue after individual failures."""
    source_path = Path(source_video)
    output_path = Path(output_directory)
    source_text = str(source_path)
    output_text = str(output_path)

    if not source_path.is_file():
        return _failure(
            source_text,
            output_text,
            0,
            f"Source video file not found: {source_path}",
        )

    if edit_plan is None:
        return _failure(source_text, output_text, 0, "Missing edit plan.")

    try:
        segments = edit_plan.segments
    except AttributeError as error:
        return _failure(source_text, output_text, 0, f"Invalid edit plan: {error}")

    if not segments:
        return _failure(source_text, output_text, 0, "Edit plan contains no segments.")

    try:
        output_path.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        return _failure(
            source_text,
            output_text,
            len(segments),
            f"Could not create output directory: {error}",
        )

    clips: list[ClipExtractionResult] = []
    for index, segment in enumerate(segments):
        clip_path = output_path / f"clip_{index:03d}.mp4"
        clips.append(extract_clip(source_path, segment, clip_path))

    successful_count = sum(clip.success for clip in clips)
    failed_count = len(clips) - successful_count
    error = None if failed_count == 0 else f"{failed_count} clip extraction(s) failed."

    return BatchExtractionResult(
        success=failed_count == 0,
        source_video=source_text,
        output_directory=output_text,
        requested_count=len(clips),
        successful_count=successful_count,
        failed_count=failed_count,
        clips=clips,
        error=error,
    )


def _failure(
    source_video: str,
    output_directory: str,
    requested_count: int,
    error: str,
) -> BatchExtractionResult:
    """Create a controlled batch failure result."""
    return BatchExtractionResult(
        success=False,
        source_video=source_video,
        output_directory=output_directory,
        requested_count=requested_count,
        successful_count=0,
        failed_count=requested_count,
        clips=[],
        error=error,
    )
