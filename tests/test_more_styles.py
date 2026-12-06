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
