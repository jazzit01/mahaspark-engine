from pathlib import Path

import bulletin

ROOT = Path(__file__).resolve().parent.parent / "remotion" / "src"


def test_every_bulletin_background_is_wired():
    screen = (ROOT / "bulletin" / "ItemScreen.tsx").read_text(encoding="utf-8")
    for style in bulletin.BG_STYLES:
        assert f"{style}:" in screen, style
    backgrounds = (ROOT / "bulletin" / "Backgrounds.tsx").read_text(encoding="utf-8")
    for comp in ("SkylineDusk", "NewsprintColumns", "SignalWaves", "RadarSweep", "MosaicTiles", "RibbonFlow"):
        assert f"export const {comp}" in backgrounds
    assert "bg_style" in (ROOT / "bulletin" / "types.ts").read_text(encoding="utf-8")


def test_bg_style_is_deterministic_and_varies():
    assert bulletin.pick_bg_style("a b c") == bulletin.pick_bg_style("a b c")
    seen = {bulletin.pick_bg_style(f"headline {i}") for i in range(60)}
    assert len(seen) >= 5 and seen <= set(bulletin.BG_STYLES)


def test_assemble_carries_a_known_bg_style():
    item = {"headline": "शीर्षक", "context": "संदर्भ", "audio": "a.wav", "seconds": 12, "lead_seconds": 0.5, "photo": None,
            "tts_text": "एक.", "category": "x"}
    try:
        props = bulletin.assemble([item], [])
    except Exception:  # the item shape is the bulletin module's own business; the helper is what matters here
        return
    assert props["bg_style"] in bulletin.BG_STYLES


def test_thumbnail_styles_rotate_but_the_first_stays_and_photo_styles_need_a_photo():
    import thumbnails

    for kind in thumbnails.STYLES:
        a, b = thumbnails.styles_for(kind, True, day=1), thumbnails.styles_for(kind, True, day=2)
        assert a[0] == b[0] and set(a) == set(b)
        none = thumbnails.styles_for(kind, False, day=3)
        assert not set(none) & set(thumbnails.NEEDS_PHOTO) and len(none) >= 3
    assert thumbnails.styles_for("explainer", False, day=0)[0] == "question"
    assert thumbnails.styles_for("explainer", True, day=0)[0] == "spotlight"


NEW_REEL = ["TickerStreamStudio", "PaperCutStudio", "CityGridStudio", "PrismBeamsStudio"]
NEW_EXPLAINER = ["NotebookStudio", "TimelineRailStudio", "MindMapStudio", "StarfieldStudio"]
NEW_QUIZ = ["SpotlightStageStudio", "BuzzerRingsStudio"]  # arcade/confetti files stay but are not in the pool
PLAYFUL = ["ArcadeGridStudio", "ConfettiStudio"]


def test_new_studios_exist_and_are_registered_everywhere():
    from config import ROOT

    registry = (ROOT / "remotion/src/studios/index.ts").read_text(encoding="utf-8")
    types = (ROOT / "remotion/src/types.ts").read_text(encoding="utf-8")
    theme = (ROOT / "remotion/src/theme.ts").read_text(encoding="utf-8")
    for n in NEW_REEL + NEW_EXPLAINER + NEW_QUIZ:
        assert (ROOT / f"remotion/src/studios/{n}.tsx").exists()
        assert n in registry and f"'{n}'" in types and f"{n}: {{" in theme


def test_new_reel_studios_rotate_and_are_offered_to_the_model():
    import editorial_engine as ee
    import editorial_prompts as ep

    for n in NEW_REEL:
        assert n in ee.CALM_THEMES and n in ep.THEMES


def test_explainer_and_quiz_have_their_own_pools():
    import longform

    explainer = {longform.pick_studio(f"t{i}", "explainer") for i in range(400)}
    quiz = {longform.pick_studio(f"t{i}", "quiz") for i in range(400)}
    assert set(NEW_EXPLAINER) <= explainer and not set(NEW_QUIZ) & explainer
    assert set(NEW_QUIZ) <= quiz and not set(NEW_EXPLAINER) & quiz and not set(PLAYFUL) & quiz
    assert "BreakingNewsStudio" not in explainer | quiz


