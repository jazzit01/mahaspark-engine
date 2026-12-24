import json
import wave
from pathlib import Path
from types import SimpleNamespace

import pytest

import bulletin
import bulletin_editorial as be
import youtube_upload as yt
from llm_providers import ContentRejected, LLMUnavailableError

SOURCE = "पुणे महापालिकेने शहरातील पाणीपुरवठा बुधवारी बंद ठेवण्याचा निर्णय घेतला. देखभालीचे काम सकाळी दहा वाजता सुरू होईल. 85% भागात परिणाम."

GOOD = {
    "approved": True,
    "category": "पुणे",
    "headline": "पुण्यात बुधवारी पाणीपुरवठा बंद",
    "context": "महापालिकेच्या देखभाल कामामुळे 85% भागात परिणाम होईल",
    "tts_text": "पुणे महापालिकेने बुधवारी शहरातील पाणीपुरवठा बंद ठेवण्याचा निर्णय घेतला आहे. देखभालीचे काम सकाळी दहा वाजता सुरू होईल, पंच्याऐंशी टक्के भागात परिणाम होईल.",
    "audio_mood": "neutral",
    "photo_query": "Pune water pipeline",
    "photo_keywords": ["pune", "pipeline"],
    "public_figure": "",
    "seo_keywords": ["पुणे पाणीपुरवठा", "Pune water supply"],
}


def test_valid_item_passes():
    out = be.validate_item(dict(GOOD), SOURCE)
    assert out["headline"] == GOOD["headline"] and out["photo_keywords"] == ["pune", "pipeline"]


def test_rejected_item_raises():
    with pytest.raises(ContentRejected):
        be.validate_item({"approved": False, "rejection_reason": "rumour"}, SOURCE)


@pytest.mark.parametrize(
    "change",
    [
        {"headline": "अ" * 80},
        {"context": "क" * 140},
        {"tts_text": "पुणे पाणी बंद."},
        {"tts_text": GOOD["tts_text"] + " सकाळी 10:30 वाजता."},
        {"context": "महापालिकेच्या कामामुळे 97% भागात परिणाम होईल"},
        {"context": "अधिकृत माहितीनुसार पाणीपुरवठा बंद राहणार आहे"},
    ],
)
def test_invalid_items_are_refused(change):
    with pytest.raises(ValueError):
        be.validate_item({**GOOD, **change}, SOURCE)


def test_no_face_for_crime_mood():
    out = be.validate_item({**GOOD, "audio_mood": "crime", "public_figure": "Some Minister"}, SOURCE)
    assert out["public_figure"] == ""


def test_prompt_reuses_reel_rules():
    assert "FACT DISCIPLINE" in be.BULLETIN_INSTRUCTION and "PHONETIC RULES" in be.BULLETIN_INSTRUCTION


# ----- candidate selection -------------------------------------------------------------------


def cand(title, link="https://x/a"):
    return SimpleNamespace(title=title, summary="सारांश " * 20, link=link)


def test_interleave_round_robin():
    assert bulletin.interleave([[1, 2, 3], [4], [5, 6]]) == [1, 4, 5, 2, 6, 3]


def test_duplicate_detection():
    assert bulletin.is_duplicate("पुण्यात पाणीपुरवठा बंद", ["पुण्यात पाणीपुरवठा बंद!"], set())
    assert bulletin.is_duplicate("abc", [], {"abc"})
    assert not bulletin.is_duplicate("मुंबईत पाऊस", ["पुण्यात पाणीपुरवठा बंद"], set())


def patch_news(monkeypatch, writer):
    monkeypatch.setattr(bulletin.fetch_news, "resolve_article_url", lambda link: link)
    monkeypatch.setattr(bulletin.fetch_news, "fetch_article_text", lambda url: "")
    monkeypatch.setattr(bulletin.bulletin_editorial, "write_item", writer)


