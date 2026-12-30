"""Service layer wrapping yt-dlp metadata extraction and media downloads."""

from __future__ import annotations

from importlib.metadata import version as pkg_version
from pathlib import Path
import shutil
from typing import Any
import uuid

import yt_dlp


class InvalidURLError(ValueError):
    """Raised when a supplied media URL is empty or invalid."""


class MediaExtractionError(RuntimeError):
    """Raised when yt-dlp fails to extract info or download media."""


def is_ffmpeg_available() -> bool:
    """Return True if ffmpeg is available on PATH."""
    return shutil.which("ffmpeg") is not None


def get_yt_dlp_version() -> str:
    """Return the installed yt-dlp package version."""
    return pkg_version("yt-dlp")


def format_filesize(size_bytes: int | float | None) -> str:
    """Convert byte count into a human-readable string."""
    if not size_bytes or size_bytes <= 0:
        return "—"
    units = ["B", "KB", "MB", "GB", "TB"]
    size = float(size_bytes)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return "—"


def format_duration(seconds: int | float | None) -> str:
    """Convert duration in seconds into HH:MM:SS or MM:SS."""
    if seconds is None or seconds < 0:
        return "—"
    total = int(seconds)
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def validate_url(url: str | None) -> str:
    """Validate and normalize a media URL."""
    cleaned = (url or "").strip()
    if not cleaned:
        raise InvalidURLError("Please provide a media URL.")
    if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
        raise InvalidURLError("URL must start with http:// or https://.")
    return cleaned


def classify_format(fmt: dict[str, Any]) -> str:
    """Classify a yt-dlp format entry into combined, video, audio, or other."""
    vcodec = fmt.get("vcodec") or "none"
    acodec = fmt.get("acodec") or "none"
    has_video = vcodec != "none"
    has_audio = acodec != "none"

    if has_video and has_audio:
        return "combined"
    if has_video:
        return "video"
    if has_audio:
        return "audio"
    return "other"


def serialize_format(fmt: dict[str, Any]) -> dict[str, Any]:
    """Extract UI-friendly fields from a raw yt-dlp format dictionary."""
    category = classify_format(fmt)
    width = fmt.get("width")
    height = fmt.get("height")
    if width and height:
        resolution = f"{width}x{height}"
    elif height:
        resolution = f"{height}p"
    elif category == "audio":
        resolution = "Audio only"
    else:
        resolution = fmt.get("resolution") or "—"

    size_bytes = fmt.get("filesize") or fmt.get("filesize_approx")
    tbr = fmt.get("tbr")
    abr = fmt.get("abr")
    vbr = fmt.get("vbr")

    return {
        "format_id": str(fmt.get("format_id", "")),
        "ext": fmt.get("ext") or "—",
        "category": category,
        "resolution": resolution,
        "height": height or 0,
        "fps": fmt.get("fps"),
        "vcodec": fmt.get("vcodec") or "none",
        "acodec": fmt.get("acodec") or "none",
        "tbr": round(tbr, 1) if isinstance(tbr, (int, float)) else None,
        "abr": round(abr, 1) if isinstance(abr, (int, float)) else None,
        "vbr": round(vbr, 1) if isinstance(vbr, (int, float)) else None,
        "filesize": size_bytes,
        "filesize_human": format_filesize(size_bytes),
        "format_note": fmt.get("format_note") or "",
        "protocol": fmt.get("protocol") or "",
    }


def extract_video_info(url: str) -> dict[str, Any]:
    """Fetch metadata and categorized available formats without downloading."""
    clean_url = validate_url(url)
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(clean_url, download=False)
    except Exception as exc:
        raise MediaExtractionError(f"Failed to fetch video info: {exc}") from exc

    if not info:
        raise MediaExtractionError("No media information returned for this URL.")

    categorized: dict[str, list[dict[str, Any]]] = {
        "combined": [],
        "video": [],
        "audio": [],
    }

    for raw_fmt in info.get("formats") or []:
        serialized = serialize_format(raw_fmt)
        cat = serialized["category"]
        if cat in categorized and serialized["format_id"]:
            categorized[cat].append(serialized)

    categorized["combined"].sort(
        key=lambda f: (f["height"], f["tbr"] or 0),
        reverse=True,
    )
    categorized["video"].sort(
        key=lambda f: (f["height"], f["fps"] or 0, f["vbr"] or f["tbr"] or 0),
        reverse=True,
    )
    categorized["audio"].sort(
        key=lambda f: (f["abr"] or f["tbr"] or 0),
        reverse=True,
    )

    return {
        "id": info.get("id") or "",
        "title": info.get("title") or "Untitled media",
        "uploader": info.get("uploader") or info.get("channel") or "Unknown",
        "duration": info.get("duration"),
        "duration_human": format_duration(info.get("duration")),
        "view_count": info.get("view_count"),
        "thumbnail": info.get("thumbnail") or "",
        "webpage_url": info.get("webpage_url") or clean_url,
        "extractor": info.get("extractor_key") or info.get("extractor") or "",
        "ffmpeg_available": is_ffmpeg_available(),
        "formats": categorized,
    }


def download_media(
    url: str,
    format_spec: str,
    output_dir: Path,
    convert_mp3: bool = False,
) -> tuple[Path, Path]:
    """Download media into an isolated job directory and return (file_path, job_dir)."""
    clean_url = validate_url(url)
    selected_format = (format_spec or "").strip() or "best"

    output_dir.mkdir(parents=True, exist_ok=True)
    job_dir = output_dir / uuid.uuid4().hex
    job_dir.mkdir(parents=True, exist_ok=True)

    ydl_opts: dict[str, Any] = {
        "format": selected_format,
        "outtmpl": str(job_dir / "%(title).120B [%(id)s].%(ext)s"),
        "restrictfilenames": True,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }

    if convert_mp3 and is_ffmpeg_available():
        ydl_opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ]

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(clean_url, download=True)
            expected = Path(ydl.prepare_filename(info))
    except Exception as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise MediaExtractionError(f"Download failed: {exc}") from exc

    if expected.is_file():
        return expected, job_dir

    candidates = [
        p for p in job_dir.iterdir()
        if p.is_file() and not p.name.endswith(".part")
    ]
    if candidates:
        return candidates[0], job_dir

    shutil.rmtree(job_dir, ignore_errors=True)
    raise MediaExtractionError("Download completed but output file was not found.")
