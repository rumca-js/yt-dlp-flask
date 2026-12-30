"""Flask application factory and routes."""

from __future__ import annotations

import mimetypes
import os
from pathlib import Path
import shutil
from typing import Any
from urllib.parse import quote

from flask import Flask, Response, jsonify, render_template, request

from yt_dlp_flask.services import (
    InvalidURLError,
    MediaExtractionError,
    download_media,
    extract_video_info,
    get_yt_dlp_version,
    is_ffmpeg_available,
)

DEFAULT_DOWNLOAD_DIR = Path("downloads")


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_mapping(
        DOWNLOAD_DIR=Path(os.getenv("DOWNLOAD_DIR", DEFAULT_DOWNLOAD_DIR)),
    )
    if test_config:
        app.config.update(test_config)

    @app.get("/")
    def index():
        return render_template(
            "index.html",
            yt_dlp_version=get_yt_dlp_version(),
            ffmpeg_available=is_ffmpeg_available(),
        )

    @app.get("/api/health")
    def health():
        return jsonify(
            {
                "status": "ok",
                "yt_dlp_version": get_yt_dlp_version(),
                "ffmpeg_available": is_ffmpeg_available(),
            }
        )

    @app.post("/api/info")
    def api_info():
        payload = request.get_json(silent=True) or request.form
        url = payload.get("url")
        try:
            info = extract_video_info(url)
            return jsonify(info)
        except InvalidURLError as exc:
            return jsonify({"error": str(exc)}), 400
        except MediaExtractionError as exc:
            return jsonify({"error": str(exc)}), 502

    @app.post("/api/download")
    def api_download():
        payload = request.get_json(silent=True) or request.form
        url = payload.get("url")
        format_spec = payload.get("format_id") or payload.get("format") or "best"
        convert_mp3 = str(payload.get("mp3", "")).lower() in {"1", "true", "yes", "on"}

        download_dir = Path(app.config["DOWNLOAD_DIR"])
        try:
            file_path, job_dir = download_media(
                url=url,
                format_spec=format_spec,
                output_dir=download_dir,
                convert_mp3=convert_mp3,
            )
        except InvalidURLError as exc:
            return jsonify({"error": str(exc)}), 400
        except MediaExtractionError as exc:
            return jsonify({"error": str(exc)}), 502

        mime_type, _ = mimetypes.guess_type(file_path.name)
        encoded_name = quote(file_path.name)

        def generate():
            try:
                with file_path.open("rb") as handle:
                    while chunk := handle.read(65536):
                        yield chunk
            finally:
                shutil.rmtree(job_dir, ignore_errors=True)

        return Response(
            generate(),
            mimetype=mime_type or "application/octet-stream",
            headers={
                "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_name}",
            },
        )

    return app


app = create_app()


def main() -> None:
    """Run the Flask development server on port 8000 by default."""
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "6000"))
    debug = os.getenv("FLASK_DEBUG", "false").lower() in {"1", "true", "yes"}
    app.run(host=host, port=port, debug=debug)
