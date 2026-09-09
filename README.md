# WHOP

WHOP is an AI-assisted video editing application. Its long-term vision is to
analyze music and video, build intelligent timelines, synchronize edits to
music, apply effects, and generate polished short-form edits.

The project is being built progressively through small checkpoints. The
current stage is **Stage 1: Beat-Sync Foundation**, and this repository is at
**Checkpoint 1.3: Load and Inspect an Audio File**.

## Checkpoint 1.3

This checkpoint adds a small standard-library module that resolves FFprobe
through the system `PATH`, inspects `assets/audio/dreams.mp3` using JSON output,
and returns basic audio metadata. The current implementation intentionally does
not include beat detection, BPM detection, waveform generation, audio feature
extraction, video processing, editing, rendering, effects, transitions, AI, or
other future-stage functionality.

## Setup on Windows

Create the virtual environment with the installed Python version:

```powershell
py -3.14 -m venv .venv
```

Activate it in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

For Command Prompt, use:

```bat
.venv\Scripts\activate.bat
```

There are currently no external dependencies. Later checkpoints will add
dependencies to `requirements.txt` only when they are genuinely needed. They
can then be installed with:

```powershell
py -m pip install -r requirements.txt
```

## Run

From the project root:

```powershell
py app\main.py
```

The application checks FFmpeg availability, inspects the test audio file with
FFprobe, and prints the extracted metadata.

## Project Structure

```text
app/                 Python application code
assets/audio/        Local audio assets
assets/video/        Local video assets
output/              Generated output files
tests/               Tests added by future checkpoints
requirements.txt     External Python dependencies, currently empty
```
