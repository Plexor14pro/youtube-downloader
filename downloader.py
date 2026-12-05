"""Logica de descarga basada en yt-dlp."""

import json
import os
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any, Callable, Dict, Optional

import yt_dlp

from config import AUDIO_FORMATS, DEFAULT_AUDIO_FORMAT, DEFAULT_OUTPUT_DIR, DEFAULT_QUALITY, QUALITY_MAP


class DownloadCancelled(Exception):
    """Se lanza cuando el usuario cancela una descarga."""


class YouTubeDownloader:
    def __init__(
        self,
        output_dir: Optional[Path] = None,
        quality: str = DEFAULT_QUALITY,
        progress_hook: Optional[Callable] = None,
        playlist: bool = False,
        format_id: Optional[str] = None,
    ):
        self.output_dir = Path(output_dir) if output_dir else DEFAULT_OUTPUT_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.quality = quality
        self.progress_hook = progress_hook
        self.playlist = playlist
        self.format_id = format_id
        self.last_error: Optional[str] = None
        self._cancel_event = threading.Event()

    # ------------------------------------------------------------------
    # Cancelacion
    # ------------------------------------------------------------------

    def cancel(self) -> None:
        """Pide cancelar la descarga en curso."""
        self._cancel_event.set()

    @property
    def cancelled(self) -> bool:
        return self._cancel_event.is_set()

    def _check_cancel(self) -> None:
        if self._cancel_event.is_set():
            raise DownloadCancelled("Descarga cancelada por el usuario")

    # ------------------------------------------------------------------
    # Verificacion del archivo final
    # ------------------------------------------------------------------

    @staticmethod
    def _verify_file(filepath: str) -> Dict[str, Any]:
        """Verifica que el archivo tenga video y audio usando ffprobe."""
        result: Dict[str, Any] = {"valid": False, "has_video": False, "has_audio": False, "error": None}
        ffprobe = shutil.which("ffprobe")
        if not ffprobe:
            result["error"] = "ffprobe no encontrado en PATH"
            return result

        try:
            proc = subprocess.run(
                [ffprobe, "-v", "quiet", "-show_streams", "-print_format", "json", filepath],
                capture_output=True, text=True, timeout=30,
            )
            probe = json.loads(proc.stdout or "{}")
            streams = probe.get("streams", [])
            result["has_video"] = any(s.get("codec_type") == "video" for s in streams)
            result["has_audio"] = any(s.get("codec_type") == "audio" for s in streams)
            result["valid"] = result["has_video"] and result["has_audio"]
            if not result["valid"]:
                missing = []
                if not result["has_video"]:
                    missing.append("video")
                if not result["has_audio"]:
                    missing.append("audio")
                result["error"] = f"Archivo sin {' y '.join(missing)}"
        except (subprocess.TimeoutExpired, json.JSONDecodeError, FileNotFoundError) as e:
            result["error"] = str(e)

        return result

    # ------------------------------------------------------------------
    # Opciones de yt-dlp
    # ------------------------------------------------------------------

    def _build_opts(self, audio_only: bool = False, audio_format: str = DEFAULT_AUDIO_FORMAT, playlist: Optional[bool] = None) -> dict:
        """Construye las opciones de yt-dlp."""
        playlist = self.playlist if playlist is None else playlist
        if audio_only:
            if audio_format not in AUDIO_FORMATS:
                raise ValueError(f"Formato de audio no soportado: {audio_format}")
            fmt = "bestaudio/best"
        elif self.format_id:
            # Si el formato elegido es solo video, se le agrega el mejor audio.
            fmt = f"{self.format_id}+bestaudio/{self.format_id}"
        else:
            fmt = QUALITY_MAP.get(self.quality, QUALITY_MAP[DEFAULT_QUALITY])

        template = "%(title)s.%(ext)s"
        if playlist:
            template = "%(playlist_title|Descargas)s/" + template

        opts = {
            "format": fmt,
            "merge_output_format": "mp4",
            "outtmpl": str(self.output_dir / template),
            "noplaylist": not playlist,
            "ignoreerrors": playlist,
            "quiet": True,
            "no_warnings": True,
            "retries": 5,
            "fragment_retries": 5,
            "socket_timeout": 30,
            "nocheckcertificate": True,
            "continuedl": True,
            "windowsfilenames": os.name == "nt",
            "progress_hooks": [self._on_progress] if self.progress_hook else [],
            "http_headers": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
            },
        }

        if audio_only:
            opts["postprocessors"] = [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": audio_format,
                "preferredquality": AUDIO_FORMATS[audio_format].get("quality", "192"),
            }]

        return opts

    def _on_progress(self, d: Dict[str, Any]) -> None:
        self._check_cancel()
        if self.progress_hook:
            self.progress_hook(d)

    # ------------------------------------------------------------------
    # Descarga
    # ------------------------------------------------------------------

    def _entry_result(self, ydl: "yt_dlp.YoutubeDL", info: Dict[str, Any], audio_only: bool, audio_format: str) -> Dict[str, Any]:
        filepath = ydl.prepare_filename(info)
        if audio_only:
            base = filepath.rsplit(".", 1)[0] if "." in filepath else filepath
            candidate = base + "." + audio_format
            if os.path.exists(candidate):
                filepath = candidate
        elif not os.path.exists(filepath):
            merged = filepath.rsplit(".", 1)[0] + ".mp4"
            if os.path.exists(merged):
                filepath = merged

        result: Dict[str, Any] = {
            "title": info.get("title"),
            "filepath": filepath,
            "duration": info.get("duration"),
            "uploader": info.get("uploader"),
            "error": None,
        }

        if not audio_only and os.path.isfile(filepath):
            verification = self._verify_file(filepath)
            if not verification["valid"]:
                result["error"] = verification.get("error") or "Archivo invalido"
                self.last_error = result["error"]

        return result

    def download(self, url: str, audio_only: bool = False, audio_format: str = DEFAULT_AUDIO_FORMAT) -> list[Dict[str, Any]]:
        """Descarga la URL (video o playlist) y retorna la lista de resultados.

        Lanza DownloadCancelled si se cancela. En caso de error retorna la lista
        (posiblemente vacia) y guarda el mensaje en last_error.
        """
        self.last_error = None
        results: list[Dict[str, Any]] = []
        opts = self._build_opts(audio_only=audio_only, audio_format=audio_format)

        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
                if not info:
                    return results
                entries = info.get("entries") if info.get("_type") == "playlist" else None
                if entries is None:
                    entries = [info]
                for entry in entries:
                    if not entry:
                        continue
                    results.append(self._entry_result(ydl, entry, audio_only, audio_format))
                return results
        except DownloadCancelled:
            raise
        except yt_dlp.utils.DownloadError as e:
            self.last_error = f"Error de descarga: {e}"
        except Exception as e:
            self.last_error = f"Error inesperado: {e}"
        return results

    # ------------------------------------------------------------------
    # Inspeccion sin descargar
    # ------------------------------------------------------------------

    def list_formats(self, url: str) -> list:
        """Lista los formatos disponibles de una URL."""
        opts = {"quiet": True, "no_warnings": True, "skip_download": True}
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
                return info.get("formats", []) if info else []
        except Exception as e:
            self.last_error = str(e)
            return []

    def get_formats(self, url: str) -> list[Dict[str, Any]]:
        """Devuelve los formatos disponibles resumidos para mostrar al usuario."""
        summary: list[Dict[str, Any]] = []
        for f in self.list_formats(url):
            height = f.get("height")
            summary.append({
                "id": f.get("format_id"),
                "ext": f.get("ext"),
                "resolution": f.get("resolution") or (f"{height}p" if height else "audio"),
                "fps": f.get("fps"),
                "filesize": f.get("filesize") or f.get("filesize_approx"),
                "vcodec": f.get("vcodec"),
                "acodec": f.get("acodec"),
                "note": f.get("format_note") or "",
            })
        return summary

    def get_info(self, url: str) -> Optional[Dict[str, Any]]:
        """Obtiene informacion del video o playlist sin descargar."""
        opts = {"quiet": True, "no_warnings": True, "skip_download": True}
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if not info:
                    return None
                if info.get("_type") == "playlist":
                    entries = [e for e in (info.get("entries") or []) if e]
                    return {
                        "title": info.get("title"),
                        "is_playlist": True,
                        "entries": len(entries),
                        "uploader": info.get("uploader"),
                    }
                return {
                    "title": info.get("title"),
                    "duration": info.get("duration"),
                    "uploader": info.get("uploader"),
                    "view_count": info.get("view_count"),
                    "is_playlist": False,
                }
        except Exception as e:
            self.last_error = str(e)
            return None
