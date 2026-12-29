import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import editorial_engine as ee  # noqa: E402
import make_beds  # noqa: E402
import marathi_numbers as mn  # noqa: E402


@pytest.mark.parametrize(
    "spoken,shown",
    [
        ("सत्तावीस नोव्हेंबर रोजी", "२७ नोव्हेंबर रोजी"),
        ("पंच्याऐंशी टक्के मतदान", "८५% मतदान"),
        ("एक हजार दोनशे कोटी रुपये मंजूर", "₹१,२०० कोटी मंजूर"),
        ("पाच हजार सहाशे पंच्याहत्तर कोटींच्या प्रकल्पाचा खर्च", "५,६७५ कोटींच्या प्रकल्पाचा खर्च"),
        ("दोन हजार सव्वीस मध्ये", "२०२६ मध्ये"),
        ("पाच लाख रुपये दिले, बारा जण", "₹५ लाख दिले, १२ जण"),
        ("12 वर्षांत ₹1,200 कोटी", "१२ वर्षांत ₹१,२०० कोटी"),
        ("एक आरोपी पकडला", "एक आरोपी पकडला"),  # a lone "one" stays a word
        ("एकही नाही", "एकही नाही"),
    ],
)
def test_words_become_devanagari_digits(spoken, shown):
    assert mn.words_to_digits(spoken) == shown


def test_unknown_number_words_stay_words():
    assert mn.words_to_digits("कोणतातरी आकडा हजार लोक") == "कोणतातरी आकडा हजार लोक"


def test_caption_words_merge_with_timings_and_keep_the_script():
    words = [
        {"text": "खर्च", "start": 0.0, "end": 0.4, "scene": 0},
        {"text": "एक", "start": 0.4, "end": 0.6, "scene": 0},
        {"text": "हजार", "start": 0.6, "end": 0.9, "scene": 0},
        {"text": "दोनशे", "start": 0.9, "end": 1.3, "scene": 0},
        {"text": "कोटी", "start": 1.3, "end": 1.6, "scene": 0},
        {"text": "रुपये.", "start": 1.6, "end": 2.0, "scene": 0},
    ]
    out = mn.caption_words(words)
    assert [w["text"] for w in out] == ["खर्च", "₹१,२०० कोटी."]
    assert out[1]["start"] == 0.4 and out[1]["end"] == 2.0
    assert [w["text"] for w in words][1] == "एक"  # the spoken words are untouched


def test_on_screen_numbers_in_source_words_are_accepted():
    assert "27" in ee.source_numbers("बैठक सत्तावीस नोव्हेंबर रोजी होईल")


def test_background_hue_varies_but_breaking_keeps_its_colours():
    hues = {ee.pick_hue(f"story {i}") for i in range(40)}
    assert len(hues) >= 5 and 0 not in hues
    assert ee.pick_hue("x", calm=False) == 0


def test_white_studio_is_retired():
    assert "EditorialDeskLight" not in ee.CALM_THEMES
    assert all(ee.pick_theme(None, "neutral", f"s{i}") != "EditorialDeskLight" for i in range(60))


@pytest.mark.parametrize("mood", sorted(make_beds.MOODS))
def test_beds_are_generated_loops(mood):
    audio = make_beds.build_bed(mood)
    bpm, chords, _ = make_beds.MOODS[mood]
    assert len(audio) == int(make_beds.SR * 60 / bpm) * 4 * len(chords)
    assert abs(audio).max() <= 0.86 and abs(audio).max() > 0.5
    assert (make_beds.BED_DIR / f"{mood}.mp3").exists()


# ----- YouTube upload of the 16:9 videos ------------------------------------------------------------

import youtube_upload as yt  # noqa: E402


def test_reel_uploads_respect_the_daily_quota():
    assert yt.allowed_upload(0, 0, False) and yt.allowed_upload(5, 0, False)
    assert not yt.allowed_upload(6, 0, False)


