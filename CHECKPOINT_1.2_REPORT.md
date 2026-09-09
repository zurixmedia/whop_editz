# WHOP Checkpoint 1.3 Report

> Temporary checkpoint report. This file replaces the previous Checkpoint 1.2 report and can be deleted later.

## Task

Checkpoint 1.3 teaches WHOP to locate and inspect the real audio file in
`assets/audio/` using the FFprobe executable supplied by the system FFmpeg
installation.

The exact audio filename discovered before implementation was:

```text
assets/audio/dreams.mp3
```

The scope was limited to:

- Resolving FFprobe through the system `PATH`
- Invoking FFprobe with Python's standard-library `subprocess` module
- Requesting machine-readable JSON output
- Extracting basic audio metadata
- Handling missing files, missing FFprobe, and invalid/unreadable media gracefully
- Keeping the existing FFmpeg startup check working

No beat detection, BPM detection, onset detection, waveform generation, audio
feature extraction, video processing, clip cutting, timeline generation,
effects, transitions, AI, rendering, or Checkpoint 1.4 functionality was added.

## Files Created

- `app/audio_inspector.py`
- No new test file was required; `tests/test_ffmpeg.py` was extended with the audio inspection tests.

## Files Modified

- `app/main.py`
- `tests/test_ffmpeg.py`
- `README.md`
- `CHECKPOINT_1.2_REPORT.md` was replaced with this Checkpoint 1.3 report.

`requirements.txt` remains empty. No third-party dependencies were added.

## Application Output

Command:

```powershell
py app\main.py
```

Output:

```text
WHOP has started successfully. FFmpeg is available at C:\ffmpeg\bin\ffmpeg.EXE.
FFmpeg version check succeeded.
FFprobe is available through PATH.
Audio file found: dreams.mp3
Audio inspection succeeded.
Format: mp3
Duration: 281.574943 seconds
Codec: mp3
Sample rate: 44100 Hz
Channels: 2
Bitrate: 320000 bps
```

## FFprobe Module

The new module at `app/audio_inspector.py`:

```python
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
```

## Metadata Extracted

| Field            | Value                |
| ---------------- | -------------------- |
| Filename         | `dreams.mp3`         |
| Format/container | `mp3`                |
| Duration         | `281.574943` seconds |
| Audio codec      | `mp3`                |
| Sample rate      | `44100` Hz           |
| Channels         | `2`                  |
| Bitrate          | `320000` bps         |

Optional values are represented as `None` when FFprobe does not provide them.
No metadata values are invented.

## Tests

The existing standard-library test file `tests/test_ffmpeg.py` now covers:

1. FFprobe can be invoked through PATH by inspecting the real audio file.
2. The real `dreams.mp3` file can be inspected successfully.
3. Basic metadata fields are returned.
4. A missing audio file is handled gracefully.
5. A missing FFprobe executable is handled gracefully.
6. The existing FFmpeg integration remains successful.
7. A missing FFmpeg executable remains handled gracefully.

Command:

```powershell
py -m unittest discover -s tests -v
```

Result:

```text
Ran 7 tests in 1.021s

OK
```

All seven tests passed.

## Verification Commands

```powershell
py --version
ffmpeg -version
ffprobe -version
py app\main.py
py -m py_compile app\main.py
py -m unittest discover -s tests -v
git diff --check
git status --short --untracked-files=all
```

Detected versions:

```text
Python 3.14.7
ffmpeg version 9.0.1-essentials_build-www.gyan.dev
ffprobe version 9.0.1-essentials_build-www.gyan.dev
```

FFprobe was resolved through PATH. The implementation does not hard-code
`C:\ffmpeg\bin\ffprobe.exe`.

## Git Status

Expected status after this checkpoint:

```text
 M CHECKPOINT_1.2_REPORT.md
 M README.md
 M app/main.py
 M tests/test_ffmpeg.py
?? app/audio_inspector.py
```

## Git Diff Check

Command:

```powershell
git diff --check
```

Result: no whitespace errors reported.

## Python Concepts Introduced

- `pathlib.Path` represents the audio path and provides readable file checks and filenames.
- `subprocess.run()` starts FFprobe from Python.
- The command is passed as a list of arguments, so Python does not construct a shell command string and does not use `shell=True`.
- FFprobe JSON output is decoded with the standard-library `json` module into dictionaries.
- Dataclasses provide small, readable structures for metadata and inspection results.
- Return codes identify whether FFprobe succeeded.
- Exceptions and explicit checks handle missing executables, missing files, invalid media, and unreadable metadata without uncontrolled tracebacks.

## Architectural Decisions

- FFprobe inspection is isolated in one small module.
- The module accepts an optional executable name so missing-FFprobe behavior can be tested without mocking the successful integration.
- Metadata fields remain simple and optional values use `None`.
- The application performs inspection only; it does not analyze beats or process media.
- No third-party dependencies were added.
- This report file was replaced in place per the project reporting workflow and remains temporary.

Checkpoint 1.3 is complete. Work stops here and does not proceed to Checkpoint 1.4.
