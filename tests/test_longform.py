import wave

import pytest

import explainer
import longform
import quiz
from llm_providers import ContentRejected

SOURCE = (
    "पुणे महापालिकेने शहरातील पाणीपुरवठा सुधारण्यासाठी १२०० कोटी रुपयांची योजना मंजूर केली. "
    "आयुक्त नवल किशोर राम म्हणाले, \"नव्या जलवाहिन्यांमुळे शहरातील पाणी गळती कमी होईल\". "
    "योजना २०२८ पर्यंत पूर्ण होईल. " * 3
)


def write_wav(path, seconds=2.0, rate=24000):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as h:
        h.setnchannels(1)
        h.setsampwidth(2)
        h.setframerate(rate)
        h.writeframes(b"\x00\x00" * int(rate * seconds))


# ----- timing ------------------------------------------------------------------------------------


def words(*texts):
    return [{"text": t, "start": i * 1.0, "end": i * 1.0 + 0.8} for i, t in enumerate(texts)]


def test_cue_follows_the_spoken_word_and_keeps_order():
    w = words("पुणे", "महापालिकेने", "योजना", "मंजूर", "केली.")
    cues = longform.cue_times([{"cue": "योजना"}, {"cue": "केली"}], w, 5.0)
    assert cues[0] == pytest.approx(0.5 + 2.0 - 0.15)
    assert cues[1] > cues[0]


def test_cue_index_beats_cue_word_and_missing_cue_is_spread():
    w = words("अ", "ब", "क", "ड")
    assert longform.cue_times([{"cue_index": 2, "cue": "x"}], w, 4.0)[0] == pytest.approx(0.5 + 2.0 - 0.1)
    spread = longform.cue_times([{"cue": ""}, {"cue": "नाही"}], w, 4.0)
    assert 0 < spread[0] < spread[1]


def test_build_scene_times_words_cues_and_length(tmp_path):
    def tts(text, path, **kw):
        write_wav(path, 2.0)

    scene = {"kind": "points", "headline": "मुद्दे", "tts_text": "पुणे योजना मंजूर केली.", "items": [{"label": "योजना", "cue": "योजना"}]}
    out = longform.build_scene(scene, 3, tts=tts, whisper=lambda p: [], out_dir=tmp_path)
    assert out["audio"] == "long/scene-3.wav" and out["audio_seconds"] == 2.0
    assert out["seconds"] == pytest.approx(0.5 + 2.0 + 0.8)
    assert out["words"][0]["start"] >= longform.LEAD_SECONDS
    assert 0.4 < out["items"][0]["cue"] < 3.0


def test_build_scene_turns_word_indexes_into_seconds(tmp_path):
    def tts(text, path, **kw):
        write_wav(path, 3.0)

    scene = {"kind": "answer", "headline": "x", "tts_text": "बरोबर उत्तर ब, पुणे. कारण असे.", "reveal_index": 2, "explain_index": 4, "items": []}
    out = longform.build_scene(scene, 0, tts=tts, whisper=lambda p: [], out_dir=tmp_path, extra_seconds=5)
    assert "reveal_index" not in out and out["reveal_at"] < out["explain_at"]
    assert out["seconds"] == pytest.approx(0.5 + 3.0 + 5 + 0.8)


def test_chapters_are_at_least_ten_seconds_apart():
    props = {"scenes": [{"start": 0}, {"start": 4}, {"start": 12}, {"start": 30}], "outro_start": 50}
    marks = longform.chapters(props, ["a", "b", "c", "d"])
    assert marks[0][0] == 0 and [m[0] for m in marks] == [0, 12, 30, 50]
    assert longform.chapters({"scenes": [{"start": 0}], "outro_start": 5}, ["a"]) == []


def test_assemble_sums_scene_lengths():
    props = longform.assemble("quiz", "t", [{"seconds": 5.0}, {"seconds": 7.5}], 20)
    assert props["scenes"][1]["start"] == 5.0 and props["outro_start"] == 12.5 and props["total_seconds"] == 20.5