def test_collect_stops_at_target_and_skips_bad(monkeypatch):
    def writer(title, summary, article, url):
        if "वाईट" in title:
            raise ContentRejected("rumour")
        return {"headline": title, "context": "c", "category": "x", "source": {"url": url}}

    patch_news(monkeypatch, writer)
    cands = [cand(f"वेगळी बातमी क्रमांक {chr(65 + i) * 6}", f"https://x/{i}") for i in range(6)]
    cands.insert(1, cand("वाईट अफवा", "https://x/bad"))
    items = bulletin.collect_items(set(), cands, want=3)
    assert [i["headline"] for i in items] == [cands[0].title, cands[2].title, cands[3].title]


def test_collect_skips_known_and_propagates_llm_outage(monkeypatch):
    patch_news(monkeypatch, lambda *a: {"headline": "h", "context": "c", "category": "x", "source": {}})
    assert bulletin.collect_items({"https://x/a"}, [cand("एक बातमी", "https://x/a")], want=2) == []

    def down(*a):
        raise LLMUnavailableError("no key")

    patch_news(monkeypatch, down)
    with pytest.raises(LLMUnavailableError):
        bulletin.collect_items(set(), [cand("दुसरी बातमी")], want=2)


# ----- voice, props, SEO -----------------------------------------------------------------------


def fake_wav(seconds):
    def tts(text, path):
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(1000)
            w.writeframes(b"\0\0" * int(seconds * 1000))

    return tts


def make_items(n=3):
    return [
        {"category": "पुणे", "headline": f"बातमी {i}", "context": f"संदर्भ {i}", "tts_text": "टेक्स्ट", "seo_keywords": [f"kw{i}"], "source": {"url": f"https://s/{i}"}}
        for i in range(n)
    ]


def test_voices_timing_and_assembly(tmp_path):
    items = bulletin.add_voices(make_items(), tts=fake_wav(6), out_dir=tmp_path)
    assert [i["seconds"] for i in items] == [10.0, 10.0, 10.0]  # padded to the 10 s chapter minimum
    items[0]["seconds"] = 14.0
    props = bulletin.assemble(items, ["credit"])
    assert [e["start"] for e in props["items"]] == [0, 14.0, 24.0]
    assert props["outro_start"] == 34.0 and props["total_seconds"] == 34.0 + bulletin.OUTRO_SECONDS


def test_voice_quota_keeps_voiced_items(tmp_path):
    calls = []

    def tts(text, path):
        calls.append(path)
        if len(calls) == 3:
            raise LLMUnavailableError("quota")
        fake_wav(5)(text, path)

    assert len(bulletin.add_voices(make_items(5), tts=tts, out_dir=tmp_path)) == 2


def test_seo_title_description_tags(tmp_path):
    items = bulletin.add_voices(make_items(4), tts=fake_wav(5), out_dir=tmp_path)
    props = bulletin.assemble(items, ["Photo: A, CC BY, Wikimedia Commons"])
    title = bulletin.build_title([{**items[0], "headline": "अ" * 56}], "सकाळच्या")
    assert len(title) <= 100 and title.endswith("MahaSpark")
    desc = bulletin.build_description(items, props, "सकाळच्या")
    assert desc.splitlines()[3].startswith("0:00 ")  # chapters start at 0:00
    assert "0:10" in desc and "0:40 MahaSpark फॉलो करा" in desc
    assert "Wikimedia Commons" in desc and len(desc) < 5000
    assert "https://" not in desc and "@MahaSparkOfficial" in desc and "सबस्क्राईब" in desc  # no source links, has the CTA
    tags = bulletin.build_tags(items)
    assert "MahaSpark" in tags and sum(len(t) + 1 for t in tags) < 500


def test_slot_and_timestamp():
    from datetime import datetime

    assert bulletin.slot_for(datetime(2026, 1, 1, 7))[1] == "morning"
    assert bulletin.slot_for(datetime(2026, 1, 1, 17))[1] == "evening"
    assert bulletin.timestamp(125) == "2:05"