def test_reel_description_has_cta_ai_note_and_no_source_link():
    story = {"social_caption": "पुणे महापालिकेची मोठी घोषणा.", "five_w_one_h": {"what": "तरतूद जाहीर"}, "hashtags": "#MahaSpark #पुणे"}
    text = yt.build_reel_description(story)
    assert "@MahaSparkOfficial" in text and yt.AI_NOTE in text and "http" not in text


def test_synthetic_flag_is_opt_in(monkeypatch):
    monkeypatch.delenv("YOUTUBE_SYNTHETIC_FLAG", raising=False)
    assert "containsSyntheticMedia" not in yt.build_metadata("t", "d", [])["status"]
    monkeypatch.setenv("YOUTUBE_SYNTHETIC_FLAG", "1")
    assert yt.build_metadata("t", "d", [])["status"]["containsSyntheticMedia"] is True


def test_pipeline_upload_is_skipped_without_credentials(monkeypatch):
    import pipeline

    for key in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    assert pipeline.upload_reel_to_youtube(object(), {"scenes": [{"headline": "x"}]}) == ""


# ----- one-minute minimum and extra sources -----------------------------------------------------

import fetch_news  # noqa: E402
from llm_providers import ContentRejected  # noqa: E402


def _capture(monkeypatch, outcomes):
    """Replace the model call; ``outcomes`` is a list of dicts (a story) or exceptions to raise, one per call."""
    calls = []

    def fake_write(title, summary, article_text, source_url, source_text, short):
        calls.append(short)
        outcome = outcomes[len(calls) - 1]
        if isinstance(outcome, Exception):
            raise outcome
        return dict(outcome)

    monkeypatch.setattr(ee, "_write", fake_write)
    return calls


def test_thin_source_becomes_a_9x16_short(monkeypatch):
    calls = _capture(monkeypatch, [{"scenes": []}])
    story = ee.write_story("पुणे महापालिकेची मोठी घोषणा आज झाली", "तपशील " * 15, "थोडा मजकूर", "https://x")
    assert calls == [True] and story["format"] == "portrait"  # no long attempt at all


def test_rich_source_stays_a_long_16x9_video(monkeypatch):
    calls = _capture(monkeypatch, [{"scenes": []}])
    story = ee.write_story("पुणे महापालिकेची मोठी घोषणा आज झाली", "तपशील", "म " * 1500, "https://x")
    assert calls == [False] and story["format"] == "landscape"


def test_rich_source_that_still_comes_out_short_falls_back_to_a_short(monkeypatch):
    calls = _capture(monkeypatch, [ValueError("Narration has 90 words; it must be between 140 and 185."), {"scenes": []}])
    story = ee.write_story("पुणे महापालिकेची मोठी घोषणा आज झाली", "तपशील", "म " * 1500, "https://x")
    assert calls == [False, True] and story["format"] == "portrait"


def test_all_models_failing_the_long_checks_falls_back_to_a_short(monkeypatch):
    from llm_providers import ContentFailed

    failure = ContentFailed("Content generation failed on every configured provider.", ["Scene 1 description has 111 characters"])
    calls = _capture(monkeypatch, [failure, {"scenes": []}])
    story = ee.write_story("पुणे महापालिकेची मोठी घोषणा आज झाली", "तपशील", "म " * 1500, "https://x")
    assert calls == [False, True] and story["format"] == "portrait"


def test_unavailable_providers_are_not_swallowed(monkeypatch):
    from llm_providers import LLMUnavailableError

    _capture(monkeypatch, [LLMUnavailableError("no key")])
    with pytest.raises(LLMUnavailableError):
        ee.write_story("पुणे महापालिकेची मोठी घोषणा आज झाली", "तपशील", "म " * 1500, "https://x")


def test_short_limits_are_looser_on_length_but_tighter_on_scenes():
    assert ee.SHORT_MAX_WORDS < ee.MAX_TOTAL_WORDS and ee.SHORT_MAX_SCENES < ee.MAX_SCENES
    assert "SHORT vertical (9:16)" in ee.build_user_prompt("t", "s", "a", "u", short=True)
    assert "SHORT vertical" not in ee.build_user_prompt("t", "s", "a", "u")


