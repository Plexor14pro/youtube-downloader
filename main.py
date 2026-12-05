#!/usr/bin/env python3
"""YouTube Downloader - GUI por defecto y CLI con argumentos."""

import argparse
import sys
from pathlib import Path

from config import (
    APP_NAME,
    APP_VERSION,
    AUDIO_FORMATS,
    DEFAULT_AUDIO_FORMAT,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_QUALITY,
    QUALITY_MAP,
    VIDEO_QUALITIES,
    has_ffmpeg,
)
from downloader import DownloadCancelled, YouTubeDownloader
from utils import format_duration, format_size, is_url


def progress_hook(d):
    if d["status"] == "downloading":
        downloaded = d.get("downloaded_bytes", 0)
        total = d.get("total_bytes") or d.get("total_bytes_estimate", 0)
        speed = d.get("speed", 0)
        eta = d.get("eta")
        if total > 0:
            pct = (downloaded / total) * 100
            bar_len = 30
            filled = int(bar_len * pct / 100)
            bar = "#" * filled + "-" * (bar_len - filled)
            spd = f"{format_size(speed)}/s" if speed else "?"
            eta_txt = format_duration(eta) if eta else "--:--"
            print(f"\r[{bar}] {pct:.1f}% {format_size(downloaded)}/{format_size(total)} @ {spd} ETA {eta_txt}  ", end="", flush=True)
    elif d["status"] == "finished":
        print("\n[OK] Procesando...")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="youtube-downloader",
        description="Descarga videos, playlists y audio con yt-dlp.",
    )
    parser.add_argument("urls", nargs="*", metavar="URL", help="URL(s) a descargar")
    parser.add_argument("-u", "--url", action="append", default=[], dest="url_args", help="URL a descargar (se puede repetir)")
    parser.add_argument("-q", "--quality", default=DEFAULT_QUALITY, choices=VIDEO_QUALITIES, help="Calidad de video")
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT_DIR, help="Carpeta de destino")
    parser.add_argument("-a", "--audio-only", action="store_true", help="Descargar solo audio")
    parser.add_argument("-f", "--audio-format", default=DEFAULT_AUDIO_FORMAT, choices=list(AUDIO_FORMATS), help="Formato de audio")
    parser.add_argument("-p", "--playlist", action="store_true", help="Descargar la playlist completa")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {APP_VERSION}")
    return parser


def cli_main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    urls = args.urls + args.url_args

    if not urls:
        parser.print_help()
        return 1

    invalid = [u for u in urls if not is_url(u)]
    if invalid:
        for url in invalid:
            print(f"Error: URL invalida: {url}")
        return 2

    if not has_ffmpeg():
        print("Aviso: ffmpeg/ffprobe no encontrado. Algunas calidades y la conversion de audio pueden fallar.")

    exit_code = 0
    for url in urls:
        print(f"\n==> {url}")
        dl = YouTubeDownloader(
            output_dir=args.output,
            quality=args.quality,
            progress_hook=progress_hook,
            playlist=args.playlist,
        )
        try:
            results = dl.download(url, audio_only=args.audio_only, audio_format=args.audio_format)
        except DownloadCancelled:
            print("\nCancelado")
            return 130

        if not results:
            print(f"[ERROR] {dl.last_error or 'No se descargo nada'}")
            exit_code = 1
            continue

        for item in results:
            if item.get("error"):
                print(f"[ERROR] {item.get('title')}: {item['error']}")
                exit_code = 1
            else:
                print(f"[OK] {item.get('title')}")
                print(f"     {item.get('filepath')}")

    return exit_code


def main() -> None:
    try:
        if len(sys.argv) > 1:
            sys.exit(cli_main())
        from gui import run
        run()
    except KeyboardInterrupt:
        print("\nCancelado")
        sys.exit(130)


if __name__ == "__main__":
    main()