def test_telegram_text():
    text = bulletin.build_telegram_text(make_items(2), "सकाळच्या", "https://youtu.be/x", True)
    assert "https://youtu.be/x" in text and "1. बातमी 0" in text
    assert "artifact" in bulletin.build_telegram_text(make_items(1), "सकाळच्या", None, False)


# ----- photos ----------------------------------------------------------------------------------


def test_photos_figure_then_subject(monkeypatch, tmp_path):
    monkeypatch.setattr(bulletin.time, "sleep", lambda s: None)
    mf = bulletin.media_fetch
    monkeypatch.setattr(mf, "search_commons_photo", lambda n: {"url": "u1", "credit": "c1", "width": 1, "height": 1} if n == "Fig Person" else None)
    seen = []

    def topic(q, p, used, must_have=()):
        seen.append((q, must_have))
        return {"title": "File:IndiGo A320.jpg", "url": "u2", "credit": "c2", "width": 2, "height": 2} if q == "IndiGo Airbus A320" else None

    monkeypatch.setattr(mf, "search_commons_topic", topic)
    monkeypatch.setattr(mf, "download", lambda url, dest: True)
    items = make_items(4)
    items[0].update(public_figure="Fig Person")
    items[1].update(photo_query="IndiGo Airbus A320", photo_keywords=["indigo"])
    items[2].update(photo_query="Nothing here", photo_keywords=["nothing"])
    # item 3 has no subject at all: no lookup, designed panel
    credits = bulletin.add_photos(items, tmp_path)
    assert credits == ["c1", "c2"] and items[0]["photo"]["is_figure"] and not items[1]["photo"]["is_figure"]
    assert "photo" not in items[2] and "photo" not in items[3]
    assert seen == [("IndiGo Airbus A320", ("indigo",)), ("Nothing here", ("nothing",))]


def test_photo_subject_terms_are_cleaned():
    assert be.clean_photo_subject("IndiGo Airbus A320!", ["IndiGo"]) == {"photo_query": "IndiGo Airbus A320", "photo_keywords": ["indigo"]}
    assert be.clean_photo_subject("Pune railway station", ["mumbai"]) == {"photo_query": "", "photo_keywords": []}  # keyword not in query
    assert be.clean_photo_subject("पुणे", ["pune"]) == {"photo_query": "", "photo_keywords": []}
    assert be.clean_photo_subject("", []) == {"photo_query": "", "photo_keywords": []}


def test_commons_subject_must_match_file_name(monkeypatch):
    import media_fetch as mf

    def pages(titles):
        return {"query": {"pages": {str(i): {"index": i, "title": t, "imageinfo": [{"thumburl": "u", "width": 3000, "thumbwidth": 1600, "thumbheight": 900, "extmetadata": {"LicenseShortName": {"value": "CC BY-SA 4.0"}, "Artist": {"value": "A"}}}]} for i, t in enumerate(titles)}}}

    monkeypatch.setattr(mf.requests, "get", lambda *a, **k: SimpleNamespace(status_code=200, json=lambda: pages(["File:Random bus.jpg", "File:IndiGo ATR 72.jpg"])))
    got = mf.search_commons_topic("IndiGo aircraft", "", set(), ("indigo",))
    assert got and "IndiGo" in got["title"]
    monkeypatch.setattr(mf.requests, "get", lambda *a, **k: SimpleNamespace(status_code=200, json=lambda: pages(["File:Random bus.jpg"])))
    assert mf.search_commons_topic("IndiGo aircraft", "", set(), ("indigo",)) is None


def test_person_photo_needs_the_full_name(monkeypatch):
    import media_fetch as mf

    def pages(t):
        return {"query": {"pages": {"1": {"index": 1, "title": t, "imageinfo": [{"thumburl": "u", "width": 3000, "thumbwidth": 1000, "thumbheight": 900, "extmetadata": {"LicenseShortName": {"value": "CC BY 4.0"}, "Artist": {"value": "A"}}}]}}}}

    monkeypatch.setattr(mf.requests, "get", lambda *a, **k: SimpleNamespace(status_code=200, json=lambda: pages("File:Eknath Shinde 2022.jpg")))
    assert mf.search_commons_photo("Sayaji Shinde") is None  # same surname, different person
    assert mf.search_commons_photo("Eknath Shinde")