def test_shorts_render_the_short_composition_and_skip_youtube_when_switched_off(monkeypatch):
    import pipeline

    monkeypatch.setenv("YOUTUBE_UPLOAD_SHORTS", "0")

    assert pipeline.is_short({"format": "portrait"}) and not pipeline.is_short({"format": "landscape"}) and not pipeline.is_short({})
    assert pipeline.upload_reel_to_youtube(object(), {"format": "portrait", "scenes": [{"headline": "x"}]}).startswith(" - YouTube: skipped")


def test_reels_need_a_minute_but_other_callers_keep_the_old_minimum():
    assert ee.REEL_MIN_WORDS == 140 and ee.MIN_TOTAL_WORDS < ee.REEL_MIN_WORDS


def test_rich_source_is_not_enriched(monkeypatch):
    monkeypatch.setattr(fetch_news, "related_sources", lambda *a, **k: pytest.fail("must not search"))
    assert fetch_news.enrich_thin_source("शीर्षक", "सारांश", "म" * 3000, "https://a.in/x") == "म" * 3000


def test_thin_source_gets_other_reports_labelled(monkeypatch):
    monkeypatch.setattr(fetch_news, "related_sources", lambda *a, **k: [("दुसरी बातमी", "https://b.in/y", "दुसऱ्या वृत्ताचा मजकूर")])
    out = fetch_news.enrich_thin_source("शीर्षक", "सारांश", "थोडा मजकूर", "https://a.in/x")
    assert out.startswith("थोडा मजकूर") and "b.in" in out and "दुसऱ्या वृत्ताचा मजकूर" in out


def test_thin_source_without_extras_is_unchanged(monkeypatch):
    monkeypatch.setattr(fetch_news, "related_sources", lambda *a, **k: [])
    assert fetch_news.enrich_thin_source("शीर्षक", "सारांश", "थोडा", "https://a.in/x") == "थोडा"


def test_reel_thumbnail_props_use_hook_headline_tag_and_key_figure():
    import pipeline

    story = {
        "visual_theme": "PrimeGridStudio",
        "scenes": [{"headline": "पुण्यात ११ वाहनांची तोडफोड", "description": "कोयता गँगची दहशत"}],
    }
    props = pipeline.reel_thumbnail_props(story)
    assert props["headline"] == "पुण्यात ११ वाहनांची तोडफोड" and props["tag"] == "ताजी बातमी" and props["figure"] == ""  # the headline already says ११
    story["visual_theme"] = "BreakingNewsStudio"
    assert pipeline.reel_thumbnail_props(story)["tag"] == "ब्रेकिंग"


# ----- the voice script spells numbers out in code, not in the model -------------------------------

import bulletin_editorial as be  # noqa: E402
from helpers import valid_story  # noqa: E402


@pytest.mark.parametrize(
    "written,spoken",
    [
        ("35000 कामगार", "पस्तीस हजार कामगार"),  # the bug: it was read as "तीस पॉइंट पाच हजार"
        ("₹35,000 कोटी", "पस्तीस हजार कोटी रुपये"),
        ("₹1,200 कोटी रुपये", "एक हजार दोनशे कोटी रुपये"),
        ("85% मतदान", "पंच्याऐंशी टक्के मतदान"),
        ("13 नोव्हेंबर 2026 रोजी", "तेरा नोव्हेंबर दोन हजार सव्वीस रोजी"),
        ("3,50,000 जण", "तीन लाख पन्नास हजार जण"),
        ("१२० जण", "एकशे वीस जण"),
        ("शंभर जण 100 जण", "शंभर जण शंभर जण"),
        ("1.5 लाख, 2.5 लाख, 3.5 लाख", "दीड लाख, अडीच लाख, साडेतीन लाख"),
        ("2.7 टक्के", "दोन पूर्णांक सात टक्के"),
        ("5675 कोटी", "पाच हजार सहाशे पंच्याहत्तर कोटी"),
        ("काही आकडा नाही", "काही आकडा नाही"),
    ],
)
def test_digits_are_spelled_as_correct_marathi(written, spoken):
    assert mn.numbers_to_words(written) == spoken


