"""Unit tests for yt-dlp-flask."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from yt_dlp_flask.app import create_app
from yt_dlp_flask.services import classify_format, format_duration, format_filesize


@pytest.fixture
def client(tmp_path: Path):
    app = create_app({"TESTING": True, "DOWNLOAD_DIR": tmp_path / "downloads"})
    return app.test_client()


def test_index_page(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"yt-dlp-flask" in resp.data


def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert "yt_dlp_version" in data
    assert isinstance(data["ffmpeg_available"], bool)


def test_info_rejects_invalid_url(client):
    resp = client.post("/api/info", json={"url": "not-a-url"})
    assert resp.status_code == 400
    assert "http://" in resp.get_json()["error"]

    resp_empty = client.post("/api/info", json={"url": "   "})
    assert resp_empty.status_code == 400


def test_info_categorizes_and_sorts_formats(client):
    sample_info = {
        "id": "abc123",
        "title": "Sample Video",
        "uploader": "Test Channel",
        "duration": 125,
        "thumbnail": "https://example.com/thumb.jpg",
        "webpage_url": "https://example.com/watch?v=abc123",
        "extractor_key": "Youtube",
        "formats": [
            {"format_id": "sb0", "ext": "mhtml", "vcodec": "none", "acodec": "none"},
            {"format_id": "18", "ext": "mp4", "width": 640, "height": 360, "vcodec": "avc1", "acodec": "mp4a", "tbr": 500},
            {"format_id": "22", "ext": "mp4", "width": 1280, "height": 720, "vcodec": "avc1", "acodec": "mp4a", "tbr": 1500},
            {"format_id": "137", "ext": "mp4", "width": 1920, "height": 1080, "fps": 30, "vcodec": "avc1", "acodec": "none", "vbr": 3200},
            {"format_id": "140", "ext": "m4a", "vcodec": "none", "acodec": "mp4a", "abr": 128},
            {"format_id": "251", "ext": "webm", "vcodec": "none", "acodec": "opus", "abr": 160},
        ],
    }

    with patch("yt_dlp_flask.services.yt_dlp.YoutubeDL") as mock_ydl_cls:
        mock_ydl = mock_ydl_cls.return_value.__enter__.return_value
        mock_ydl.extract_info.return_value = sample_info

        resp = client.post("/api/info", json={"url": "https://example.com/watch?v=abc123"})

    assert resp.status_code == 200
    data = resp.get_json()
    assert data["title"] == "Sample Video"
    assert data["duration_human"] == "2:05"
    assert [f["format_id"] for f in data["formats"]["combined"]] == ["22", "18"]
    assert [f["format_id"] for f in data["formats"]["video"]] == ["137"]
    assert [f["format_id"] for f in data["formats"]["audio"]] == ["251", "140"]


def test_download_streams_and_cleans_up(client, tmp_path: Path):
    download_root = tmp_path / "downloads"

    with patch("yt_dlp_flask.services.yt_dlp.YoutubeDL") as mock_ydl_cls:
        def fake_init(opts):
            outtmpl = opts["outtmpl"]
            job_dir = Path(outtmpl).parent
            fake_file = job_dir / "Sample [abc123].mp4"
            fake_file.write_bytes(b"fake-video-bytes")

            class _Ctx:
                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def extract_info(self, url, download=False):
                    return {"id": "abc123", "title": "Sample", "ext": "mp4"}

                def prepare_filename(self, info):
                    return str(fake_file)

            return _Ctx()

        mock_ydl_cls.side_effect = fake_init

        resp = client.post(
            "/api/download",
            json={"url": "https://example.com/watch?v=abc123", "format_id": "22"},
        )
        assert resp.status_code == 200
        assert resp.data == b"fake-video-bytes"
        resp.close()

    assert list(download_root.iterdir()) == []


def test_formatting_helpers():
    assert format_filesize(None) == "—"
    assert format_filesize(512) == "512 B"
    assert format_filesize(1024 * 1024 * 2.5) == "2.5 MB"
    assert format_duration(65) == "1:05"
    assert format_duration(3661) == "1:01:01"
    assert classify_format({"vcodec": "avc1", "acodec": "mp4a"}) == "combined"
    assert classify_format({"vcodec": "avc1", "acodec": "none"}) == "video"
    assert classify_format({"vcodec": "none", "acodec": "opus"}) == "audio"
    assert classify_format({"vcodec": "none", "acodec": "none"}) == "other"
