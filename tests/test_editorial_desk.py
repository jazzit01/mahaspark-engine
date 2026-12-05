import json

import editorial_desk as desk
import editorial_engine as ee
import explainer
import fetch_news
import send_telegram
import thumbnails
import wiki_sources


def cand(title, summary="सविस्तर माहिती येथे आहे आणि पुढील तपशील", feed="a.com", age=2.0):
    return fetch_news.Candidate(title, summary, "https://x/" + title[:5], feed=feed, age_hours=age)


NO_AUDIENCE = {"category_weights": {}, "topic_boosts": {}, "explainer_requests": []}


def test_four_categories_are_classified():
    assert desk.classify("पुणे पोलिसांनी आरोपीला अटक केली") == "crime"
    assert desk.classify("मंत्रिमंडळाचा मोठा निर्णय, नवी योजना मंजूर") == "government"
    assert desk.classify("आमदार आणि खासदार निवडणुकीसाठी महायुतीत चर्चा") == "politics"
    assert desk.classify("पुण्यात पाणीकपात, शेतकरी चिंतेत") == "public"
    assert desk.classify("IPL final cricket match") == "public"


def test_low_value_unverified_and_opinion_items_are_rejected():
    for title in ["राशिभविष्य आजचे", "सूत्रांकडून मिळालेली माहिती: मंत्री राजीनामा देणार", "अग्रलेख: सरकारचा निर्णय"]:
        out = desk.evaluate([cand(title)], [], NO_AUDIENCE)[0]
        assert out.rejected and out.score == 0


def test_demand_ranks_a_story_carried_by_many_publishers_first():
    items = [
        cand("पुणे मेट्रो विस्तारास मंत्रिमंडळाची मंजुरी - Lokmat", feed="a"),
        cand("पुणे मेट्रो विस्तारास मंत्रिमंडळाची मंजुरी - Sakal", feed="b"),
        cand("पुणे मेट्रो विस्तारास मंत्रिमंडळाची मंजुरी - Loksatta", feed="c"),
        cand("नाशिकमध्ये रस्त्यावरील खड्ड्यांबाबत नागरिकांची तक्रार नोंद", feed="d"),
    ]
    ranked = desk.rank(items, [], NO_AUDIENCE)
    assert ranked[0].candidate.title.startswith("पुणे मेट्रो") and ranked[0].coverage == 3
    # the three copies of one story count as ONE candidate
    assert sum(1 for s in ranked if s.candidate.title.startswith("पुणे मेट्रो")) == 1


def test_a_story_that_repeats_recent_output_is_rejected():
    out = desk.evaluate([cand("पुणे मेट्रो विस्तारास मंत्रिमंडळाची मंजुरी")], ["पुणे मेट्रो विस्तारास मंत्रिमंडळाची मंजुरी - Sakal"], NO_AUDIENCE)
    assert "recent" in out[0].rejected


def test_fresh_stories_beat_old_ones_and_audience_boosts_apply():
    fresh = cand("मुंबईत आग लागली, पोलिसांनी तपास सुरू केला", age=1)
    old = cand("ठाण्यात चोरी झाली, पोलिसांनी तपास सुरू केला", age=30)
    assert desk.rank([old, fresh], [], NO_AUDIENCE)[0].candidate is fresh
    boosted = {"category_weights": {}, "topic_boosts": {"ठाण्यात": 0.3}, "explainer_requests": []}
    assert desk.rank([old, fresh], [], boosted)[0].candidate is old


def test_audience_file_loads_and_survives_a_missing_file(tmp_path):
    path = tmp_path / "a.json"
    path.write_text(json.dumps({"explainer_requests": ["शिवनेरी किल्ला", " "]}), encoding="utf-8")
    assert desk.load_audience(path)["explainer_requests"] == ["शिवनेरी किल्ला"]
    assert desk.load_audience(tmp_path / "none.json")["category_weights"] == {}
    assert desk.load_audience()["explainer_requests"] == [] or isinstance(desk.load_audience()["explainer_requests"], list)


def test_balance_lifts_a_category_that_has_not_aired():
    factors = desk.balance_factors(["पोलिसांनी आरोपीला अटक केली", "खुनाचा आरोपी अटक"])
    assert factors["politics"] > 1 > factors["crime"]


# ----- context layer -------------------------------------------------------------------------------

SOURCE = "मंत्रिमंडळाने 2020 मध्ये मेट्रो मार्गाला मंजुरी दिली होती. आता 500 कोटींचा निधी मंजूर झाला, असे मुख्यमंत्र्यांनी सांगितले."


def test_context_keeps_only_lines_the_source_backs():
    out = ee.clean_context({
        "background": "मंत्रिमंडळाने 2020 मध्ये मेट्रो मार्गाला मंजुरी दिली होती",
        "timeline": ["मंत्रिमंडळाने 2020 मध्ये मेट्रो मार्गाला मंजुरी दिली होती", "सन 1999 मध्ये काहीतरी घडले होते"],
        "comparison": "ही रक्कम 900 कोटी पेक्षा जास्त आहे",  # 900 is not in the source
        "consequence": "खळबळजनक निर्णयामुळे सर्व काही बदलेल",  # loaded word
    }, SOURCE)
    assert out["background"] and len(out["timeline"]) == 1
    assert out["comparison"] == "" and out["consequence"] == ""


