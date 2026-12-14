"""The book promotion (scripts/promo.py + remotion/src/promo): off without a link, honest wording, wired everywhere."""

import json

import pytest

import promo
from config import ROOT


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv("PRODUCT_URL", "https://example.com/shatmarg")
    monkeypatch.delenv("PROMO_ENABLED", raising=False)


def test_nothing_is_promoted_without_a_link(monkeypatch):
    monkeypatch.delenv("PRODUCT_URL", raising=False)
    assert not promo.enabled() and promo.promo_props("x") is None and promo.description_block() == ""
    assert "promo" not in promo.attach({"promo": {"old": 1}}, "x")


def test_switch_off(on, monkeypatch):
    monkeypatch.setenv("PROMO_ENABLED", "0")
    assert not promo.enabled() and promo.promo_props("x") is None


def test_props_and_blocks_when_on(on):
    p = promo.promo_props("पुणे मेट्रो")
    assert p["name"] == "शतमार्ग" and len(p["hooks"]) == 2 and p["hooks"][0] != p["hooks"][1]
    assert promo.promo_props("पुणे मेट्रो") == p  # deterministic per video
    assert "पुस्तक मिळवा:\nhttps://example.com/shatmarg\n" in promo.description_block("youtube")  # the link alone on its line
    assert "utm_" not in promo.description_block("telegram")  # plain real link, no tracking (owner decision)
    assert promo.product_url("facebook") == promo.product_url() == "https://example.com/shatmarg"
    bio = promo.description_block("instagram")
    assert "बायोमध्ये" in bio and "https://" not in bio  # Instagram captions cannot hold a clickable link
    assert "उत्पन्नाची कोणतीही हमी नाही" in promo.description_block("youtube")  # no income promise, said plainly
    assert "audiences" not in p  # no category list on screen or in descriptions (owner)
    assert "कॅटेगरी" not in p["tagline"] and "कॅटेगरी" not in promo.description_block("youtube")
    assert (ROOT / "remotion/public" / p["cover"]).exists()


def test_launch_offer_in_marathi_digits(on, monkeypatch):
    monkeypatch.delenv("PROMO_OFFER", raising=False)
    monkeypatch.delenv("PROMO_OFFER_UNTIL", raising=False)
    o = promo.promo_props("x")["offer"]
    assert o == {"price": "₹४९", "mrp": "₹४९०", "off": "९०% सूट", "note": "मर्यादित काळासाठी"}
    block = promo.description_block("youtube")
    assert "फक्त ₹४९" in block and "₹४९०" in block and "९०% सूट" in block and "मर्यादित काळासाठी" in block
    assert "फक्त ₹४९" in promo.description_block("instagram")


def test_offer_can_be_hidden_or_expire(on, monkeypatch):
    monkeypatch.setenv("PROMO_OFFER", "0")
    assert "offer" not in promo.promo_props("x") and "फक्त" not in promo.description_block("youtube")
    monkeypatch.delenv("PROMO_OFFER")
    monkeypatch.setenv("PROMO_OFFER_UNTIL", "2020-01-01")
    assert "offer" not in promo.promo_props("x")  # the limited period is over: no claim any more
    monkeypatch.setenv("PROMO_OFFER_UNTIL", "2099-01-01")
    assert promo.promo_props("x")["offer"]["price"] == "₹४९"


def test_hooks_make_no_income_promise_and_fit_the_ribbon():
    for hook in promo.HOOKS:
        assert not any(w in hook for w in promo.BANNED_CLAIMS), hook
        assert len(hook) <= 60, hook
        assert not any(c.isascii() and c.isalpha() for c in hook), hook  # no Latin letters in on-screen hooks
    assert len(set(promo.HOOKS)) == len(promo.HOOKS)


