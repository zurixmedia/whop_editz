# Checkpoint 1.15 Report: Stage 1 Media Validation

## A. What Changed

Extended the existing `app/video_inspector.py` validation capability instead of creating a duplicate media-validation system.

`validate_video_decodes()` now:

- confirms the input file exists;
- resolves FFmpeg through PATH with `shutil.which()`;
- invokes FFmpeg through a safe argument list with no shell;
- maps only the first video stream with `-map 0:v:0`;
- disables audio processing with `-an`;
- decodes video into FFmpeg's `null` muxer, so no video output is created;
- requests machine-readable progress on stdout;
- requires a positive reported decoded-frame count;
- captures stdout and stderr for useful failures;
- returns a structured `VideoDecodeValidationResult`; and
- handles missing executables and subprocess failures without crashing.

Existing boundary integration remains in place:

- extracted clips are decoded after extraction;
- assembled video is decoded after assembly; and
- final rendered video is decoded after rendering.

Existing FFprobe metadata inspection remains separate and continues to run at the existing boundaries.

## B. New Validation Capability

The validator distinguishes metadata inspection from actual video decoding. A successful FFprobe result alone is not sufficient. Validation succeeds only when FFmpeg exits successfully and reports at least one decoded video frame.

The structured result exposes:

- `success`;
- `video_file`;
- `ffmpeg_available`;
- `video_file_found`;
- `decoded_frames`; and
- `error`.

## C. Exact FFmpeg Decoding Strategy

The validator uses an argument-list subprocess call equivalent to:

```text
ffmpeg -hide_banner -loglevel warning -i INPUT -map 0:v:0 -an -f null - -progress pipe:1
```

This forces FFmpeg to open the container, select the video stream, decode the frames, and pass them through the null muxer. No rendered or permanent diagnostic video is created. The `frame=` progress value is parsed and must be a positive integer.

## D. Tests Added or Updated

Added a focused regression test proving that a mocked FFmpeg process returning exit code 0 without reporting decoded frames fails validation.

Updated existing extraction, assembly, and final-render test doubles so their successful FFmpeg decode calls report a decoded frame. This keeps the tests aligned with the strengthened production contract.

Covered cases include:

- missing video file;
- unavailable FFmpeg executable;
- valid real video decoding;
- corrupted media failing gracefully;
- successful FFmpeg with no reported frames failing; and
- existing extraction, assembly, render, no-overwrite, and metadata behavior.

## E. Total Test Count

Current discovery count: **90 tests**.

The previous checkpoint reported 85 tests, while the current repository discovery run reported 89 before the new regression test and 90 after it was added. The current `unittest discover` result is the authoritative count for this checkpoint.

## F. Test Results

- `py -m unittest discover -s tests -v` - **90 passed**
- `python -m compileall app tests` - **passed**
- `git diff --check` - **passed**
- Editor diagnostics for changed Python files - **no errors**
- Focused decode-validation tests - **5 passed**
- Integrated extraction, assembly, and final-render tests - **19 passed**

## G. Real Source-Video Decode Result

Input: `assets/video/Hannah & Garrett _ Off campus Scenepack 4k.mp4`

- File exists: yes
- File size: 36,027,588 bytes
- Container: `mov,mp4,m4a,3gp,3g2,mj2`
- Duration: 384.416463 seconds
- Video streams: 1
- Audio streams: 1
- Resolution: 1280x720
- Frame rate: 30 FPS
- Video codec: H.264
- Audio codec: not exposed by the current `VideoMetadata` result; FFprobe stream inspection identifies the source audio stream separately
- Metadata inspection: PASS
- Actual video decode: **PASS**
- Frames decoded: 11,530

## H. Final MP4 Decode Result

Input: `output/motif_stage_1_14_final.mp4`

- File exists: yes
- File size: 1,424,365 bytes
- Container/format: QuickTime/MOV family MP4, `mov,mp4,m4a,3gp,3g2,mj2`
- Duration: 8.956576 seconds
- Video streams: 1
- Audio streams: 1
- Resolution: 1280x720
- Frame rate: 30 tbr; 29.10 FPS average according to FFprobe
- Video codec: H.264 High, `avc1`
- Audio codec: AAC-LC, `mp4a`
- Video stream duration: 8.900000 seconds
- Audio stream duration: 8.939683 seconds
- Video stream start time: 0.056576 seconds
- Container metadata inspection: PASS
- Actual video decode: **PASS**
- Frames decoded: 259

Independent verbose FFmpeg decoding also reported the mapping:

```text
Stream #0:0 -> #0:0 (h264 (native) -> wrapped_avframe (native))
```

It completed with 259 decoded frames and emitted no video decode error.

## I. Metadata vs Actual Decode

Metadata inspection verifies that the container and stream descriptions can be read. It does not prove that compressed video frames can be decoded.

The new validation performs actual FFmpeg video decoding and requires a positive decoded-frame count. Stage 1 boundaries now use both checks where appropriate:

```text
metadata inspection + actual video decode
```

## J. Playback Issue Cause

No confirmed technical cause for the reported audio-only playback experience was established.

The available evidence shows that the final MP4:

- has standard MP4-compatible `isom`/`avc1`/`mp4a` metadata;
- contains one H.264 video stream and one AAC audio stream;
- has 259 video frames reported by FFprobe; and
- independently decodes all 259 frames through FFmpeg.

The small timestamp differences are visible in metadata: video starts at 0.056576 seconds and has a stream duration of 8.900000 seconds, while audio has a duration of 8.939683 seconds and the container duration is 8.956576 seconds. No decode error, missing frame evidence, or unusual container metadata was found. These observations are not enough to identify a player-specific cause.

## K. Remaining Uncertainty

The test establishes successful FFmpeg decoding, not behavior in every media player or hardware decoder. A player-specific rendering, seeking, display, or environment issue cannot be ruled out from the available evidence.

## L. Temporary Files

The representative diagnostic pipeline extracted two temporary clips, assembled them, validated the assembled video, and then removed the temporary directory. The directory no longer existed after cleanup.

The validator itself writes no video file and leaves no temporary video output.

## M. Permanent Output Preservation

`output/motif_stage_1_14_final.mp4` was preserved and not overwritten or deleted. Existing no-overwrite behavior remains intact.

## N. Unexpected Changes

No unexpected production changes were made. Only the existing decode validator, its focused regression coverage, and compatible FFmpeg test doubles were changed. No dependencies were added.

## O. Stage 1 Status

The Stage 1 architecture remains unchanged:

```text
audio inspection
-> beat detection
-> beat timeline
-> video inspection
-> video timeline
-> alignment
-> EditPlan
-> clip extraction
-> assembly
-> final rendering
```

No Stage 2 work, smart clip selection, visual scoring, AI/ML, or pipeline redesign was added.

**Checkpoint 1.15 conclusion: Motif Stage 1 is safe to lock from the media-validation perspective. Stop here; do not begin Stage 2.**