def test_loaded_words_are_banned_everywhere():
    assert ee.find_forbidden("हा खळबळजनक निर्णय") == "खळबळजनक"


# ----- custom explainer topic, thumbnails, telegram ---------------------------------------------------


def test_a_failed_custom_topic_is_never_replaced_by_a_bank_topic(monkeypatch):
    sent = []
    monkeypatch.setattr(explainer.send_telegram, "send_message", lambda text: sent.append(text) or True)
    monkeypatch.setattr(explainer.drafts, "topic_sources", lambda topic, urls=None, limit=4, research=False: ("short", []))
    monkeypatch.setattr(explainer.topic_bank, "pick", lambda *a, **k: (_ for _ in ()).throw(AssertionError("bank used")))
    assert explainer.draft_main(["--topic", "माझा विषय"]) == 1
    assert sent and "माझा विषय" in sent[0]


def test_marathi_topic_is_looked_up_on_marathi_wikipedia(monkeypatch):
    calls = []

    def fake_extract(title, lang="en", link_lang=None):
        calls.append((title, lang))
        if lang == "mr":
            return {"title": "शिवनेरी", "url": "https://mr.wikipedia.org/wiki/x", "text": "म" * 700, "mr_title": "", "other_title": "Shivneri"}
        return {"title": "Shivneri", "url": "https://en.wikipedia.org/wiki/Shivneri", "text": "e" * 700, "mr_title": "शिवनेरी", "other_title": "शिवनेरी"}

    monkeypatch.setattr(wiki_sources, "fetch_extract", fake_extract)
    monkeypatch.setattr(wiki_sources, "search_title", lambda q, lang="en": "शिवनेरी" if lang == "mr" else None)
    ref = wiki_sources.fetch_topic("शिवनेरी किल्ला")
    assert ref["title"] == "Shivneri" and len(ref["urls"]) == 2 and ("शिवनेरी किल्ला", "mr") in calls


def test_a_real_photo_puts_the_photo_styles_first():
    assert thumbnails.styles_for("explainer", False)[0] == "question"  # no photo: the photo-only style is dropped
    assert "spotlight" not in thumbnails.styles_for("explainer", False)
    assert thumbnails.styles_for("explainer", True)[0] == "spotlight"


def test_telegram_description_carries_the_hashtags_and_context():
    story = {"social_title": "T", "social_caption": "कॅप्शन", "hashtags": "#MahaSpark #News", "five_w_one_h": {"what": "x"},
             "context": {"background": "आधीचा निर्णय", "timeline": ["अ", "ब"]}, "desk_category": "शासकीय निर्णय"}
    text = send_telegram.build_summary_message(story, "https://s")
    assert "#MahaSpark #News</code>" in text and "Tags:" not in text and "आधीचा निर्णय" in text and "शासकीय निर्णय" in text


def test_every_thumbnail_style_exists_in_the_composition():
    from pathlib import Path

    tsx = (Path(thumbnails.__file__).parent.parent / "remotion" / "src" / "Thumb.tsx").read_text(encoding="utf-8")
    used = {s for styles in thumbnails.STYLES.values() for s in styles}
    for style in used:
        assert f"'{style}'" in tsx, style
    assert all(len(v) >= 3 for v in thumbnails.STYLES.values())


def _c(title, summary=""):
    from fetch_news import Candidate

    return Candidate(title=title, summary=summary, link="https://x/" + title[:5], age_hours=3)


def test_real_public_news_with_unlisted_words_is_not_rejected():
    items = [
        _c("गर्भाशयाच्या मुखाचा कर्करोग रोखण्यासाठी एचपीव्ही लसीकरण प्रभावी ठरणार", "राज्यात मुलींना लस देण्याचा निर्णय आरोग्य विभागाने घेतला आहे."),
        _c("Maharashtra Wage Rules: आठ तासांची कामाची वेळ, साप्ताहिक विश्रांती", "नव्या नियमावलीत कामगारांसाठी कामाचे तास निश्चित केले आहेत."),
        _c("खासगी वैद्यकीय शिक्षणाची फी कोट्यवधींच्या घरात, नऊ फेऱ्या", "विद्यार्थ्यांना मोठा खर्च येत आहे."),
    ]
    out = desk.evaluate(items, [], {"category_weights": {}, "topic_boosts": {}, "explainer_requests": []})
    assert [s.rejected for s in out] == ["", "", ""]


def test_sport_and_film_news_are_kept():
    items = [_c("आयपीएल लिलावात मुंबईच्या खेळाडूला मोठी रक्कम", "क्रिकेट चाहत्यांमध्ये उत्साह आहे."),
             _c("मराठी चित्रपटाचा ट्रेलर प्रदर्शित, अभिनेत्रीची मुख्य भूमिका", "चित्रपट पुढील आठवड्यात प्रदर्शित होणार आहे.")]
    out = desk.evaluate(items, [], {"category_weights": {}, "topic_boosts": {}, "explainer_requests": []})
    assert [s.rejected for s in out] == ["", ""]