def test_the_link_is_in_every_description(on):
    import bulletin
    import send_telegram
    import youtube_upload
    from publish_instagram import build_caption

    story = {"social_caption": "बातमी.", "five_w_one_h": {"what": "x"}, "hashtags": "#MahaSpark"}
    assert "https://example.com/shatmarg" in youtube_upload.build_reel_description(story)
    assert "https://example.com/shatmarg" in send_telegram.build_summary_message(story, "https://src")
    assert "https://example.com/shatmarg" in build_caption(story, "facebook")
    assert "https://example.com/shatmarg" not in build_caption(story)  # Instagram: link in bio
    assert "utm_" not in build_caption(story, "facebook")
    items = [{"headline": "ह", "context": "स", "start": 0}]
    props = {"items": [{"start": 0, "headline": "ह"}], "outro_start": 10, "credits": []}
    assert "https://example.com/shatmarg" in bulletin.build_description(items, props, "सकाळच्या")


def test_props_files_carry_the_promo(on, tmp_path):
    import editorial_engine as ee

    story = {"scenes": [{"headline": "पुणे मेट्रो"}]}
    path = ee.save_story(story, tmp_path / "story.json")
    assert json.loads(path.read_text(encoding="utf-8"))["promo"]["name"] == "शतमार्ग"


def test_remotion_side_is_wired():
    src = ROOT / "remotion/src"
    banner = (src / "promo/PromoBanner.tsx").read_text(encoding="utf-8")
    assert "export const PromoTop" in banner and "export const PromoCard" in banner
    assert "Math.random" not in banner and "Date.now" not in banner
    assert "<PromoTop" in (src / "Reel.tsx").read_text(encoding="utf-8")
    assert "<PromoTop" in (src / "bulletin/BulletinReel.tsx").read_text(encoding="utf-8")
    assert "<PromoTop" in (src / "long/LongVideo.tsx").read_text(encoding="utf-8")
    for f in ("Reel.tsx", "bulletin/BulletinReel.tsx", "long/LongVideo.tsx"):
        assert "<Outro promo=" in (src / f).read_text(encoding="utf-8"), f
    assert "PromoCard" in (src / "bulletin/Outro.tsx").read_text(encoding="utf-8")


def test_frame_lines_are_short_human_and_claim_free(on, monkeypatch):
    import re

    monkeypatch.delenv("PROMO_OFFER", raising=False)
    monkeypatch.delenv("PROMO_OFFER_UNTIL", raising=False)
    lines = promo.promo_props("x")["frame_lines"]
    assert len(lines) == 5 and all(len(pair) in (1, 2) for pair in lines)
    for pair in lines:
        for text in pair:
            assert len(text) <= 46 and not re.search("[A-Za-z]", text)  # fits the strip / card at 30 px
            assert not any(word in text for word in promo.BANNED_CLAIMS)
    assert lines[1] == ["शतमार्ग: प्रत्येकासाठी यात एक मार्ग आहे"]
    assert lines[2] == ["मर्यादित काळासाठी ऑफर:", "₹४९० फक्त ₹४९/- (९०% सूट)"]
    assert "फक्त ₹४९" in promo.offer_line()
    monkeypatch.setenv("PROMO_OFFER", "0")
    off = promo.promo_props("x")["frame_lines"]
    assert "₹" not in " ".join(sum(off, [])) and "मर्यादित" not in " ".join(sum(off, []))


def test_product_url_always_has_a_scheme(monkeypatch):
    monkeypatch.setenv("PRODUCT_URL", "imojo.in/abc123")
    assert promo.product_url().startswith("https://imojo.in/abc123")
    assert promo.product_url("youtube") == "https://imojo.in/abc123"  # plain by default
    monkeypatch.setenv("PRODUCT_UTM", "1")
    assert promo.product_url("youtube").startswith("https://imojo.in/abc123?utm_source=youtube")
    monkeypatch.delenv("PRODUCT_UTM")
    monkeypatch.setenv("PRODUCT_URL", "https://imojo.in/abc123")
    assert promo.product_url() == "https://imojo.in/abc123"
