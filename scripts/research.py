"""Gemini research for the explainer: a fact dossier for ANY topic the person gives, not only Wikipedia topics.

Gemini is asked (with Google Search grounding when the model supports it, otherwise from its own knowledge) to write
a structured research note. Lines it marks UNVERIFIED are dropped. The note becomes part of the reference text the
explainer is written and checked against, next to Wikipedia and the person's own article links.
"""

from __future__ import annotations

import re

import llm_providers as lp

RESEARCH_SYSTEM = """
You are a careful research editor preparing a fact dossier for a Marathi news channel's explainer video on ONE topic.
Collect facts from reliable sources (use Google Search when it is available). Write plain English prose and short
bullet lines, with the Marathi/Devanagari name or term in brackets where one is commonly used. Never invent anything.
Give exact dates, numbers and names only when you are sure; otherwise leave the number out. Prefix any line you are not
sure about with "UNVERIFIED:". No opinions, no rumours, no personal-life gossip; for a person, only the public role.
For a current or upcoming topic, say plainly what is known and attribute claims to who made them.

Organise the dossier under exactly these headings:
HOOK: the single most surprising or important fact, and the question a viewer would ask.
DEFINITION: what it is, in two or three plain sentences.
RELEVANCE: why it matters to people in Maharashtra and India today.
MECHANISM: how it works or how it happens, step by step (process, rules, stages, cause and effect).
CONTEXT: origin, history and dated timeline, key people or institutions, key numbers, a comparison, what changed over time.
WRAP-UP: the main takeaways and what to watch next.
""".strip()

MIN_DOSSIER_CHARS = 700


def research_prompt(topic: str) -> str:
    return f"Topic: {topic.strip()}\n\nWrite the research dossier now (about 600 to 900 words)."


def _grounding_urls(response) -> list[str]:
    urls: list[str] = []
    try:
        for cand in response.candidates or []:
            meta = getattr(cand, "grounding_metadata", None)
            for chunk in getattr(meta, "grounding_chunks", None) or []:
                uri = getattr(getattr(chunk, "web", None), "uri", "") or ""
                if uri.startswith("http"):
                    urls.append(uri)
    except Exception:  # noqa: BLE001 - sources are a nice-to-have
        pass
    return list(dict.fromkeys(urls))[:6]


def _call_gemini(model: str, key: str, prompt: str, grounded: bool):
    client = lp.genai.Client(api_key=key)
    tools = [lp.types.Tool(google_search=lp.types.GoogleSearch())] if grounded else None
    config = lp.types.GenerateContentConfig(system_instruction=RESEARCH_SYSTEM, temperature=0.2, tools=tools)
    response = client.models.generate_content(model=model, contents=prompt, config=config)
    return response.text or "", _grounding_urls(response)


def clean_dossier(text: str) -> str:
    """Drop the lines the model itself marked UNVERIFIED and tidy blank lines."""
    kept = [line for line in str(text or "").splitlines() if not re.match(r"\s*[-*•]?\s*\**UNVERIFIED", line, flags=re.I)]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


def dossier(topic: str, call=_call_gemini) -> tuple[str, list[str]]:
    """(dossier text, source urls). Empty text when no Gemini key/model could answer; never raises."""
    keys = lp.gemini_keys()
    if not keys or lp.genai is None:
        return "", []
    prompt = research_prompt(topic)
    for model in lp.candidate_gemini_models():
        for key in keys:
            for grounded in (True, False):  # some models refuse the search tool: then answer from their own knowledge
                try:
                    text, urls = call(model, key, prompt, grounded)
                except Exception as exc:  # noqa: BLE001
                    if lp.is_auth_error(exc) or lp.is_quota_error(exc) or lp.is_model_missing(exc):
                        break  # this key/model is no use: try the next one
                    print(f"⚠️ Research ({model}, grounded={grounded}) failed: {str(exc)[:100]}")
                    continue
                text = clean_dossier(text)
                if len(text) >= MIN_DOSSIER_CHARS:
                    print(f"🔎 Gemini research: {len(text)} characters{' with Google Search' if grounded else ' (no search)'}.")
                    return f"[Research notes by Gemini{' with Google Search' if grounded else ''}]\n{text}", urls
    print("⚠️ Gemini research gave nothing usable; using Wikipedia and your links only.")
    return "", []
