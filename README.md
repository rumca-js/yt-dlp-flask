# yt-dlp-flask

A modern Flask web interface for `yt-dlp`, managed with Python Poetry, that lets you inspect all available media formats (video+audio, video-only, audio-only) and download them directly.

## Features

- Modern dark-mode responsive UI
- Inspects video metadata (thumbnail, title, uploader, duration) before downloading
- Lists all available formats grouped into **Video + Audio**, **Video Only**, and **Audio Only** with resolution, FPS, codecs, bitrate, and file size
- Quick download presets (Best Single File, Best Audio, plus Best Video+Audio Merge and MP3 extraction when `ffmpeg` is installed)
- Custom Video + Audio stream merging when `ffmpeg` is available
- Runs on port `8000` by default

## Requirements

- Python `>=3.10`
- [Poetry](https://python-poetry.org/)
- Optional: `ffmpeg` on `PATH` (for merging separate video/audio streams or extracting MP3)

## Setup & Run

```bash
poetry install
poetry run yt-dlp-flask
```

Or run via Flask / Python module:

```bash
poetry run python -m yt_dlp_flask
```

Open `http://localhost:8000` in your browser.

## Environment Variables

- `HOST`: Bind address (default: `0.0.0.0`)
- `PORT`: Server port (default: `8000`)
- `FLASK_DEBUG`: Set to `true` or `1` to enable Flask debug mode (default: `false`)
- `DOWNLOAD_DIR`: Temporary directory for in-flight downloads (default: `downloads`)

## Running Tests

```bash
poetry run pytest
```
