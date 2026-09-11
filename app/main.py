from pathlib import Path
import tempfile

from audio_inspector import inspect_audio_file
from batch_extractor import extract_plan_clips
from beat_detector import analyze_beats
from beat_timeline import build_beat_timeline, get_beat_intervals
from clip_assembler import assemble_clips
from edit_plan import EditPlan, build_edit_plan
from final_renderer import render_final_video
from ffmpeg import run_ffmpeg_version
from timeline_alignment import align_beats_to_video
from video_inspector import inspect_video_file
from video_timeline import build_video_timeline


CONTROLLED_SEGMENT_COUNT = 20
FINAL_OUTPUT_PATH = Path(__file__).resolve().parent.parent / "output" / "motif_stage_1_14_final.mp4"


def main():
    result = run_ffmpeg_version()

    if result.succeeded:
        print(f"Motif has started successfully. FFmpeg is available at {result.executable}.")
        print("FFmpeg version check succeeded.")
    elif not result.available:
        print(f"FFmpeg is not available: {result.error}")
    else:
        print(f"FFmpeg version check failed with return code {result.returncode}.")
        print(result.error)

    audio_path = Path(__file__).resolve().parent.parent / "assets" / "audio" / "dreams.mp3"
    inspection = inspect_audio_file(audio_path)
    if inspection.ffprobe_available:
        print("FFprobe is available through PATH.")
    else:
        print("FFprobe is not available through PATH.")

    if inspection.success and inspection.metadata is not None:
        metadata = inspection.metadata
        print(f"Audio file found: {metadata.filename}")
        print("Audio inspection succeeded.")
        print(f"Format: {metadata.format_name}")
        print(f"Duration: {metadata.duration_seconds} seconds")
        print(f"Codec: {metadata.codec}")
        print(f"Sample rate: {metadata.sample_rate} Hz")
        print(f"Channels: {metadata.channels}")
        print(f"Bitrate: {metadata.bitrate} bps")
    else:
        print(f"Audio inspection failed: {inspection.error}")

    beat_analysis = analyze_beats(audio_path)
    if beat_analysis.success:
        print("Beat analysis: OK")
        print(f"Tempo: {beat_analysis.tempo_bpm:.2f} BPM")
        print(f"Detected beats: {beat_analysis.beat_count}")
        print(f"First beat timestamps: {beat_analysis.beat_times[:5]}")

        try:
            duration = inspection.metadata.duration_seconds if inspection.metadata else None
            timeline = build_beat_timeline(beat_analysis, duration)
        except ValueError as error:
            print(f"Beat timeline failed: {error}")
        else:
            intervals = get_beat_intervals(timeline)
            print("Beat timeline: OK")
            print(f"Timeline beats: {len(timeline.beats)}")
            print(f"Timeline duration: {timeline.duration_seconds} seconds")
            print(f"Timeline tempo: {timeline.tempo_bpm:.2f} BPM")
            print("First timeline beats:")
            for beat in timeline.beats[:5]:
                print(f"  Beat {beat.index}: {beat.timestamp:.4f}s")
            print("First beat intervals:")
            for interval in intervals[:5]:
                print(f"  {interval:.4f}s")
    else:
        print(f"Beat analysis failed: {beat_analysis.error}")

    video_path = Path(__file__).resolve().parent.parent / "assets" / "video" / "Hannah & Garrett _ Off campus Scenepack 4k.mp4"
    video_inspection = inspect_video_file(video_path)
    if video_inspection.success and video_inspection.metadata is not None:
        metadata = video_inspection.metadata
        print("Video inspection: OK")
        print(f"Video file found: {metadata.filename}")
        print(f"Format: {metadata.format_name}")
        print(f"Duration: {metadata.duration_seconds} seconds")
        print(f"Resolution: {metadata.width}x{metadata.height}")
        print(f"Frame rate: {metadata.frame_rate} FPS")
        print(f"Video codec: {metadata.video_codec}")
        print(f"Pixel format: {metadata.pixel_format}")
        print(f"Audio stream: {'Yes' if metadata.has_audio else 'No'}")

        try:
            timeline = build_video_timeline(video_inspection)
        except ValueError as error:
            print(f"Video timeline failed: {error}")
        else:
            print("Video timeline: OK")
            print(f"Start: {timeline.start_seconds:.2f}s")
            print(f"End: {timeline.end_seconds:.2f}s")
            print(f"Duration: {timeline.duration_seconds:.2f}s")

            try:
                beat_timeline = build_beat_timeline(beat_analysis, inspection.metadata.duration_seconds)
                alignment = align_beats_to_video(beat_timeline=beat_timeline, video_timeline=timeline)
            except ValueError as error:
                print(f"Beat/video alignment failed: {error}")
            else:
                print("Beat/video alignment: OK")
                print(f"Total detected beats: {alignment.total_input_beats}")
                print(f"Usable beats: {len(alignment.usable_beats)}")
                print(f"Excluded beats: {alignment.excluded_beat_count}")
                print(f"Video duration: {alignment.video_duration_seconds:.2f}s")
                for index, beat in enumerate(alignment.usable_beats[:5]):
                    print(f"Aligned beat {index}: {beat.timestamp:.2f}s")

                try:
                    edit_plan = build_edit_plan(beat_timeline, timeline, alignment)
                except ValueError as error:
                    print(f"Edit plan failed: {error}")
                else:
                    print("Edit plan: OK")
                    print(f"Usable duration: {edit_plan.duration_seconds:.2f}s")
                    print(f"Aligned beats: {len(alignment.usable_beats)}")
                    print(f"Segments: {len(edit_plan.segments)}")
                    print("First segments:")
                    for segment in edit_plan.segments[:5]:
                        print(
                            f"Segment {segment.index}: {segment.start_seconds:.2f}s -> "
                            f"{segment.end_seconds:.2f}s ({segment.duration_seconds:.2f}s)"
                        )
                    batch_plan = EditPlan(
                        video_file=edit_plan.video_file,
                        duration_seconds=edit_plan.duration_seconds,
                        segments=edit_plan.segments[:CONTROLLED_SEGMENT_COUNT],
                    )
                    with tempfile.TemporaryDirectory(prefix="motif_batch_") as temporary_directory:
                        batch_result = extract_plan_clips(video_path, batch_plan, temporary_directory)
                        print("Batch extraction: OK" if batch_result.success else "Batch extraction: FAILED")
                        print(f"Requested: {batch_result.requested_count}")
                        print(f"Successful: {batch_result.successful_count}")
                        print(f"Failed: {batch_result.failed_count}")
                        for clip in batch_result.clips:
                            print(f"  {Path(clip.output_file).name}: {clip.duration_seconds:.4f}s")
                        if batch_result.success:
                            assembly_output = Path(temporary_directory) / "assembled.mp4"
                            assembly_result = assemble_clips(
                                [clip.output_file for clip in batch_result.clips],
                                assembly_output,
                            )
                            print("Assembly: OK" if assembly_result.success else "Assembly: FAILED")
                            print(f"Input clips: {assembly_result.input_count}")
                            print(f"Output: {assembly_result.output_file}")
                            print(f"Duration: {assembly_result.assembled_duration_seconds:.4f}s")
                            if assembly_result.error:
                                print(f"Assembly error: {assembly_result.error}")
                            if assembly_result.success:
                                final_result = render_final_video(
                                    assembly_result.output_file,
                                    audio_path,
                                    FINAL_OUTPUT_PATH,
                                )
                                print("Final render: OK" if final_result.success else "Final render: FAILED")
                                print(f"Output: {final_result.output_file}")
                                if final_result.final_duration_seconds is not None:
                                    print(f"Duration: {final_result.final_duration_seconds:.4f}s")
                                if final_result.success:
                                    final_inspection = inspect_video_file(final_result.output_file)
                                    if final_inspection.success and final_inspection.metadata is not None:
                                        print(f"Video streams: {final_inspection.metadata.video_stream_count}")
                                        print(f"Audio streams: {final_inspection.metadata.audio_stream_count}")
                                if final_result.error:
                                    print(f"Final render error: {final_result.error}")
    else:
        print(f"Video inspection failed: {video_inspection.error}")


if __name__ == "__main__":
    main()
