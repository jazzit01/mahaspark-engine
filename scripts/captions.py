"""The ONE caption template of every reel and Short (owner decision, Dec 2026), for Telegram, YouTube, Facebook, Instagram:

    <headline>

    <one or two sentences of summary>

    <question for the audience> 👇 कमेंट करा

    📲 तुमच्या WhatsApp ग्रुपवर शेअर करा
    🔔 रोज ताज्या बातम्यांसाठी MahaSpark ला फॉलो करा

    <the book in 1-2 lines>

    <hashtags>

Facts and wording come from the validated story; nothing here invents news. The question is written by the model
(``engagement_question``, checked in ``editorial_engine.clean_question``) or falls back to a neutral default.
"""
from __future__ import annotations

import re

import promo

COMMENT_CTA = "👇 कमेंट करा"
SHARE_LINE = "📲 तुमच्या WhatsApp ग्रुपवर शेअर करा"
FOLLOW_LINE = "🔔 रोज ताज्या बातम्यांसाठी MahaSpark ला फॉलो करा"
DEFAULT_QUESTION = "तुम्हाला याबद्दल काय वाटतं?"
MAX_SUMMARY_CHARS = 320


def first_sentences(text: str, count: int = 2, limit: int = MAX_SUMMARY_CHARS) -> str:
    """The first ``count`` sentences (Marathi or English full stops), cut at a sentence end within ``limit``."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    parts = re.findall(r"[^.।]+[.।]?", text)
    out = ""
    for part in parts[:count]:
        if out and len(out) + len(part) > limit:
            break
        out += part
    out = out.strip() or text[:limit]
    return out if out[-1:] in ".।" or not out else out + "."


def question_line(story: dict) -> str:
    question = str(story.get("engagement_question") or "").strip() or DEFAULT_QUESTION
    return f"{question} {COMMENT_CTA}"


def build(story: dict, where: str = "youtube", hashtags: bool = True, limit: int | None = None) -> str:
    five = story.get("five_w_one_h") or {}
    headline = str(story.get("social_title") or "").strip() or (story.get("scenes") or [{}])[0].get("headline", "")
    summary = first_sentences(story.get("social_caption") or five.get("what") or "")
    parts = [headline, summary, question_line(story), f"{SHARE_LINE}\n{FOLLOW_LINE}", promo.caption_block(where)]
    if hashtags:
        parts.append(" ".join(str(story.get("hashtags", "")).split()[:30]))
    text = "\n\n".join(p for p in parts if p and p.strip())
    if limit and len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text
