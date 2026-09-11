# WHOP Checkpoint 1.6 Report

> Temporary checkpoint report updated for the real video metadata inspection stage.

## Task Completed

Checkpoint 1.6 adds a distinct video inspection path that reads a real video file with FFprobe and returns structured metadata without altering the video or combining it with audio work.

The pipeline now explicitly separates:

```text
audio -> audio inspection -> beat detection -> beat timeline
video -> video inspection -> structured video metadata
```

This checkpoint stops at structured inspection and does not add clip selection, cutting, edits, rendering, AI, or transitions.

## Real Video Inspected

The real source file used for the inspection is:

```text
assets/video/Hannah & Garrett _ Off campus Scenepack 4k.mp4
```

It was inspected with FFprobe and not renamed or modified.

## Files Created

- app/video_inspector.py

## Files Modified

- app/main.py
- tests/test_ffmpeg.py
- CHECKPOINT_1.2_REPORT.md (replaced with this checkpoint report)

## Video Metadata Structure

The new module defines a dataclass-based structure:

```python
@dataclass
class VideoMetadata:
    filename: str
    format_name: str | None
    duration_seconds: float | None
    width: int | None
    height: int | None
    frame_rate: float | None
    video_codec: str | None
    pixel_format: str | None
    has_audio: bool
```

A companion result object distinguishes among successful inspection, missing file, FFprobe absence, malformed output, missing video stream, and parsing failures.

## Actual Metadata Detected from the Real Video

The real file produced the following metadata through FFprobe:

```text
Format: mov,mp4,m4a,3gp,3g2,mj2
Duration: 384.416463 seconds
Resolution: 1280x720
Frame rate: 30.0 FPS
Video codec: h264
Pixel format: yuv420p
Audio stream: Yes
```

This is the actual metadata observed from the real asset, not a hard-coded expectation.

## FFprobe Mechanism

The implementation uses a standard-library subprocess workflow that mirrors the project’s existing FFprobe approach:

- use shutil.which("ffprobe")
- call ffprobe with -show_format and -show_streams
- request JSON output
- parse the returned JSON
- identify the first video stream by codec_type == "video"
- detect audio presence by checking any stream with codec_type == "audio"
- convert rational frame rates such as 30/1 into a float

The implementation does not hard-code a machine path and does not add a new library.

## Error Handling

The video inspector handles expected failures cleanly:

- missing video file
- missing FFprobe executable
- FFprobe execution failure
- invalid or unreadable media
- malformed JSON
- no video stream present
- invalid numeric values

Errors are returned as controlled messages rather than tracebacks.

## Tests

The unittest suite was extended without weakening earlier audio and beat tests.

Added tests cover:

- real video inspection
- positive width and height validation
- positive numeric frame rate validation
- boolean audio detection
- missing video handling
- missing FFprobe handling
- invalid video handling

Command run:

```powershell
py -m unittest discover -s tests -v
```

Result:

```text
Ran 24 tests in 34.586s

OK
```

## Verification Results

Commands run:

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

Evidence from the run:

```text
Python 3.14.7
ffmpeg version 9.0.1
ffprobe version 9.0.1
WHOP has started successfully...
Video inspection: OK
Video file found: Hannah & Garrett _ Off campus Scenepack 4k.mp4
Resolution: 1280x720
Frame rate: 30.0 FPS
Video codec: h264
Pixel format: yuv420p
Audio stream: Yes
Ran 24 tests in 34.586s
OK
```

No diff-check errors were reported, and the only repo changes are expected project files.

## Git Status

Observed status:

```text
 M app/main.py
 M tests/test_ffmpeg.py
?? app/video_inspector.py
```

This is the expected checkpoint footprint for the completed 1.6 work.

## Dependencies

No new dependency was added.

Current requirements remain:

```text
librosa==1.0.0
```

No OpenCV, MoviePy, PyAV, or other video library was added.

## Python Concepts Learned

- reading machine-readable JSON output from FFprobe
- nested dictionaries and list scanning for specific stream types
- dataclasses for metadata and result objects
- type annotations for structured values
- converting string fractions such as 30/1 into usable floats
- validating missing or malformed numeric metadata with None
- subprocess communication with FFprobe through PATH

## Architectural Decisions

- ffmpeg.py remains the FFmpeg executable helper.
- audio_inspector.py remains responsible for audio metadata.
- beat_detector.py remains separate from video logic.
- beat_timeline.py remains separate from video inspection.
- video_inspector.py owns all video metadata parsing and validation.
- The project intentionally stops at inspection, without combining branches or editing media.

## Warnings or Issues

- The invalid audio test produces decoder warnings from the underlying audio stack, but the controlled failure behavior remains correct and the test still passes.
- The project remains intentionally narrow; no later checkpoint functionality was added.

Checkpoint 1.6 is complete and work stops here in line with the final stop condition.
