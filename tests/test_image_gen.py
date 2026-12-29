"""The AI picture of the poster thumbnail (scripts/image_gen.py): safe fixed prompts, tolerant parsing, never blocks a story."""
import base64
import io

import image_gen
import thumbnails
from PIL import Image


def _png(color=(30, 60, 120), size=(640, 360)):
    buf = io.BytesIO()
    Image.effect_noise(size, 80).convert("RGB").save(buf, "PNG")  # noise so the file is not tiny
    return buf.getvalue()


def test_every_poster_picture_key_has_a_scene_and_every_prompt_is_safe():
    assert set(image_gen.SCENES) == set(thumbnails.MOTIF_KEYS)
    for key in thumbnails.MOTIF_KEYS:
        p = image_gen.prompt_for(key)
        for must in ("No recognisable real person", "no text", "no logos", "no injured people", "no bodies"):
            assert must in p
        assert "Photorealistic" in p
    assert "blue tint" in image_gen.prompt_for("water", "blue")
    assert image_gen.prompt_for("unknown-key") == image_gen.prompt_for("news")  # never an empty or free-form scene
    story_prompt = image_gen.prompt_for("money", story_context="महाराष्ट्राच्या कर्जात ८.८७ लाख कोटींची वाढ")
    assert "८.८७ लाख कोटी" in story_prompt
    assert "one unmistakable focal subject" in story_prompt


def test_parse_image_reads_both_key_styles_and_ignores_text_only_replies():
    raw = b"\x89PNGdata"
    b64 = base64.b64encode(raw).decode()
    assert image_gen.parse_image({"candidates": [{"content": {"parts": [{"text": "ok"}, {"inlineData": {"data": b64}}]}}]}) == raw
    assert image_gen.parse_image({"candidates": [{"content": {"parts": [{"inline_data": {"data": b64}}]}}]}) == raw
    assert image_gen.parse_image({"candidates": [{"content": {"parts": [{"text": "sorry"}]}}]}) is None
    assert image_gen.parse_image({}) is None


def test_generate_saves_a_jpeg_reuses_it_and_fails_soft(tmp_path, monkeypatch):
    monkeypatch.setattr(image_gen, "gemini_keys", lambda: ["k"])
    monkeypatch.setattr(image_gen, "model_chain", lambda key: ["fake-image-model"])
    calls = []

    def fake(model, prompt, key):
        calls.append(model)
        return _png()

    monkeypatch.setattr(image_gen, "_request", fake)
    path = image_gen.generate("fire", out_dir=tmp_path)
    assert path and path.startswith("thumb_ai/fire-") and path.endswith(".jpg")
    saved = tmp_path / path.split("/")[1]
    assert Image.open(saved).format == "JPEG"
    assert image_gen.generate("fire", out_dir=tmp_path) == path and len(calls) == 1  # cached by prompt hash: no second call
    monkeypatch.setattr(image_gen, "_request", lambda *a: None)  # model gives nothing -> None, thumbnail keeps the drawn picture
    assert image_gen.generate("water", out_dir=tmp_path) is None

    def boom(*a):
        raise RuntimeError("network down")

    monkeypatch.setattr(image_gen, "_request", boom)
    assert image_gen.generate("court", out_dir=tmp_path) is None  # an exception never reaches the story


def test_generate_is_off_without_keys_or_when_switched_off(tmp_path, monkeypatch):
    monkeypatch.setattr(image_gen, "gemini_keys", lambda: [])
    assert image_gen.generate("fire", out_dir=tmp_path) is None
    monkeypatch.setattr(image_gen, "gemini_keys", lambda: ["k"])
    monkeypatch.setenv("THUMB_AI_IMAGE", "0")
    assert image_gen.generate("fire", out_dir=tmp_path) is None


def test_poster_props_carry_the_picture_only_for_the_poster_style():
    assert thumbnails.variant_props("poster", "आग", image="thumb_ai/fire-1.jpg")["image"] == {"src": "thumb_ai/fire-1.jpg"}
    assert thumbnails.variant_props("poster", "आग")["image"] is None
    assert thumbnails.variant_props("bold", "आग", image="thumb_ai/fire-1.jpg")["image"] is None
