"""Detect basic musical beats from an audio file with librosa."""

from dataclasses import dataclass
from pathlib import Path


@dataclass
class BeatAnalysisResult:
    """The result of attempting to detect beats in an audio file."""

    success: bool
    audio_file: str
    tempo_bpm: float | None
    beat_times: list[float]
    beat_count: int
    error: str


def analyze_beats(audio_path: str | Path) -> BeatAnalysisResult:
    """Load an audio file and return its estimated tempo and beat timestamps."""
    file_path = Path(audio_path)
    empty_beats: list[float] = []

    if not file_path.is_file():
        return BeatAnalysisResult(
            success=False,
            audio_file=str(file_path),
            tempo_bpm=None,
            beat_times=empty_beats,
            beat_count=0,
            error=f"Audio file not found: {file_path}",
        )

    try:
        import librosa
    except ImportError:
        return BeatAnalysisResult(
            success=False,
            audio_file=str(file_path),
            tempo_bpm=None,
            beat_times=empty_beats,
            beat_count=0,
            error="The librosa dependency is not installed.",
        )

    try:
        audio_samples, sample_rate = librosa.load(file_path, sr=None, mono=True)
        tempo, beat_frames = librosa.beat.beat_track(
            y=audio_samples,
            sr=sample_rate,
        )
        beat_times_array = librosa.frames_to_time(beat_frames, sr=sample_rate)
        beat_times = [float(timestamp) for timestamp in beat_times_array]
        tempo_bpm = _tempo_as_float(tempo)
    except Exception as error:
        return BeatAnalysisResult(
            success=False,
            audio_file=str(file_path),
            tempo_bpm=None,
            beat_times=empty_beats,
            beat_count=0,
            error=f"Audio beat analysis failed: {error}",
        )

    if not _timestamps_are_valid(beat_times):
        return BeatAnalysisResult(
            success=False,
            audio_file=str(file_path),
            tempo_bpm=tempo_bpm,
            beat_times=beat_times,
            beat_count=len(beat_times),
            error="Beat analysis returned invalid timestamps.",
        )

    return BeatAnalysisResult(
        success=True,
        audio_file=str(file_path),
        tempo_bpm=tempo_bpm,
        beat_times=beat_times,
        beat_count=len(beat_times),
        error="",
    )


def _tempo_as_float(tempo: object) -> float | None:
    """Convert librosa's tempo result to one readable numeric value."""
    try:
        if hasattr(tempo, "item"):
            return float(tempo.item())
        if hasattr(tempo, "__len__"):
            return float(tempo[0])
        return float(tempo)
    except (IndexError, TypeError, ValueError):
        return None


def _timestamps_are_valid(beat_times: list[float]) -> bool:
    """Check that timestamps are non-negative and chronologically ordered."""
    if any(timestamp < 0 for timestamp in beat_times):
        return False
    return all(
        earlier <= later
        for earlier, later in zip(beat_times, beat_times[1:])
    )