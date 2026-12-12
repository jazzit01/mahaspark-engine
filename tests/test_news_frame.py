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


def test_artwork_exists_in_both_formats():
    from PIL import Image

    land = Image.open(ROOT / "remotion/public/frames/news-landscape.jpg")
    port = Image.open(ROOT / "remotion/public/frames/news-portrait.jpg")
    assert land.size == (1920, 1080) and port.size == (1080, 1920)


def test_remotion_wiring():
    reel = (ROOT / "remotion/src/Reel.tsx").read_text(encoding="utf-8")
    frame = (ROOT / "remotion/src/NewsFrame.tsx").read_text(encoding="utf-8")
    assert "story.frame === 'news'" in reel and "FramePromo" in reel and "FrameBackground" in reel
    assert "SharedOverlay" in reel and "framed ? null" in reel  # the logo is in the artwork: no second logo layer
    assert "frame_lines" in frame and "FRAME_PORTRAIT" in frame and "FrameStory" in reel and "FRAME_LANDSCAPE" in frame
