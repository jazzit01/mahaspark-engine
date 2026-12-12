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


def test_variant_files_exist_and_story_kind_picks_a_colour(monkeypatch):
    for name in news_frame.VARIANTS[1:]:
        for fmt in ("landscape", "portrait"):
            assert (ROOT / f"remotion/public/frames/news-{fmt}-{name}.jpg").exists()
    assert news_frame.variant_for("politics") == "blue" and news_frame.variant_for("crime") == "red"
    assert news_frame.variant_for("", "abc") in news_frame.VARIANTS  # unknown kind rotates by hash
    monkeypatch.setenv("NEWS_FRAME", "1")
    story = news_frame.attach({"story_type": "agri", "scenes": [{"headline": "x"}]})
    assert story["frame"] == "news" and story["frame_variant"] == "green"
    bulletin = news_frame.attach_bulletin({"items": [{"headline": "a"}, {"headline": "b"}]})
    assert bulletin["frame"] == "news" and bulletin["frame_variant"] in news_frame.VARIANTS


def test_recolour_only_touches_reds():
    import pytest

    pytest.importorskip("PIL")
    from PIL import Image

    import make_frame_variants as mv

    img = Image.new("RGB", (2, 1))
    img.putpixel((0, 0), (220, 20, 30))  # frame red
    img.putpixel((1, 0), (240, 240, 240))  # white panel
    out = mv.recolour(img, *mv.VARIANTS["blue"])
    r, g, b = out.getpixel((0, 0))
    assert b > r and b > g  # red became blue
    assert out.getpixel((1, 0)) == (240, 240, 240)  # the white panel is unchanged


def test_bulletin_is_wired_to_the_frame():
    reel = (ROOT / "remotion/src/bulletin/BulletinReel.tsx").read_text(encoding="utf-8")
    assert "props.frame === 'news'" in reel and "FrameBulletinItem" in reel and "FrameTicker" in reel
    assert "framed ? null" in reel  # the logo is part of the artwork