# ----- explainer ---------------------------------------------------------------------------------

TTS = "पुणे महापालिकेने पाणीपुरवठा योजना मंजूर केली, आयुक्तांनी याची माहिती दिली. ही योजना शहरातील नागरिकांसाठी महत्त्वाची आहे. पाणी गळती कमी होईल. " + "आयुक्तांनी पुढील कामाचा तपशील सांगितला, नागरिकांना लवकरच फायदा मिळेल. योजना वेळेत पूर्ण होईल. " + "पुणेकरांना पाणी मिळावे यासाठी महापालिकेने वेळापत्रक ठरवले, कामाची पाहणी नियमित होईल. आयुक्तांनी हे स्पष्ट केले."


def good_scene(kind, items, n=1):
    return {"kind": kind, "headline": "पुणे पाणी योजना मंजूर", "subtitle": "", "items": items, "tts_text": TTS}


def good_explainer():
    pts = [{"label": "योजना मंजूर", "cue": "योजना"}, {"label": "गळती कमी", "cue": "गळती"}]
    scenes = [
        good_scene("title", []),
        good_scene("points", pts),
        good_scene("stat", [{"label": "मंजूर निधी", "value": "₹१,२०० कोटी", "cue": "योजना"}]),
        good_scene("timeline", [{"label": "२०२८", "value": "योजना पूर्ण", "cue": "पुणे"}, {"label": "आज", "value": "मंजुरी", "cue": "महापालिकेने"}, {"label": "पुढे", "value": "काम", "cue": "गळती"}]),
        good_scene("summary", pts),
    ]
    return {"title": "पुणे पाणीपुरवठा योजना: १२०० कोटींची मंजुरी समजून घ्या", "social_caption": "x", "seo_keywords": ["पुणे", "Pune water"], "audio_mood": "neutral", "scenes": scenes}


def test_a_good_explainer_passes_and_digits_stay_devanagari():
    out = explainer.validate_explainer(good_explainer(), SOURCE)
    assert out["scenes"][0]["kind"] == "title" and out["scenes"][2]["items"][0]["value"].startswith("₹")
    assert out["scenes"][2]["items"][0]["cue"] == "योजना"


def test_explainer_rejects_numbers_not_in_the_source():
    data = good_explainer()
    data["scenes"][2]["items"][0]["value"] = "₹९९९ कोटी"
    with pytest.raises(ValueError, match="not in the source"):
        explainer.validate_explainer(data, SOURCE)


def test_explainer_quote_must_be_verbatim():
    data = good_explainer()
    data["scenes"][1] = good_scene("quote", [{"label": "आयुक्त", "value": "आम्ही सर्व काही मोफत करू असे सांगितले", "cue": "योजना"}])
    with pytest.raises(ValueError, match="word for word"):
        explainer.validate_explainer(data, SOURCE)


def test_explainer_structure_rules():
    data = good_explainer()
    data["scenes"][-1]["kind"] = "points"
    with pytest.raises(ValueError, match="summary"):
        explainer.validate_explainer(data, SOURCE)
    data = good_explainer()
    data["scenes"][1]["items"] = [{"label": "एक", "cue": ""}]
    with pytest.raises(ValueError, match="items"):
        explainer.validate_explainer(data, SOURCE)
    data = good_explainer()
    data["scenes"][1]["tts_text"] = "पुणे 5 योजना."
    with pytest.raises(ValueError):
        explainer.validate_explainer(data, SOURCE)


def test_a_cue_that_is_not_spoken_is_dropped_not_fatal():
    data = good_explainer()
    data["scenes"][1]["items"][0]["cue"] = "नसलेला"
    out = explainer.validate_explainer(data, SOURCE)
    assert out["scenes"][1]["items"][0]["cue"] == ""


def test_explainer_rejected_when_not_approved_or_source_thin():
    with pytest.raises(ContentRejected):
        explainer.validate_explainer({"approved": False, "rejection_reason": "अफवा"}, SOURCE)
    with pytest.raises(ContentRejected):
        explainer.write_explainer("शीर्षक", "थोडे", "थोडा मजकूर", "https://x")