def test_commons_429_is_retried(monkeypatch):
    waits, calls = [], []

    def flaky(x):
        calls.append(x)
        if len(calls) < 3:
            raise RuntimeError("Commons HTTP 429")
        return "ok"

    assert bulletin._with_backoff(flaky, "q", sleep=waits.append) == "ok" and waits == [8, 20]
    with pytest.raises(RuntimeError):
        bulletin._with_backoff(lambda: (_ for _ in ()).throw(RuntimeError("Commons HTTP 500")), sleep=waits.append)


def test_photo_errors_are_silent(monkeypatch, tmp_path):
    monkeypatch.setattr(bulletin.time, "sleep", lambda s: None)
    def boom(*a):
        raise RuntimeError("net")

    monkeypatch.setattr(bulletin.media_fetch, "search_commons_topic", boom)
    items = make_items(1)
    items[0].update(photo_query="Pune station", photo_keywords=["pune"])
    assert bulletin.add_photos(items, tmp_path) == [] and "photo" not in items[0]


# ----- YouTube ---------------------------------------------------------------------------------


def test_youtube_metadata_limits(monkeypatch):
    monkeypatch.setenv("YOUTUBE_PRIVACY", "weird")
    meta = yt.build_metadata("t" * 200, "d" * 6000 + "<b>", ["a", "a", "b c"] + ["x" * 50] * 30)
    assert len(meta["snippet"]["title"]) == 100 and len(meta["snippet"]["description"]) <= 5000
    assert meta["status"]["privacyStatus"] == "private" and meta["snippet"]["categoryId"] == "25"
    assert sum(len(t) + 1 for t in meta["snippet"]["tags"]) <= 500


def test_youtube_needs_credentials(monkeypatch, tmp_path):
    for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
        monkeypatch.setenv(k, "")
    with pytest.raises(yt.YouTubeUnavailable):
        yt.upload_video(tmp_path / "v.mp4", "t", "d", [])


def test_youtube_upload_flow(monkeypatch, tmp_path):
    for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
        monkeypatch.setenv(k, "x")
    video = tmp_path / "v.mp4"
    video.write_bytes(b"0" * 100)
    calls = []

    def resp(code, data=None, headers=None):
        return SimpleNamespace(status_code=code, json=lambda: data or {}, headers=headers or {}, text="")

    def post(url, **kw):
        calls.append(("post", url))
        if url == yt.TOKEN_URL:
            return resp(200, {"access_token": "tok"})
        assert kw["headers"]["Authorization"] == "Bearer tok" and kw["json"]["status"]["selfDeclaredMadeForKids"] is False
        return resp(200, headers={"Location": "https://upload/session"})

    def put(url, **kw):
        calls.append(("put", kw["headers"]["Content-Range"]))
        return resp(200, {"id": "abc123"})

    monkeypatch.setattr(yt.requests, "post", post)
    monkeypatch.setattr(yt.requests, "put", put)
    assert yt.upload_video(video, "t", "d", ["k"]) == "https://www.youtube.com/watch?v=abc123"
    assert ("put", "bytes 0-99/100") in calls


def test_no_secrets_in_new_files():
    for name in ("bulletin.py", "bulletin_editorial.py", "youtube_upload.py"):
        text = (Path(__file__).resolve().parent.parent / "scripts" / name).read_text()
        assert "AIza" not in text and "ya29." not in text and "1//" not in text


def test_main_aborts_when_too_few(monkeypatch):
    monkeypatch.setattr(bulletin.SheetQueue, "connect", classmethod(lambda cls: (_ for _ in ()).throw(RuntimeError("no sheet"))))
    monkeypatch.setattr(bulletin, "gather_candidates", lambda: [])
    assert bulletin.main(["--skip-render"]) == 1