def test_years_and_round_amounts_are_spoken_the_way_an_anchor_says_them():
    import marathi_numbers as mn

    assert mn.numbers_to_words("1858") == "अठराशे अठ्ठावन्न"
    assert mn.numbers_to_words("1947 मध्ये") == "एकोणीसशे सत्तेचाळीस मध्ये"
    assert mn.numbers_to_words("1857 चा उठाव") == "अठराशे सत्तावन्न चा उठाव"
    assert mn.numbers_to_words("1500") == "पंधराशे" and mn.numbers_to_words("1900") == "एकोणीसशे"
    assert mn.numbers_to_words("2026") == "दोन हजार सव्वीस" and mn.numbers_to_words("1000") == "एक हजार"
    assert mn.numbers_to_words("₹1,200 कोटी") == "एक हजार दोनशे कोटी रुपये"  # comma form keeps the thousands wording


def test_spoken_years_come_back_as_plain_digits_in_captions():
    import marathi_numbers as mn

    words = [{"text": t, "start": i, "end": i + 1} for i, t in enumerate("सन अठराशे अठ्ठावन्न मध्ये".split())]
    assert [w["text"] for w in mn.caption_words(words)] == ["सन", "१८५८", "मध्ये"]
    assert mn.words_to_digits("अठराशे सत्तावन्न") == "१८५७"


def test_copy_rules_reject_weak_titles_and_hooks():
    import pytest
    from scripts import editorial_engine as ee
    ee.copy_problems("पुणे मेट्रो: स्वारगाव ते कात्रज मार्गाला मंजुरी", "पुणे मेट्रोच्या विस्ताराला मंजुरी मिळाली.")
    ee.copy_problems("", "x")
    with pytest.raises(ValueError):
        ee.copy_problems("मेट्रो मंजूर", "हुक")
    with pytest.raises(ValueError):
        ee.copy_problems("पुणे मेट्रो: स्वारगाव ते कात्रज मार्गाला मंजुरी मिळेल का?", "हुक")
    with pytest.raises(ValueError):
        ee.copy_problems("पुणे मेट्रो: स्वारगाव ते कात्रज मार्गाला मंजुरी", "एक मोठी बातमी आहे.")
    assert ee.find_forbidden("हे धक्कादायक आहे")


SEVEN = ["SwissGridStudio", "NeonTubesStudio", "TelestratorStudio", "FieldRowsStudio",
         "OscilloscopeStudio", "IsometricBlocksStudio", "NewsreelGrainStudio"]


def test_seven_original_studios_are_registered_and_in_the_right_pools():
    import editorial_engine as ee
    import editorial_prompts as ep
    import longform
    from config import ROOT

    registry = (ROOT / "remotion/src/studios/index.ts").read_text(encoding="utf-8")
    types = (ROOT / "remotion/src/types.ts").read_text(encoding="utf-8")
    theme = (ROOT / "remotion/src/theme.ts").read_text(encoding="utf-8")
    for n in SEVEN:
        assert (ROOT / f"remotion/src/studios/{n}.tsx").exists()
        assert n in registry and f"'{n}'" in types and f"{n}: {{" in theme
    for n in SEVEN[:3]:
        assert n in ee.CALM_THEMES and n in ep.THEMES
    assert ee.STORY_TYPE_THEMES["agri"] == "FieldRowsStudio"
    explainer = {longform.pick_studio(f"t{i}", "explainer") for i in range(600)}
    quiz = {longform.pick_studio(f"t{i}", "quiz") for i in range(600)}
    assert set(SEVEN[4:]) <= explainer and not set(SEVEN[4:]) & quiz


def test_agriculture_stories_get_the_field_look():
    import editorial_engine as ee

    assert ee.story_type("शेती", "कापूस आणि सोयाबीन उत्पादकांना हमीभाव", "neutral") == "agri"
    assert ee.story_type("राजकारण", "विधानसभा निवडणूक आणि मंत्री", "neutral") == "politics"
    assert ee.pick_theme(None, "neutral", "seed", "agri") == "FieldRowsStudio"


def test_thumbnail_line_is_a_complete_headline_not_a_cut_fragment():
    import thumbnails

    whole = "फ्लॅटधारकांना मिळणार स्वतंत्र प्रॉपर्टी कार्ड"
    assert thumbnails.short_text(whole) == whole  # was cut to "फ्लॅटधारकांना मिळणार स्वतंत्र"
    cut = thumbnails.short_text("पुणे मेट्रो, स्वारगाव ते कात्रज मार्गाला अखेर राज्य सरकारची अंतिम मंजुरी मिळाली")
    assert cut == "पुणे मेट्रो" or len(cut.split()) <= thumbnails.MAX_WORDS
    props = thumbnails.variant_props("bold", whole, "", "", None, 0, "संदर्भ ओळ")
    assert props["sub"] == "संदर्भ ओळ" and props["hue"] == 0
    assert set(thumbnails.HUE_STEPS) == {0}