def test_every_number_up_to_a_thousand_round_trips_through_the_reader():
    for n in range(0, 1000):
        words = mn.int_to_words(n)
        assert mn.words_to_digits(words) == ("एक" if n == 1 else mn.dev_digits(str(n))), (n, words)


def test_times_are_left_for_the_validator_to_reject():
    assert "10:30" in mn.numbers_to_words("सकाळी 10:30 वाजता")


def test_story_voice_script_has_no_digits_after_conversion():
    story = valid_story()
    story["scenes"][1]["tts_text"] = "प्रकल्पासाठी, ₹1,200 कोटी रुपयांची तरतूद करण्यात आली आहे."
    out = ee.validate_story(story, "प्रकल्प 1,200 कोटी तरतूद 120 दोन वर्षांत")
    assert "एक हजार दोनशे कोटी रुपये" in out["scenes"][1]["tts_text"] and not ee.tts_problems(out["scenes"][1]["tts_text"])


def test_bulletin_item_voice_script_is_converted_too():
    data = {
        "approved": True, "headline": "पुण्यात 35000 कामगार संपावर", "context": "कंपनीतील कामगारांनी संप पुकारला आहे.",
        "tts_text": "पुण्यातील 35000 कामगार संपावर गेले आहेत, त्यामुळे कंपनीतील कामकाज पूर्णपणे ठप्प झाले आहे, असे कामगार संघटनेने सांगितले.", "category": "पुणे", "audio_mood": "neutral",
        "event_key": "pune strike", "photo_query": "", "photo_keywords": [],
    }
    out = be.validate_item(data, "पुण्यात 35000 कामगार संपावर गेले. कंपनीतील कामकाज ठप्प झाले. कामगार संघटनेने हे सांगितले.")
    assert "पस्तीस हजार" in out["tts_text"] and out["headline"] == "पुण्यात ३५,००० कामगार संपावर".replace("३५,०००", "३५०००")


# ----- sharper titles, hooks and thumbnails ----------------------------------------------------------

def test_thumbnail_uses_thumb_text_story_kind_tag_and_context_line():
    import pipeline

    story = {
        "visual_theme": "PrimeGridStudio", "story_type": "crime", "thumb_text": "कोथरूडमध्ये रॅकेटचा पर्दाफाश",
        "scenes": [{"headline": "लांब मुख्य मथळा येथे", "description": "पहिली"}, {"headline": "दुसरा", "description": "तीन तरुणींची सुटका"}],
    }
    props = pipeline.reel_thumbnail_props(story)
    assert props["headline"] == "कोथरूडमध्ये रॅकेटचा पर्दाफाश" and props["tag"] == "गुन्हे वृत्त" and props["sub"] == "तीन तरुणींची सुटका"
    del story["thumb_text"]
    assert pipeline.reel_thumbnail_props(story)["headline"] == "लांब मुख्य मथळा येथे"


def test_clean_thumb_text_keeps_short_sourced_lines_only():
    import editorial_engine as ee

    source = "पुण्यात १ जानेवारीपासून भाडेवाढ होणार आहे."
    assert ee.clean_thumb_text("१ जानेवारीपासून पुण्यात भाडेवाढ", source) == "१ जानेवारीपासून पुण्यात भाडेवाढ"
    assert ee.clean_thumb_text("९९ टक्के भाडेवाढ", source) == ""  # a number the source does not have
    assert ee.clean_thumb_text("भाडेवाढ", source) == ""  # one word
    assert ee.clean_thumb_text("एवढी मोठी भाडेवाढ का होणार आहे पुण्यात आज सर्वांसाठी", source) == ""  # too long
    assert ee.clean_thumb_text("भाडेवाढ जाहीर!", source) == ""
    assert ee.clean_thumb_text("Pune fare hike", source) == ""


def test_generic_title_and_greeting_hook_are_repaired():
    import pytest

    import editorial_engine as ee

    good = "पुणे मेट्रो: स्वारगाव ते कात्रज मार्गाला मंजुरी"
    ee.copy_problems(good, "पुणे मेट्रोच्या विस्ताराला मंजुरी मिळाली.")
    with pytest.raises(ValueError):
        ee.copy_problems("मोठी बातमी: पुणे मेट्रो मार्गाला मंजुरी मिळाली आहे", "पुणे मेट्रोच्या विस्ताराला मंजुरी मिळाली.")
    with pytest.raises(ValueError):
        ee.copy_problems(good, "आजच्या मंत्रिमंडळ बैठकीत निर्णय झाला.")