def test_same_event_is_detected_from_event_keys():
    a = {"event_key": "pune koyta gang guard attack"}
    assert be.same_event(a, {"event_key": "pune guard koyta attack"})
    assert not be.same_event(a, {"event_key": "amravati teacher constituency result"})
    assert not be.same_event({"event_key": ""}, {"event_key": ""})
    assert be.validate_item({**GOOD, "event_key": "Pune, Water Supply!"}, SOURCE)["event_key"] == "pune water supply"


def test_collect_skips_a_second_report_of_the_same_event(monkeypatch):
    keys = iter(["pune guard attack koyta", "pune koyta guard attack gang", "teacher poll result amravati"])

    def writer(title, summary, article, url):
        return {"headline": title, "context": "c", "category": "x", "event_key": next(keys), "source": {"url": url}}

    patch_news(monkeypatch, writer)
    cands = [cand(f"पूर्णपणे वेगळी बातमी {chr(65 + i) * 7}", f"https://x/{i}") for i in range(3)]
    items = bulletin.collect_items(set(), cands, want=5)
    assert [i["headline"] for i in items] == [cands[0].title, cands[2].title]


def test_thumbnail_never_borrows_another_items_photo_or_a_topic_photo():
    other = {"src": "bulletin/photo-1.jpg", "is_figure": True}
    props = {"items": [{"headline": "पुणे पहिली", "photo": None}, {"headline": "दुसरी", "photo": other}]}
    assert bulletin.thumbnail_props(props) == {"headline": "पुणे पहिली", "count": 2, "photo": None, "sub": ""}
    topic = {"items": [{"headline": "पहिली", "photo": {"src": "x.jpg", "is_figure": False}}]}
    assert bulletin.thumbnail_props(topic)["photo"] is None
    face = {"src": "y.jpg", "is_figure": True}
    assert bulletin.thumbnail_props({"items": [{"headline": "पहिली", "photo": face}]})["photo"] == face


def test_thumbnail_is_skipped_for_missing_or_huge_files(tmp_path):
    assert yt.set_thumbnail("https://www.youtube.com/watch?v=abc", tmp_path / "none.jpg") is False
    big = tmp_path / "big.jpg"
    big.write_bytes(b"0" * (3 * 1024 * 1024))
    assert yt.set_thumbnail("https://www.youtube.com/watch?v=abc", big) is False


def test_highlight_and_place_matching():
    assert bulletin.highlight_for({"headline": "पुणे मॅरेथॉनसाठी ५० लाखांच्या निधीवरून वाद", "context": "x"}).startswith("५०")
    assert bulletin.highlight_for({"headline": "विजय", "context": "मतदार संघात विजय"}) == ""


def test_lead_story_is_the_most_maharashtra_relevant_and_flat_bulletins_keep_order():
    world = {"headline": "अमेरिकेत नवा करार", "context": "चीनशी चर्चा", "category": "जग"}
    pune = {"headline": "पुण्यात आजपासून पाणीकपात, ५०० कोटींचा निर्णय", "context": "नागरिकांना फटका", "category": "पुणे"}
    flat = {"headline": "अ", "context": "ब", "category": "क"}
    assert bulletin.lead_item([world, flat, pune]) is pune
    assert bulletin.lead_item([flat, {**flat, "headline": "ड"}])["headline"] == "अ"  # tie: the earliest
    assert bulletin.build_title([world, pune], "सकाळच्या").startswith("पुण्यात आजपासून")
    props = {"items": [{**world, "photo": None}, {**pune, "photo": None, "context": "नागरिकांना फटका"}]}
    assert bulletin.thumbnail_props(props)["headline"] == pune["headline"]


def test_bulletin_is_off_by_default_and_generates_nothing(monkeypatch):
    monkeypatch.delenv("ENABLE_BULLETIN", raising=False)
    monkeypatch.setattr(bulletin.SheetQueue, "connect", lambda: (_ for _ in ()).throw(AssertionError("must not touch the Sheet")))
    assert bulletin.main([]) == 0
    monkeypatch.setenv("ENABLE_BULLETIN", "1")
    assert bulletin.bulletin_enabled()
