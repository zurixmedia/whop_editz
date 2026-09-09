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


if __name__ == "__main__":
    main()
