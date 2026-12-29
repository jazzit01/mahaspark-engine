"""Realistic AI picture for the poster thumbnail (Gemini image model, same API keys as the script and the voice).

One picture per video, made from the poster's picture key (`thumbnails.motif_for`), so the scene always matches the story's
topic. The prompt is fixed per topic (no extra text-model call, no quota spent on writing prompts) and carries the safety
rules of a news channel: a generic, illustrative scene, never a real person, never a recognisable face, no text, no logo,
no flag, no injury or body, even for death and crime stories (only the aftermath from far away: emergency vehicles, a
cordon, smoke). Anything that fails returns None and the thumbnail keeps the drawn picture, so a story is never blocked.

Env: ``GEMINI_IMAGE_MODEL`` (one name or a comma list; else discovered: every model the key can see whose id contains
"image" and that supports generateContent), ``THUMB_AI_IMAGE=0`` turns it off.
"""
from __future__ import annotations

import base64
import hashlib
import re
from pathlib import Path

import requests

from config import get_env_value
from llm_providers import gemini_keys

API_BASE = "https://generativelanguage.googleapis.com/v1beta"
OUT_DIR = Path(__file__).resolve().parent.parent / "remotion" / "public" / "thumb_ai"
IMAGE_MODELS_DEFAULT = ["gemini-2.5-flash-image", "gemini-2.5-flash-image-preview"]

SAFETY = (
    "Photorealistic news photograph, wide 16:9 composition, cinematic natural light, shallow depth of field, rich detail. "
    "Generic illustrative scene in India. No recognisable real person, no close-up of any face (people only small and far away "
    "or from behind), no text, no letters, no numbers, no logos, no flags, no watermark, no injured people, no bodies, no blood."
)
# English scene per picture key of thumbnails.MOTIF_KEYS; the story's own details never enter the prompt (nothing invented).
SCENES = {
    "water": "A dry city water tank and empty steel pots lined up at a public tap, a thin trickle of water, warm evening haze.",
    "court": "The imposing steps and pillars of an Indian high court building at golden hour, a brass scales-of-justice statue in the foreground.",
    "siren": "Police vehicles with flashing blue and red lights parked on a night street behind a yellow cordon tape, wet road reflections.",
    "fire": "A large building fire at night seen from far across the street, orange flames and thick smoke, fire engines and firefighters as tiny silhouettes.",
    "weather": "Dramatic dark monsoon clouds over a flooded Indian city street, heavy rain, reflections on water, commuters tiny in the distance.",
    "money": "Stacks of Indian rupee notes and coins on a wooden table beside a calculator, soft office light, blurred bank counter behind.",
    "vote": "An Indian election polling booth with a ballot box and a voting machine, ink-stained fingers pressed on the table edge, no faces.",
    "health": "A quiet modern Indian hospital corridor with a stretcher and a stethoscope on a desk, soft clinical light, nobody close to camera.",
    "farm": "A farmer's field at sunrise in Maharashtra, rows of crops and a bullock cart, golden light, a lone farmer far away seen from behind.",
    "transport": "A busy Indian highway at dusk with trucks and a local bus, long-exposure light trails, an overpass and road signs without any text.",
    "power": "High-voltage electricity pylons and transformers against a deep blue evening sky, glowing cables, an industrial substation.",
    "document": "An official government file and stamped papers on a desk in an Indian government office, a pen and a rubber stamp, window light.",
    "building": "A tall under-construction residential tower with cranes at dusk in an Indian metro city, scaffolding, warm city lights.",
    "trophy": "A golden trophy on a cricket pitch in a floodlit stadium at night, confetti in the air, an empty stadium stand blurred behind.",
    "globe": "A world globe on a desk in front of a large window showing a city skyline, soft dramatic light, maps blurred in the background.",
    "school": "An Indian school classroom with wooden benches, a green chalkboard and school bags, sunbeams through the windows, empty of children.",
    "news": "A modern television news studio with large blue screens and a desk, dramatic red and blue lighting, no people.",
}


def enabled() -> bool:
    return get_env_value("THUMB_AI_IMAGE").strip() != "0" and bool(gemini_keys())