def test_explainer_prompt_carries_the_shared_rules():
    assert "FACT DISCIPLINE" in explainer.EXPLAINER_INSTRUCTION and "PHONETIC RULES" in explainer.EXPLAINER_INSTRUCTION


# ----- quiz --------------------------------------------------------------------------------------

STORIES = [{"title": "पुणे महापालिका योजना", "url": "https://x/1", "text": SOURCE}]


def good_question(**over):
    q = {
        "story": 1, "question": "पुणे महापालिकेने कोणती योजना मंजूर केली?", "question_tts": "पुणे महापालिकेने कोणती योजना मंजूर केली.",
        "options": ["पाणीपुरवठा योजना", "मेट्रो योजना", "रस्ते योजना", "शाळा योजना"], "options_tts": ["पाणीपुरवठा योजना", "मेट्रो योजना", "रस्ते योजना", "शाळा योजना"],
        "correct": 0, "explanation": "महापालिकेने १२०० कोटींची पाणीपुरवठा योजना मंजूर केली.", "explanation_tts": "महापालिकेने बाराशे कोटींची पाणीपुरवठा योजना मंजूर केली.",
        "evidence": "शहरातील पाणीपुरवठा सुधारण्यासाठी १२०० कोटी रुपयांची योजना मंजूर केली",
    }
    q.update(over)
    return q


def test_good_question_passes():
    out = quiz.check_question(good_question(), STORIES)
    assert out["correct"] == 0 and len(out["options"]) == 4


@pytest.mark.parametrize(
    "over, message",
    [
        ({"options": ["अ", "अ", "ब", "क"]}, "4 different"),
        ({"correct": 5}, "index"),
        ({"explanation": "योजना ९९९ कोटींची आहे."}, "not in reference text"),
        ({"question_tts": "प्रश्न 5 आहे?"}, "question_tts"),
        ({"story": 4}, "story"),
        ({"options_tts": ["अ", "ब"]}, "4 entries"),
    ],
)
def test_bad_questions_are_caught(over, message):
    with pytest.raises(ValueError, match=message):
        quiz.check_question(good_question(**over), STORIES)


def test_quiz_drops_bad_questions_but_needs_enough_good_ones():
    data = {"title": "आजची क्विझ: पुणे पाणी योजना", "social_caption": "x", "seo_keywords": ["a"], "questions": [good_question() for _ in range(7)] + [good_question(correct=9)]}
    assert len(quiz.validate_quiz(data, STORIES)["questions"]) == 7
    data["questions"] = [good_question() for _ in range(3)]
    with pytest.raises(ValueError, match="valid questions"):
        quiz.validate_quiz(data, STORIES)


def test_quiz_scenes_have_intro_question_answer_pairs_and_an_end():
    qz = quiz.validate_quiz({"title": "आजची क्विझ: पुणे पाणी योजना", "questions": [good_question() for _ in range(6)]}, STORIES)
    scenes, extras = quiz.build_scenes(qz)
    kinds = [s["kind"] for s in scenes]
    assert kinds[0] == "quiz_intro" and kinds[-1] == "quiz_end" and kinds.count("question") == 6 and kinds.count("answer") == 6
    assert extras[kinds.index("question")] == quiz.COUNTDOWN_SECONDS and extras[kinds.index("answer")] == 0
    q = scenes[1]
    spoken = q["tts_text"].split()
    # every option card is cued on the word position of its own letter in the spoken text
    for k, item in enumerate(q["items"]):
        assert spoken[item["cue_index"]].strip(",.") == quiz.LETTERS[k]
    assert not any(c.isdigit() for s in scenes for c in s["tts_text"])  # numbers are spelled out for the voice
    a = scenes[2]
    assert a["tts_text"].split()[a["explain_index"]] == good_question()["explanation_tts"].split()[0]


# ----- approval drafts ---------------------------------------------------------------------------

