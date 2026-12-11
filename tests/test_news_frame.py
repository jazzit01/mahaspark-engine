"""The white-panel news frame: off unless NEWS_FRAME=1 and the artwork exists; wired in Remotion for reels and Shorts."""

import news_frame
from config import ROOT


def test_off_by_default(monkeypatch):
    monkeypatch.delenv("NEWS_FRAME", raising=False)
    assert not news_frame.enabled()
    assert "frame" not in news_frame.attach({"frame": "news"})


def test_on_with_the_variable(monkeypatch):
    monkeypatch.setenv("NEWS_FRAME", "1")
    assert news_frame.enabled() and news_frame.attach({})["frame"] == "news"
    monkeypatch.setenv("NEWS_FRAME", "0")
    assert not news_frame.enabled()


def _jpeg_size(path):
    """Width and height of a JPEG from its header (no imaging library is installed in CI)."""
    data = path.read_bytes()
    i = 2
    while i < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            return int.from_bytes(data[i + 7 : i + 9], "big"), int.from_bytes(data[i + 5 : i + 7], "big")
        i += 2 + int.from_bytes(data[i + 2 : i + 4], "big")
    raise AssertionError("no JPEG size found")


def test_artwork_exists_in_both_formats():
    assert _jpeg_size(ROOT / "remotion/public/frames/news-landscape.jpg") == (1920, 1080)
    assert _jpeg_size(ROOT / "remotion/public/frames/news-portrait.jpg") == (1080, 1920)


def test_remotion_wiring():
    reel = (ROOT / "remotion/src/Reel.tsx").read_text(encoding="utf-8")
    frame = (ROOT / "remotion/src/NewsFrame.tsx").read_text(encoding="utf-8")
    assert "story.frame === 'news'" in reel and "FramePromo" in reel and "FrameBackground" in reel
    assert "SharedOverlay" in reel and "framed ? null" in reel  # the logo is in the artwork: no second logo layer
    assert "promo.offer" in frame and "FRAME_PORTRAIT" in frame and "FRAME_LANDSCAPE" in frame
