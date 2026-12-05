from pathlib import Path

import pytest

import downloader
from config import DEFAULT_QUALITY, QUALITY_MAP
from downloader import DownloadCancelled, YouTubeDownloader


class FakeYDL:
    def __init__(self, opts):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def extract_info(self, url, download=True):
        return {"title": "Video de prueba", "ext": "mp4", "id": "abc123", "duration": 90, "uploader": "Plexor14pro"}

    def prepare_filename(self, info):
        return str(Path(self.opts["outtmpl"]).parent / f"{info.get('title', 'video')}.mp4")


class FakePlaylistYDL(FakeYDL):
    def extract_info(self, url, download=True):
        return {
            "_type": "playlist",
            "title": "Mi lista",
            "entries": [
                {"title": "Uno", "ext": "mp4"},
                None,
                {"title": "Dos", "ext": "mp4"},
            ],
        }


class ErrorYDL(FakeYDL):
    def extract_info(self, url, download=True):
        raise downloader.yt_dlp.utils.DownloadError("fallo simulado")


def test_build_opts_video(tmp_path):
    dl = YouTubeDownloader(output_dir=tmp_path)
    opts = dl._build_opts()
    assert opts["format"] == QUALITY_MAP[DEFAULT_QUALITY]
    assert opts["noplaylist"] is True
    assert "postprocessors" not in opts


def test_build_opts_playlist_uses_subfolder(tmp_path):
    dl = YouTubeDownloader(output_dir=tmp_path)
    opts = dl._build_opts(playlist=True)
    assert opts["noplaylist"] is False
    assert "playlist_title" in opts["outtmpl"]


def test_build_opts_audio(tmp_path):
    dl = YouTubeDownloader(output_dir=tmp_path)
    opts = dl._build_opts(audio_only=True, audio_format="mp3")
    assert opts["format"] == "bestaudio/best"
    assert opts["postprocessors"][0]["preferredcodec"] == "mp3"


def test_build_opts_invalid_audio_format(tmp_path):
    dl = YouTubeDownloader(output_dir=tmp_path)
    with pytest.raises(ValueError):
        dl._build_opts(audio_only=True, audio_format="flac")


def test_cancel_raises_in_progress_hook():
    dl = YouTubeDownloader()
    dl.cancel()
    assert dl.cancelled
    with pytest.raises(DownloadCancelled):
        dl._on_progress({"status": "downloading"})


def test_download_returns_results(monkeypatch, tmp_path):
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYDL)
    dl = YouTubeDownloader(output_dir=tmp_path)
    results = dl.download("https://example.com/video")
    assert len(results) == 1
    assert results[0]["title"] == "Video de prueba"
    assert results[0]["error"] is None


def test_download_playlist_skips_empty_entries(monkeypatch, tmp_path):
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakePlaylistYDL)
    dl = YouTubeDownloader(output_dir=tmp_path, playlist=True)
    results = dl.download("https://example.com/lista")
    assert [item["title"] for item in results] == ["Uno", "Dos"]


def test_download_error_sets_last_error(monkeypatch, tmp_path):
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", ErrorYDL)
    dl = YouTubeDownloader(output_dir=tmp_path)
    results = dl.download("https://example.com/video")
    assert results == []
    assert "Error de descarga" in dl.last_error


def test_build_opts_with_format_id(tmp_path):
    dl = YouTubeDownloader(output_dir=tmp_path, format_id="137")
    opts = dl._build_opts()
    assert opts["format"].startswith("137+bestaudio/")


def test_get_formats_summary(monkeypatch, tmp_path):
    dl = YouTubeDownloader(output_dir=tmp_path)
    monkeypatch.setattr(dl, "list_formats", lambda url: [
        {"format_id": "137", "ext": "mp4", "height": 1080, "fps": 30, "filesize": 1000,
         "vcodec": "avc1", "acodec": "none", "format_note": "1080p"},
        {"format_id": "140", "ext": "m4a", "height": None, "vcodec": "none", "acodec": "mp4a"},
    ])
    formats = dl.get_formats("https://example.com/video")
    assert formats[0]["resolution"] == "1080p"
    assert formats[1]["resolution"] == "audio"


def test_verify_file_without_ffprobe(monkeypatch):
    monkeypatch.setattr(downloader.shutil, "which", lambda name: None)
    result = YouTubeDownloader._verify_file("no-existe.mp4")
    assert result["valid"] is False
    assert "ffprobe" in result["error"]