import drafts  # noqa: E402


def test_explainer_draft_round_trips_through_the_txt_format():
    ex = explainer.validate_explainer(good_explainer(), SOURCE)
    text = drafts.explainer_to_text(ex, ["https://x/1", "https://x/2"])
    back = drafts.parse_explainer(text)
    assert [s["kind"] for s in back["scenes"]] == [s["kind"] for s in ex["scenes"]]
    assert back["scenes"][1]["tts_text"] == ex["scenes"][1]["tts_text"]
    assert back["scenes"][2]["items"][0]["value"] == ex["scenes"][2]["items"][0]["value"]
    assert back["source"]["url"] == "https://x/1\nhttps://x/2" and back["title"]


HAND_WRITTEN = """
TITLE: माझी स्वतःची पुणे पाणी योजना माहिती
CAPTION: थोडक्यात
KEYWORDS: पुणे, Pune water
=== SCENE 1 | title ===
HEADLINE: पुण्याची नवी पाणी योजना
SPEECH: पुणे महापालिकेने 1200 कोटी रुपयांची
  पाणी योजना मंजूर केली आहे.
=== SCENE 2 | points ===
HEADLINE: मुख्य मुद्दे
SPEECH: योजनेमुळे नागरिकांना नियमित पाणी मिळेल, गळती कमी होईल, काम वेळेत पूर्ण होईल.
ITEMS:
- नियमित पाणी
- गळती कमी | | गळती
=== SCENE 3 | stat ===
HEADLINE: निधी
SPEECH: एकूण खर्च 1200 कोटी रुपये आहे.
ITEMS:
- मंजूर निधी | ₹1200 कोटी | खर्च
"""


def test_a_hand_written_script_is_accepted_and_numbers_are_spelled_for_the_voice():
    ex = drafts.parse_explainer(HAND_WRITTEN)
    assert [s["kind"] for s in ex["scenes"]] == ["title", "points", "stat"]
    assert "1200" not in ex["scenes"][0]["tts_text"] and not any(c.isdigit() for s in ex["scenes"] for c in s["tts_text"])
    assert ex["scenes"][1]["items"][0]["cue"] == "नियमित"  # no cue given: found from the item text
    assert ex["scenes"][1]["items"][1]["cue"] == "गळती"
    assert ex["scenes"][2]["items"][0]["value"].startswith("₹")


def test_script_problems_name_the_scene_and_what_to_fix():
    bad = HAND_WRITTEN.replace("पाणी योजना मंजूर केली आहे.", "water plan approved.").replace("SCENE 3 | stat", "SCENE 3 | stat\nHEADLINE: x")
    with pytest.raises(drafts.DraftError) as err:
        drafts.parse_explainer(bad)
    assert any("Scene 1" in p and "Devanagari" in p for p in err.value.problems)
    with pytest.raises(drafts.DraftError) as err:
        drafts.parse_explainer(HAND_WRITTEN.replace("| title ===", "| banana ==="))
    assert "unknown kind" in err.value.problems[0]
    with pytest.raises(drafts.DraftError):
        drafts.parse_explainer("TITLE: काहीही नाही इथे\n")


def test_quiz_draft_round_trips_and_accepts_hand_edits():
    qz = quiz.validate_quiz({"title": "आजची क्विझ: पुणे पाणी योजना", "questions": [good_question() for _ in range(6)]}, STORIES)
    text = drafts.quiz_to_text(qz, ["https://x/1"])
    back = drafts.parse_quiz(text)
    assert len(back["questions"]) == 6 and back["questions"][0]["correct"] == 0
    assert back["questions"][0]["options"] == qz["questions"][0]["options"]
    edited = text.replace("ANSWER: A\n", "ANSWER: C\n", 1)
    assert drafts.parse_quiz(edited)["questions"][0]["correct"] == 2
    scenes, _extras = quiz.build_scenes(back)  # the approved file feeds the same scene builder
    assert [s["kind"] for s in scenes].count("question") == 6


