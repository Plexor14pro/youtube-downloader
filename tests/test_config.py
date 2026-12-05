from config import AUDIO_FORMATS, DEFAULT_QUALITY, QUALITY_MAP, VIDEO_QUALITIES, find_tool


def test_default_quality_exists():
    assert DEFAULT_QUALITY in QUALITY_MAP


def test_quality_map_is_complete():
    assert QUALITY_MAP["best"] == "bestvideo+bestaudio/best"
    assert all(isinstance(value, str) and value for value in QUALITY_MAP.values())


def test_video_qualities_match_map_order():
    assert VIDEO_QUALITIES == list(QUALITY_MAP)


def test_audio_formats_known():
    assert set(AUDIO_FORMATS) == {"m4a", "mp3", "opus", "wav"}


def test_find_tool_missing_returns_none():
    assert find_tool("definitely-not-a-real-tool-xyz") is None