def prompt_for(motif: str, accent_hint: str = "", story_context: str = "") -> str:
    """Build a topic-led illustration prompt using only the short story details supplied by the editor."""
    scene = SCENES.get(motif) or SCENES["news"]
    tone = f" Colour grade with a subtle {accent_hint} tint." if accent_hint else ""
    context = re.sub(r"\\s+", " ", str(story_context or "")).strip()[:420]
    story_direction = (
        f" The specific news subject to depict is: {context}. Make the main visual clearly reflect this subject "
        "using only the objects, institution type, place or action explicitly named in that line. "
        "If the line is abstract or unclear, use a restrained symbolic editorial illustration based on the topic "
        "category instead of inventing a scene."
        if context else ""
    )
    return (
        f"{scene}{story_direction} {SAFETY} "
        "This is an illustrative thumbnail, not documentary evidence or a claim that this exact scene was photographed. "
        "Do not invent a specific incident, identifiable person, building, official seal, signboard or location detail. "
        "Keep one unmistakable focal subject, with clean negative space on the left for a large headline. "
        "Avoid collages, unrelated props, busy backgrounds and multiple competing subjects."
        f"{tone}"
    )


def _discover(api_key: str) -> list[str]:
    try:
        resp = requests.get(f"{API_BASE}/models", params={"pageSize": 1000}, headers={"x-goog-api-key": api_key}, timeout=20)
        if resp.status_code != 200:
            return []
        out = []
        for m in resp.json().get("models", []):
            name = str(m.get("name", "")).removeprefix("models/")
            if "image" in name.lower() and "generateContent" in (m.get("supportedGenerationMethods") or []):
                out.append(name)
        return out
    except (requests.RequestException, ValueError):
        return []


def model_chain(api_key: str) -> list[str]:
    configured = [m.strip() for m in get_env_value("GEMINI_IMAGE_MODEL").split(",") if m.strip()]
    found = _discover(api_key)
    known_visible = [m for m in IMAGE_MODELS_DEFAULT if m in found]
    other = [m for m in found if m not in IMAGE_MODELS_DEFAULT and "preview" not in m.lower()]
    return list(dict.fromkeys(configured + known_visible + other + IMAGE_MODELS_DEFAULT))


def parse_image(payload: dict) -> bytes | None:
    """The first inline image in a generateContent reply (camelCase or snake_case keys), or None."""
    for cand in payload.get("candidates") or []:
        for part in (cand.get("content") or {}).get("parts") or []:
            inline = part.get("inlineData") or part.get("inline_data") or {}
            data = inline.get("data")
            if data:
                try:
                    return base64.b64decode(data)
                except ValueError:
                    return None
    return None


def _request(model: str, prompt: str, api_key: str) -> bytes | None:
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}}
    resp = requests.post(f"{API_BASE}/models/{model}:generateContent", json=body, headers={"x-goog-api-key": api_key}, timeout=120)
    if resp.status_code != 200:
        print(f"⚠️ Image model {model}: HTTP {resp.status_code} {resp.text[:160]!r}")
        return None
    return parse_image(resp.json())


def generate(motif: str, accent_hint: str = "", out_dir: Path | None = None, story_context: str = "") -> str | None:
    """Make or reuse a story-specific editorial illustration for a poster thumbnail."""
    if not enabled():
        return None
    out_dir = out_dir or OUT_DIR
    prompt = prompt_for(motif, accent_hint, story_context)
    name = f"{re.sub(r'[^a-z]', '', motif) or 'news'}-{hashlib.sha1(prompt.encode()).hexdigest()[:8]}.jpg"
    target = out_dir / name
    if target.exists() and target.stat().st_size > 20_000:
        return f"thumb_ai/{name}"
    try:
        for api_key in gemini_keys():
            for model in model_chain(api_key):
                data = _request(model, prompt, api_key)
                if data and len(data) > 20_000:
                    out_dir.mkdir(parents=True, exist_ok=True)
                    _save_jpeg(data, target)
                    print(f"🖼️ AI picture '{motif}' made with {model}")
                    return f"thumb_ai/{name}"
    except Exception as exc:  # noqa: BLE001 - a thumbnail picture must never stop a story
        print(f"⚠️ AI picture failed: {exc}")
    return None


def _save_jpeg(data: bytes, target: Path) -> None:
    """Store as a 1280-px-wide JPEG (any input format): small files, and the same size for every picture."""
    try:
        import io

        from PIL import Image

        img = Image.open(io.BytesIO(data)).convert("RGB")
        if img.width > 1280:
            img = img.resize((1280, round(img.height * 1280 / img.width)))
        img.save(target, "JPEG", quality=88)
    except Exception:  # noqa: BLE001
        target.write_bytes(data)
