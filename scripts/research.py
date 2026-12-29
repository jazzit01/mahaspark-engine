"""Gemini research for the explainer: a fact dossier for ANY topic the person gives, not only Wikipedia topics.

Gemini is asked (with Google Search grounding when the model supports it, otherwise from its own knowledge) to write
a structured research note. Lines it marks UNVERIFIED are dropped. The note becomes part of the reference text the
explainer is written and checked against, next to Wikipedia and the person's own article links.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import llm_providers as lp

IST = timezone(timedelta(hours=5, minutes=30))


def today_text(now: datetime | None = None) -> str:
    """Today's date in India, e.g. '6 December 2026'."""
    d = (now or datetime.now(IST)).astimezone(IST)
    return f"{d.day} {d.strftime('%B %Y')}"


RESEARCH_SYSTEM = """
You are a careful research editor preparing a fact dossier for a Marathi news channel's explainer video on ONE topic.
Collect facts from reliable sources (use Google Search when it is available). Write plain English prose and short
bullet lines, with the Marathi/Devanagari name or term in brackets where one is commonly used. Never invent anything.
Give exact dates, numbers and names only when you are sure; otherwise leave the number out. Prefix any line you are not
sure about with "UNVERIFIED:". No opinions, no rumours, no personal-life gossip; for a person, only the public role.
For a current or upcoming topic, say plainly what is known and attribute claims to who made them.

FRESHNESS IS CRITICAL. Today's date is {today}. First decide the topic type and write it as the very first line:
"TOPIC TYPE: CURRENT" (a scheme, policy, crisis, relief package, election, court case, project, product or any ongoing
matter whose facts change) or "TOPIC TYPE: EVERGREEN" (history, science, a concept, a person's past). For a CURRENT topic
search for the NEWEST information (the last 60 days first), give its status as of today with exact dates, and never present
old information as the current position; say plainly when the latest update you could find is old.

Organise the dossier under exactly these headings:
LATEST: (CURRENT topics only) the newest developments, newest first, each with its date, and the status as of today.
HOOK: the single most surprising or important fact, and the question a viewer would ask.
DEFINITION: what it is, in two or three plain sentences.
RELEVANCE: why it matters to people in Maharashtra and India today.
MECHANISM: how it works or how it happens, step by step (process, rules, stages, cause and effect).
CONTEXT: origin, history and dated timeline, key people or institutions, key numbers, a comparison, what changed over time.
WRAP-UP: the main takeaways and what to watch next.
""".strip()

MIN_DOSSIER_CHARS = 700


def research_prompt(topic: str) -> str:
    return f"Today is {today_text()}.\nTopic: {topic.strip()}\n\nWrite the research dossier now (about 600 to 900 words)."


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
    config = lp.types.GenerateContentConfig(system_instruction=RESEARCH_SYSTEM.replace("{today}", today_text()), temperature=0.2, tools=tools)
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


def is_current(notes: str) -> bool:
    """True when the dossier says the topic is an ongoing one (its first line, 'TOPIC TYPE: CURRENT')."""
    return bool(re.search(r"TOPIC TYPE:\s*\**CURRENT", notes or "", flags=re.I))


def latest_headlines(topic: str, days: int = 60, limit: int = 12, parse=None) -> list[str]:
    """Dated headlines about the topic from the last ``days`` days (Google News RSS), newest first, as plain lines.
    Never raises; returns [] when the feed is unreachable."""
    if parse is None:
        import feedparser

        parse = feedparser.parse
    rows: dict[str, tuple] = {}
    for hl, gl, ceid in (("mr", "IN", "IN:mr"), ("en-IN", "IN", "IN:en")):
        url = f"https://news.google.com/rss/search?q={quote(topic)}+when:{days}d&hl={hl}&gl={gl}&ceid={ceid}"
        try:
            entries = parse(url).entries
        except Exception as exc:  # noqa: BLE001
            print(f"⚠️ Latest-news search failed: {str(exc)[:80]}")
            continue
        for e in entries[:20]:
            title = re.sub(r"\s+", " ", str(e.get("title") or "")).strip()
            stamp = e.get("published_parsed")
            if not title or not stamp or title in rows:
                continue
            rows[title] = (tuple(stamp)[:6], str((e.get("source") or {}).get("title", "")) if hasattr(e.get("source", None), "get") else "")
    ordered = sorted(rows.items(), key=lambda kv: kv[1][0], reverse=True)[:limit]
    return [f"- {y:04d}-{m:02d}-{d:02d} | {title}" + (f" ({src})" if src else "") for title, ((y, m, d, *_), src) in ordered]


