"""Small helpers for communicating with the FFmpeg executable."""

from dataclasses import dataclass
import shutil
import subprocess


@dataclass
class FFmpegResult:
    """The result of attempting to run ``ffmpeg -version``."""

    available: bool
    succeeded: bool
    executable: str | None
    returncode: int | None
    output: str
    error: str


def run_ffmpeg_version(executable_name: str = "ffmpeg") -> FFmpegResult:
    """Run FFmpeg's version command using an executable found on PATH."""
    executable_path = shutil.which(executable_name)

    if executable_path is None:
        return FFmpegResult(
            available=False,
            succeeded=False,
            executable=None,
            returncode=None,
            output="",
            error=f"FFmpeg executable not found on PATH: {executable_name}",
        )

    try:
        completed_process = subprocess.run(
            [executable_path, "-version"],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return FFmpegResult(
            available=False,
            succeeded=False,
            executable=executable_path,
            returncode=None,
            output="",
            error=f"FFmpeg executable could not be started: {executable_path}",
        )

    output = completed_process.stdout or completed_process.stderr
    return FFmpegResult(
        available=True,
        succeeded=completed_process.returncode == 0,
        executable=executable_path,
        returncode=completed_process.returncode,
        output=output,
        error=completed_process.stderr if completed_process.returncode != 0 else "",
    )