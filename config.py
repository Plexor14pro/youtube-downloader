"""Configuracion global, formatos soportados y localizacion de dependencias."""

import os
import shutil
import sys
from pathlib import Path

APP_NAME = "YouTube Downloader"
APP_VERSION = "2.1.0"

# ---------------------------------------------------------------------------
# Dependencias externas (ffmpeg / ffprobe / deno)
# ---------------------------------------------------------------------------

_EXE = ".exe" if sys.platform == "win32" else ""
_PACKAGE_HINTS = {"ffmpeg": "ffmpeg", "ffprobe": "ffmpeg", "deno": "deno"}


def _candidate_dirs(tool: str) -> list[Path]:
    """Directorios donde suele instalarse la herramienta fuera del PATH."""
    dirs: list[Path] = []

    env_dir = os.environ.get(f"{tool.upper()}_DIR")
    if env_dir:
        dirs.append(Path(env_dir))

    if sys.platform == "win32":
        local = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        dirs += [
            local / "Microsoft" / "WinGet" / "Links",
            program_files / "ffmpeg" / "bin",
            Path(r"C:\ffmpeg\bin"),
        ]
        winget = local / "Microsoft" / "WinGet" / "Packages"
        hint = _PACKAGE_HINTS.get(tool, tool)
        if winget.is_dir():
            for pkg in winget.iterdir():
                if hint.lower() not in pkg.name.lower():
                    continue
                for match in pkg.rglob(tool + _EXE):
                    dirs.append(match.parent)
                    break
    return dirs


def find_tool(name: str) -> str | None:
    """Devuelve la ruta absoluta de una herramienta externa o None."""
    found = shutil.which(name)
    if found:
        return found
    for directory in _candidate_dirs(name):
        candidate = directory / (name + _EXE)
        if candidate.is_file():
            return str(candidate)
    return None


def ensure_tool_paths() -> None:
    """Agrega al PATH los directorios de ffmpeg/ffprobe/deno si existen."""
    for tool in ("ffmpeg", "ffprobe", "deno"):
        exe = find_tool(tool)
        if not exe:
            continue
        directory = str(Path(exe).parent)
        path = os.environ.get("PATH", "")
        if directory not in path.split(os.pathsep):
            os.environ["PATH"] = directory + os.pathsep + path


def has_ffmpeg() -> bool:
    """True si ffmpeg y ffprobe estan disponibles."""
    return find_tool("ffmpeg") is not None and find_tool("ffprobe") is not None


ensure_tool_paths()

# ---------------------------------------------------------------------------
# Descargas
# ---------------------------------------------------------------------------

DEFAULT_OUTPUT_DIR = Path.home() / "Downloads" / "YouTube"
DEFAULT_QUALITY = "1080p"
DEFAULT_AUDIO_FORMAT = "m4a"

# Prioridad: bestvideo+bestaudio para garantizar merge correcto con ffmpeg.
# El ultimo fallback garantiza que siempre se descargue algo.


def _video_format(height: int) -> str:
    return (
        f"bestvideo[height<={height}][ext=mp4]+bestaudio[ext=m4a]/"
        f"bestvideo[height<={height}]+bestaudio/"
        f"best[height<={height}]/"
        "bestvideo+bestaudio/best"
    )


QUALITY_MAP = {
    "best": "bestvideo+bestaudio/best",
    "2160p": _video_format(2160),
    "1440p": _video_format(1440),
    "1080p": _video_format(1080),
    "720p": _video_format(720),
    "480p": _video_format(480),
    "360p": "18/" + _video_format(360),
}

# Formatos de audio soportados por el postprocesador de ffmpeg.
AUDIO_FORMATS = {
    "m4a": {"quality": "192"},
    "mp3": {"quality": "192"},
    "opus": {"quality": "160"},
    "wav": {"quality": "0"},
}

VIDEO_QUALITIES = list(QUALITY_MAP)


class Colors:
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    END = "\033[0m"
    BOLD = "\033[1m"