def test_quiz_file_errors_are_listed():
    text = "TITLE: आजची क्विझ चाचणी\n=== Q1 ===\nQ: पुणे महापालिकेने कोणती योजना मंजूर केली?\nA) एक\nB) एक\nC) तीन\nD) चार\nANSWER: E\nWHY: कारण असे आहे.\n"
    with pytest.raises(drafts.DraftError) as err:
        drafts.parse_quiz(text)
    joined = " ".join(err.value.problems)
    assert "four different options" in joined and "ANSWER" in joined and "at least 3" in joined


def test_cli_dispatch_keeps_the_automatic_mode(monkeypatch):
    called = {}
    monkeypatch.setattr(explainer, "draft_main", lambda a: called.setdefault("draft", a) and 0)
    monkeypatch.setattr(explainer, "produce_main", lambda a: called.setdefault("produce", a) and 0)
    explainer.main(["draft", "--topic", "x"])
    explainer.main(["produce", "f.txt"])
    assert called == {"draft": ["--topic", "x"], "produce": ["f.txt"]}


# ----- voices and thumbnails ---------------------------------------------------------------------

import thumbnails  # noqa: E402
import voices  # noqa: E402


def test_each_scene_kind_gets_its_voice_role_and_style():
    assert voices.role_for_scene("question") == "quiz_read" and voices.role_for_scene("answer") == "quiz_cheer"
    assert voices.role_for_scene("quote") == "quote" and voices.role_for_scene("points") == "explainer"
    quote, quiz_read, explainer_kw = voices.role_kwargs("quote"), voices.role_kwargs("quiz_read"), voices.role_kwargs("explainer")
    assert quote["voice"] != quiz_read["voice"] and explainer_kw["voice"] is None  # the explainer keeps the default voice
    assert "quote" in quote["style"].lower() and "quiz" in quiz_read["style"].lower()


def test_voice_and_style_overrides_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("QUIZ_TTS_VOICE", "Zephyr")
    monkeypatch.setenv("QUOTE_TTS_STYLE", "Read it slowly.")
    assert voices.role_kwargs("quiz_cheer")["voice"] == "Zephyr" and voices.role_kwargs("quote")["style"] == "Read it slowly."


def test_scene_voice_is_requested_with_the_role(tmp_path):
    seen = {}

    def tts(text, path, **kw):
        seen.update(kw)
        write_wav(path, 1.0)

    longform.build_scene({"kind": "quote", "headline": "x", "tts_text": "आयुक्त म्हणाले योजना मंजूर आहे.", "items": []}, 0, tts=tts, whisper=lambda p: [], out_dir=tmp_path)
    assert seen["voice"] == voices.role_kwargs("quote")["voice"] and seen["style"]


