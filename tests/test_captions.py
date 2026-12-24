import captions
import editorial_engine as ee
import promo

STORY = {
    "social_title": "पुणे टॅक्सी, अ‍ॅप कॅब: १ जानेवारीपासून भाडेवाढ लागू",
    "social_caption": "भाड्यात वाढ होणार असून नवे दर १ जानेवारीपासून लागू होतील. आरटीओने आदेश काढला. तिसरे वाक्य येथे नको.",
    "engagement_question": "तुम्हाला ही भाडेवाढ योग्य वाटते का?",
    "hashtags": "#MahaSpark #Pune #PuneNews #मराठीबातम्या",
    "five_w_one_h": {},
    "scenes": [],
}


def test_template_order_and_lines(monkeypatch):
    monkeypatch.setenv("PRODUCT_URL", "https://example.com/shatmarg")
    text = captions.build(STORY, "youtube")
    blocks = text.split("\n\n")
    assert blocks[0] == STORY["social_title"]
    assert blocks[1].count("।") + blocks[1].count(".") == 2  # at most two sentences
    assert "तिसरे" not in text
    assert blocks[2] == "तुम्हाला ही भाडेवाढ योग्य वाटते का? 👇 कमेंट करा"
    assert blocks[3] == "📲 तुमच्या WhatsApp ग्रुपवर शेअर करा\n🔔 रोज ताज्या बातम्यांसाठी MahaSpark ला फॉलो करा"
    assert blocks[4].startswith("📘 शतमार्ग") and blocks[4].count("\n") == 1 and "https://example.com/shatmarg" in blocks[4]
    assert blocks[5].startswith("#MahaSpark")


def test_instagram_points_to_the_bio_and_book_is_absent_without_a_link(monkeypatch):
    monkeypatch.setenv("PRODUCT_URL", "https://example.com/shatmarg")
    assert "https://example.com" not in captions.build(STORY, "instagram") and "बायोमध्ये" in captions.build(STORY, "instagram")
    monkeypatch.delenv("PRODUCT_URL")
    assert "शतमार्ग" not in captions.build(STORY, "youtube")


def test_missing_question_uses_a_neutral_default():
    story = {**STORY, "engagement_question": ""}
    assert captions.question_line(story) == "तुम्हाला याबद्दल काय वाटतं? 👇 कमेंट करा"


def test_clean_question_accepts_only_a_short_marathi_question():
    assert ee.clean_question("तुम्हाला ही भाडेवाढ योग्य वाटते का?") == "तुम्हाला ही भाडेवाढ योग्य वाटते का?"
    assert ee.clean_question("हे योग्य वाटते का 👇?") != ""
    assert ee.clean_question("योग्य आहे") == ""  # not a question
    assert ee.clean_question("Is this fair to Pune people?") == ""  # Latin letters
    assert ee.clean_question("धक्कादायक निर्णय योग्य वाटतो का?") == ""  # banned wording
    assert ee.clean_question("क" * 90 + "?") == ""