# ----- one NEWS story: search-grounded fact sheet so a thin report can become a full one-minute video -----------------

NEWS_SYSTEM = """
You are a careful news research editor for a Marathi prime-time news channel. You get ONE news story (headline, short
summary, maybe part of an article). Use Google Search to find OTHER reports of the SAME event from reliable publishers
(Marathi, Hindi and English) and collect every verifiable detail, newest first. Today's date is {today}.

Write a plain English fact sheet (Marathi/Devanagari names in brackets where common) under exactly these headings:
WHAT HAPPENED: the full event in detail, step by step.
WHO: every person, official, institution or company named, with their exact role.
WHEN AND WHERE: exact date, time, place, district.
NUMBERS: every figure (amounts, counts, percentages, dates) exactly as reported, and who stated it.
STATEMENTS: what named people or institutions said, attributed ("X said ..."). Allegations stay allegations, attributed
to the person or institution making them.
BACKGROUND: dated earlier events that explain the story, a comparison, why it matters to people in Maharashtra.
WHAT NEXT: the next step that was announced (hearing, deadline, decision), if any.

RULES: Only facts that appear in at least one report you found. Nothing from memory, nothing guessed, no opinion, no
rumour, no unattributed "sources say", no editorial adjectives. If two reports disagree, give both with their source.
Prefix any line you are not sure about with "UNVERIFIED:". If search finds nothing beyond the given text, write exactly
"NO FURTHER REPORTS" and nothing else. Never repeat the same fact twice. About 500 to 800 words.
""".strip()

MIN_NEWS_DOSSIER_CHARS = 600


def news_prompt(title: str, summary: str, article: str) -> str:
    body = (article or "")[:3000]
    return f"Story headline: {title.strip()}\nSummary: {summary.strip()}\nText we already have:\n{body}\n\nWrite the fact sheet now."


def _call_news(model: str, key: str, prompt: str):
    client = lp.genai.Client(api_key=key)
    config = lp.types.GenerateContentConfig(
        system_instruction=NEWS_SYSTEM.replace("{today}", today_text()), temperature=0.1,
        tools=[lp.types.Tool(google_search=lp.types.GoogleSearch())],
    )
    response = client.models.generate_content(model=model, contents=prompt, config=config)
    return response.text or "", _grounding_urls(response)


def news_dossier(title: str, summary: str, article: str, call=_call_news) -> str:
    """Search-grounded fact sheet for one news story, or '' (never raises). A sheet is used ONLY when Google Search
    really returned sources (no search = the model would write from memory, which is not allowed for news)."""
    keys = lp.gemini_keys()
    if not keys or lp.genai is None:
        return ""
    prompt = news_prompt(title, summary, article)
    for model in lp.candidate_gemini_models():
        for key in keys:
            try:
                text, urls = call(model, key, prompt)
            except Exception as exc:  # noqa: BLE001
                if lp.is_auth_error(exc) or lp.is_quota_error(exc) or lp.is_model_missing(exc):
                    break
                print(f"⚠️ News research ({model}) failed: {str(exc)[:100]}")
                continue
            text = clean_dossier(text)
            if "NO FURTHER REPORTS" in text.upper() or len(text) < MIN_NEWS_DOSSIER_CHARS:
                return ""
            if not urls:
                print("ℹ️ News research had no search sources; not used.")
                return ""
            print(f"🔎 News research: {len(text)} characters from {len(urls)} source(s).")
            return "Research notes from Google Search (other publishers' reports of the same event):\n" + text
    return ""