def test_style_only_travels_in_the_style_field_never_in_the_spoken_text(monkeypatch):
    captured = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured.update(json)

        class R:
            status_code = 200
            text = ""

            def json(self):
                import base64

                return {"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(b"\0\0" * 3000).decode(), "mimeType": "audio/L16;rate=24000"}}]}}]}

        return R()

    import editorial_engine as ee

    monkeypatch.setattr(ee.requests, "post", fake_post)
    ee._tts_generate_content("m", "पुणे योजना.", "Puck", "k", "Quiz host style")
    assert captured["contents"][0]["parts"][0]["text"] == "पुणे योजना."
    assert captured["systemInstruction"]["parts"][0]["text"] == "Quiz host style"
    assert captured["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"] == "Puck"


def test_thumbnail_text_is_short_and_variants_differ():
    assert len(thumbnails.short_text("पुणे महापालिकेने शहरातील पाणीपुरवठा योजना मंजूर केली आहे").split()) <= thumbnails.MAX_WORDS
    assert thumbnails.short_text("पाणी योजना मंजूर?") == "पाणी योजना मंजूर?"
    assert not thumbnails.short_text("पुणे, महापालिका, ").endswith(",")
    a = thumbnails.variant_props("question", "पाणी योजना?", "आजची क्विझ", "", None, 0)
    b = thumbnails.variant_props("bold", "पाणी योजना?", "आजची क्विझ", "₹१,२०० कोटी", "media/p.jpg", 35)
    assert a["style"] != b["style"] and b["photo"] == {"src": "media/p.jpg"} and a["photo"] is None
    assert all(len(v) == len(set(v)) for v in thumbnails.STYLES.values())


def test_render_variants_returns_the_files_it_made_and_never_raises(monkeypatch, tmp_path):
    monkeypatch.setattr(thumbnails, "THUMB_DIR", tmp_path / "t")
    monkeypatch.setattr(thumbnails, "PUBLIC_DIR", tmp_path)

    def fake_run(cmd, cwd=None):
        out = [c for c in cmd if str(c).endswith(".jpg")][0]
        if "alert" in out:
            class Bad:
                returncode = 1

            return Bad()
        open(out, "wb").write(b"x")

        class Ok:
            returncode = 0

        return Ok()

    monkeypatch.setattr(thumbnails.subprocess, "run", fake_run)
    monkeypatch.setattr(thumbnails, "styles_for", lambda kind, has_photo, day=None, has_figure=False: ["question", "alert", "paper"])
    made = thumbnails.render_variants("quiz", "पाणी योजना?", "आजची क्विझ")
    assert [p.stem.split("-")[-1] for p in made] == ["question", "paper"]  # the failed 'alert' variant is skipped


def test_explainer_thumb_text_is_kept_only_when_short_and_backed_by_the_source():
    data = good_explainer()
    data["thumb_text"] = "पाणी योजना खरंच मंजूर?"
    assert explainer.validate_explainer(data, SOURCE)["thumb_text"] == "पाणी योजना खरंच मंजूर?"
    data["thumb_text"] = "९९९ कोटींची योजना?"
    assert explainer.validate_explainer(data, SOURCE)["thumb_text"] == ""
    text = drafts.explainer_to_text({**explainer.validate_explainer(good_explainer(), SOURCE), "thumb_text": "पाणी योजना?"}, [])
    assert drafts.parse_explainer(text)["thumb_text"] == "पाणी योजना?"


def test_quiz_upload_only_uses_the_rendered_video_and_never_voices_or_renders(tmp_path, monkeypatch):
    import json

    qz = quiz.validate_quiz({"title": "आजची क्विझ: पुणे पाणी योजना", "questions": [good_question() for _ in range(6)]}, STORIES)
    draft = tmp_path / "quiz.txt"
    draft.write_text(drafts.quiz_to_text(qz, ["https://x/1"]), encoding="utf-8")
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x")
    props = tmp_path / "long.json"
    props.write_text(json.dumps({"scenes": [{"kind": "quiz_intro", "start": 0}, {"kind": "question", "start": 12}], "outro_start": 60, "bg_hue": 0}), encoding="utf-8")
    seen = {}
    monkeypatch.setattr(quiz, "LONG_PATH", tmp_path / "out" / "mahaspark_long.mp4")
    monkeypatch.setattr(quiz, "_connect_log", lambda: (None, set()))
    monkeypatch.setattr(quiz, "publish", lambda q, p, queue, skip_upload, skip_telegram, short=True: seen.update(title=q["title"], scenes=len(p["scenes"]), skip_upload=skip_upload, short=short) or 0)
    monkeypatch.setattr(quiz.longform, "voice_all", lambda *a, **k: pytest.fail("must not voice"))
    monkeypatch.setattr(quiz.longform, "render", lambda *a, **k: pytest.fail("must not render"))
    assert quiz.main(["upload", str(draft), "--video", str(video), "--props", str(props), "--skip-telegram"]) == 0
    assert seen == {"title": qz["title"], "scenes": 2, "skip_upload": False, "short": False}
    assert (tmp_path / "out" / "mahaspark_long.mp4").read_bytes() == b"x"
    assert quiz.main(["upload", str(draft), "--video", str(tmp_path / "missing.mp4"), "--props", str(props)]) == 1


def test_question_number_survives_build_scene(tmp_path):
    """q_index ends in "_index" and used to be stripped as a word position, so every question showed number 1."""
    def fake_tts(text, path, **kw):
        import wave
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(24000)
            w.writeframes(b"\x00\x00" * 24000 * 3)

    scene = {"kind": "question", "q_index": 7, "total": 10, "headline": "h", "subtitle": "", "tts_text": "एक दोन तीन चार.",
             "reveal_index": 1, "items": []}
    out = longform.build_scene(scene, 0, tts=fake_tts, whisper=lambda *a, **k: [], out_dir=tmp_path)
    assert out["q_index"] == 7 and out["total"] == 10
    assert "reveal_at" in out and "reveal_index" not in out


# ----- required explainer structure and Gemini research ---------------------------------------------


SECTION_ORDER = ["hook", "definition", "relevance", "mechanism", "wrapup"]


def sectioned(marks):
    data = good_explainer()
    for scene, mark in zip(data["scenes"], marks):
        scene["section"] = mark
    return data


def test_structure_requires_all_six_sections_in_order():
    six = ["hook", "definition", "relevance", "mechanism", "context", "wrapup"]
    data = good_explainer()
    data["scenes"].insert(4, good_scene("points", [{"label": "योजना मंजूर", "cue": "योजना"}, {"label": "गळती कमी", "cue": "गळती"}]))
    for scene, mark in zip(data["scenes"], six):
        scene["section"] = mark
    assert explainer.validate_explainer(data, SOURCE, require_sections=True)["scenes"]
    with pytest.raises(ValueError, match="incomplete"):
        explainer.validate_explainer(sectioned(SECTION_ORDER), SOURCE, require_sections=True)
    bad = sectioned(["hook", "mechanism", "definition", "relevance", "wrapup"])
    with pytest.raises(ValueError, match="order"):
        explainer.validate_explainer(bad, SOURCE, require_sections=True)
    with pytest.raises(ValueError, match="section"):
        explainer.validate_explainer(good_explainer(), SOURCE, require_sections=True)


def test_prompt_names_the_required_structure():
    for name in explainer.SECTIONS:
        assert name in explainer.EXPLAINER_INSTRUCTION


def test_research_dossier_drops_unverified_lines_and_reports_urls(monkeypatch):
    import research

    monkeypatch.setattr(research.lp, "gemini_keys", lambda: ["k"])
    monkeypatch.setattr(research.lp, "genai", object())
    monkeypatch.setattr(research.lp, "candidate_gemini_models", lambda: ["m"])
    body = "HOOK: fact\n" + "- solid line about the topic. " * 40 + "\n- UNVERIFIED: maybe a number 99\n"
    text, urls = research.dossier("IPL", call=lambda model, key, prompt, grounded: (body, ["https://example.org/a"]))
    assert "UNVERIFIED" not in text and "solid line" in text and urls == ["https://example.org/a"]
    assert text.startswith("[Research notes by Gemini with Google Search]")


def test_research_falls_back_to_ungrounded_then_to_nothing(monkeypatch):
    import research

    monkeypatch.setattr(research.lp, "gemini_keys", lambda: ["k"])
    monkeypatch.setattr(research.lp, "genai", object())
    monkeypatch.setattr(research.lp, "candidate_gemini_models", lambda: ["m"])
    body = "- a plain fact about the topic. " * 40

    def call(model, key, prompt, grounded):
        if grounded:
            raise RuntimeError("search tool not supported")
        return body, []

    text, _ = research.dossier("topic", call=call)
    assert text.startswith("[Research notes by Gemini]")
    assert research.dossier("topic", call=lambda *a: ("short", [])) == ("", [])


def test_topic_sources_puts_the_gemini_research_first(monkeypatch):
    import research

    monkeypatch.setattr(research, "dossier", lambda topic: ("[Research notes by Gemini]\nfacts " * 3, ["https://example.org/r"]))
    monkeypatch.setattr(drafts.wiki_sources if hasattr(drafts, "wiki_sources") else __import__("wiki_sources"), "fetch_topic", lambda t: None)
    monkeypatch.setattr(drafts, "topic_reports", lambda *a, **k: [])
    text, urls = drafts.topic_sources("आयपीएल", research=True)
    assert text.startswith("[Research notes by Gemini]") and urls == ["https://example.org/r"]


# ----- freshness: today's date and dated headlines ------------------------------------------------


def test_prompt_carries_todays_date_and_the_freshness_rules():
    import research
    from datetime import datetime

    assert research.today_text(datetime(2026, 12, 6, 9, 0, tzinfo=research.IST)) == "6 December 2026"
    prompt = explainer.build_prompt("लाडकी बहीण योजना", "", "text", "", custom=True)
    assert "TODAY'S DATE" in prompt and "LATEST developments" in prompt and "Never describe an old status" in prompt


def test_research_prompt_demands_current_status_and_topic_type():
    import research

    assert "TOPIC TYPE: CURRENT" in research.RESEARCH_SYSTEM and "LATEST:" in research.RESEARCH_SYSTEM
    assert research.today_text() in research.research_prompt("x")
    assert research.is_current("TOPIC TYPE: CURRENT\nLATEST: x") and not research.is_current("TOPIC TYPE: EVERGREEN")


def test_latest_headlines_are_dated_newest_first_and_never_raise():
    import time
    import research

    class Feed:
        def __init__(self, entries):
            self.entries = entries

    def e(title, y, m, d):
        return {"title": title, "published_parsed": time.struct_time((y, m, d, 0, 0, 0, 0, 0, 0))}

    def parse(url):
        return Feed([e("जुनी बातमी", 2026, 10, 1), e("नवी बातमी", 2026, 12, 3)]) if "hl=mr" in url else Feed([e("नवी बातमी", 2026, 12, 3)])

    lines = research.latest_headlines("योजना", parse=parse)
    assert lines == ["- 2026-12-03 | नवी बातमी", "- 2026-10-01 | जुनी बातमी"]
    assert research.latest_headlines("x", parse=lambda url: (_ for _ in ()).throw(RuntimeError("down"))) == []


def test_topic_sources_adds_headlines_for_a_current_topic_only(monkeypatch):
    import research
    import wiki_sources

    monkeypatch.setattr(wiki_sources, "fetch_topic", lambda t: None)
    monkeypatch.setattr(drafts, "topic_reports", lambda *a, **k: [])
    monkeypatch.setattr(research, "latest_headlines", lambda topic: ["- 2026-12-03 | नवी बातमी"])
    monkeypatch.setattr(research, "dossier", lambda topic: ("TOPIC TYPE: CURRENT\nnotes", []))
    text, _ = drafts.topic_sources("योजना", research=True)
    assert "नवी बातमी" in text
    monkeypatch.setattr(research, "dossier", lambda topic: ("TOPIC TYPE: EVERGREEN\nnotes", []))
    text, _ = drafts.topic_sources("शिवनेरी", research=True)
    assert "नवी बातमी" not in text


def test_visual_polish_rules_are_in_the_remotion_code():
    from config import ROOT

    src = ROOT / "remotion/src"
    quiz = (src / "long/QuizScenes.tsx").read_text(encoding="utf-8")
    assert "92 : " in quiz and "optionFontSize" in quiz  # big question and option text
    assert "Math.sin(t * 2) * 3" not in quiz  # no wobbling glyph
    assert "return 0;" in (src / "long/Transitions.tsx").read_text(encoding="utf-8") or "=> 0;" in (src / "long/Transitions.tsx").read_text(encoding="utf-8")
    assert "HEADLINE_MOTION_ENABLED = false" in (src / "HeadlineMotion.tsx").read_text(encoding="utf-8")
    kit = (src / "long/kit.tsx").read_text(encoding="utf-8")
    assert "damping: 200" in kit and "scale(${0.86" not in kit