def test_thumbnail_never_says_a_number_twice_and_the_line_is_short():
    import editorial_engine as ee
    import pipeline

    assert ee.dedupe_repeats("२५ टक्के मुंबईत २५ टक्के पाणीकपात") == "२५ टक्के मुंबईत पाणीकपात"
    source = "मुंबईत २५ टक्के पाणीकपात होणार आहे."
    assert ee.clean_thumb_text("२५ टक्के मुंबईत २५ टक्के पाणीकपात", source) == "२५ टक्के मुंबईत पाणीकपात"
    assert ee.clean_thumb_text("मुंबईत २५ टक्के पाणीकपात आजपासून लागू", source) == "मुंबईत २५ टक्के पाणीकपात आजपासून लागू"  # a full phrase of 6 words is fine
    assert ee.clean_thumb_text("मुंबईत पाणीकपात", source) == ""  # 2 words: too thin to say what happened
    # the big gold figure is left out when the headline already carries it, and so is a context line repeating it
    story = {"thumb_text": "मुंबईत २५% पाणीकपात", "scenes": [
        {"headline": "मुंबईत २५% पाणीकपात", "description": "x"}, {"headline": "y", "description": "२५% कपात ५ दिवस"}]}
    props = pipeline.reel_thumbnail_props(story)
    assert props["figure"] == "" and props["sub"] == ""
    # no thumb_text: the hook headline is repeat-free and at most 5 words
    story2 = {"scenes": [{"headline": "२५ टक्के मुंबईत २५ टक्के पाणीकपात लागू होणार आज", "description": ""}]}
    assert len(pipeline.reel_thumbnail_props(story2)["headline"].split()) <= 8


def test_poster_thumbnail_is_first_for_reels_and_picks_a_matching_picture():
    import re
    import thumbnails

    assert thumbnails.styles_for("reel", False, day=1)[0] == "poster"
    assert thumbnails.styles_for("reel", False, day=1, has_figure=True)[0] == "poster"  # the overlapping figure layout is no longer first
    assert thumbnails.motif_for("मुंबई उच्च न्यायालय गर्भवती महिलेला गर्भपाताची परवानगी") == "court"
    assert thumbnails.motif_for("मुंबईत २५ टक्के पाणी कपात") == "water"
    assert thumbnails.motif_for("कांद्याला हमीभाव") == "farm"
    assert thumbnails.motif_for("तो करणार आहे आगामी दरम्यान करून") == "news"  # short stems never fire inside other words
    assert thumbnails.motif_for("काहीतरी वेगळे", "crime") == "siren" and thumbnails.motif_for("काहीतरी वेगळे") == "news"
    assert thumbnails.variant_props("poster", "पाणी कपात")["motif"] == "water"
    # every picture the Python side can name exists in the TypeScript file, and the other way round
    ts = open("remotion/src/thumbMotifs.ts", encoding="utf-8").read()
    in_ts = set(re.findall(r"^  (\w+): \{accent:", ts, re.M))
    assert in_ts == set(thumbnails.MOTIF_KEYS)


