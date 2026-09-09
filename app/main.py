from pathlib import Path

from audio_inspector import inspect_audio_file
from ffmpeg import run_ffmpeg_version


def main():
    result = run_ffmpeg_version()

    if result.succeeded:
        print(f"WHOP has started successfully. FFmpeg is available at {result.executable}.")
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


if __name__ == "__main__":
    main()
