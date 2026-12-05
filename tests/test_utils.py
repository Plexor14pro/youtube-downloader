from utils import format_duration, format_size, is_url


def test_is_url_accepts_http_and_https():
    assert is_url("https://youtube.com/watch?v=abc")
    assert is_url("http://example.com/video")


def test_is_url_rejects_invalid_values():
    assert not is_url("")
    assert not is_url("   ")
    assert not is_url("youtube.com/watch?v=abc")
    assert not is_url("ftp://example.com/file")


def test_format_size_units():
    assert format_size(None) == "?"
    assert format_size(512) == "512.0B"
    assert format_size(2048) == "2.0KB"
    assert format_size(5 * 1024 * 1024) == "5.0MB"


def test_format_duration():
    assert format_duration(None) == "--:--"
    assert format_duration(65) == "01:05"
    assert format_duration(3725) == "1:02:05"