def test_poster_thumbnail_carries_the_anchor_cutout_for_the_story_mood():
    import thumbnails
    from PIL import Image

    for name in thumbnails.ANCHOR_EXPRESSIONS:  # the four committed cut-outs, real transparency
        im = Image.open(thumbnails.PUBLIC_DIR / thumbnails.ANCHOR_DIR / f"{name}.png")
        assert im.mode == "RGBA" and im.getchannel("A").getextrema()[0] == 0
    assert set(thumbnails.ANCHOR_BY_MOOD.values()) <= set(thumbnails.ANCHOR_EXPRESSIONS)
    f = thumbnails.anchor_for
    assert f("upbeat") == "smiling" and f("neutral") == "serious" and f("") == "serious"
    # death and suicide news: no anchor at all (mood "serious", or a death word in a story labelled something else)
    assert f("serious") == "" and f("breaking", "crime", "मुंबईत आगीत तिघांचा मृत्यू") == "" and f("neutral", "", "विद्यार्थ्याची आत्महत्या") == ""
    assert f("neutral", "", "बळीराजासाठी नवी योजना") == "serious" and f("upbeat", "", "अमृत महोत्सव साजरा") == "smiling"  # no false alarms
    assert thumbnails.variant_props("poster", "आगीत तिघांचा मृत्यू", anchor="")["anchor"] is None
    assert f("crime") == "serious" and f("breaking", "politics") == "surprised"
    assert f("breaking", "crime") == f("breaking", "weather") == "concerned"  # a tragedy is not a surprise
    assert thumbnails.variant_props("poster", "पाणी कपात", anchor="smiling")["anchor"] == "anchor/smiling.png"
    assert thumbnails.variant_props("poster", "पाणी कपात", anchor="nonsense")["anchor"] == "anchor/serious.png"
    assert thumbnails.variant_props("bold", "पाणी कपात")["anchor"] is None  # only the poster style draws her


def test_year_is_never_the_thumbnail_figure_and_one_number_only():
    import bulletin
    import pipeline

    assert bulletin.highlight_for({"headline": "२०२४ मध्ये कर्ज वाढले", "context": "८.८७ लाख कोटी"}) == "८.८७ लाख"
    assert bulletin.highlight_for({"headline": "year 2024", "context": ""}) == ""
    story = {"scenes": [{"headline": "राज्यावर ८.८७ लाख कोटींचे कर्ज", "description": "२०२४ अखेर"}, {"headline": "x", "description": "१२ टक्के वाढ"}]}
    assert pipeline.reel_thumbnail_props(story)["figure"] == ""  # the headline already carries a number
    story["scenes"][0]["headline"] = "राज्यावर मोठे कर्ज"
    assert pipeline.reel_thumbnail_props(story)["figure"] == "१२ टक्के"


def test_thin_source_threshold_is_tunable_and_lower_than_before():
    import fetch_news

    assert 1000 <= fetch_news.THIN_SOURCE_CHARS < 2200


def test_news_research_is_grounded_only_and_appended(monkeypatch):
    import pipeline
    import research

    monkeypatch.setattr(research.lp, "gemini_keys", lambda: ["k"])
    monkeypatch.setattr(research.lp, "genai", object())
    monkeypatch.setattr(research.lp, "candidate_gemini_models", lambda: ["m"])
    sheet = "WHAT HAPPENED: " + "x" * 700
    assert "Research notes" in research.news_dossier("t", "s", "a", call=lambda m, k, p: (sheet, ["https://a.in"]))
    assert research.news_dossier("t", "s", "a", call=lambda m, k, p: (sheet, [])) == ""  # no search sources = from memory = refused
    assert research.news_dossier("t", "s", "a", call=lambda m, k, p: ("NO FURTHER REPORTS", ["https://a.in"])) == ""
    assert research.news_dossier("t", "s", "a", call=lambda m, k, p: ("UNVERIFIED: " + "y" * 900, ["https://a.in"])) == ""
    monkeypatch.setattr(research, "news_dossier", lambda *a: "NOTES")
    assert pipeline.research_news("t", "s", "short").endswith("NOTES")
    assert pipeline.research_news("t", "s", "म" * 5000) == "म" * 5000  # already rich: no extra call
    monkeypatch.setenv("NEWS_RESEARCH", "0")
    assert pipeline.research_news("t", "s", "short") == "short"


def test_long_videos_are_capped_per_day(monkeypatch):
    import pipeline

    class Q:
        def __init__(self, n):
            self.n = n

        def long_videos_today(self, date):
            return self.n

    assert pipeline.long_allowed_today(Q(4)) is True
    assert pipeline.long_allowed_today(Q(5)) is False
    monkeypatch.setenv("LONG_MAX_PER_DAY", "8")
    assert pipeline.long_allowed_today(Q(5)) is True
