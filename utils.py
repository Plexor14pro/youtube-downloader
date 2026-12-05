"""Utilidades pequenas compartidas por la CLI y la GUI."""

from urllib.parse import urlparse


def is_url(text: str) -> bool:
    """True si el texto parece una URL http(s) valida."""
    if not text or not text.strip():
        return False
    try:
        parsed = urlparse(text.strip())
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def format_size(size_bytes) -> str:
    """Formatea bytes como B/KB/MB/GB/TB."""
    if not size_bytes:
        return "?"
    size = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024:
            return f"{size:.1f}{unit}"
        size /= 1024
    return f"{size:.1f}TB"


def format_duration(seconds) -> str:
    """Formatea segundos como mm:ss o h:mm:ss."""
    if not seconds:
        return "--:--"
    seconds = int(seconds)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"
