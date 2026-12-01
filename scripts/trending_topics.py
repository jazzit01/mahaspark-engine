"""Trending and upcoming topics for the explainer (India, world, Maharashtra, upcoming events, celebrity talk).

Discovery only, no AI call: Google Trends India (search interest) and Google News feeds. A topic is ranked by how many
different publishers carry it plus its search traffic. Rumours, opinion pieces and clickbait are dropped by the editorial
desk rules; gossip is allowed only as reported, attributed news about public figures (the script prompt and the fact-check
enforce that, and the script still goes to you for approval before anything is voiced).
"""

from __future__ import annotations

import re
from urllib.parse import quote

import content_rules
import editorial_desk

NEWS = "https://news.google.com/rss"
TAIL = "hl=mr&gl=IN&ceid=IN:mr"
FEEDS = [
    ("trend", "https://trends.google.com/trending/rss?geo=IN"),
    ("india", f"{NEWS}/headlines/section/topic/NATION?{TAIL}"),
    ("world", f"{NEWS}/headlines/section/topic/WORLD?{TAIL}"),
    ("maharashtra", f"{NEWS}/search?q={quote('Maharashtra OR Pune OR Mumbai when:2d')}&{TAIL}"),
    ("gossip", f"{NEWS}/headlines/section/topic/ENTERTAINMENT?{TAIL}"),
    ("upcoming", f"{NEWS}/search?q={quote('आगामी OR upcoming OR होणार when:7d')}&{TAIL}"),
]
LABELS = {"trend": "ट्रेंडिंग", "india": "भारत", "world": "जग", "maharashtra": "महाराष्ट्र", "gossip": "चर्चेतले", "upcoming": "आगामी"}


class Topic(dict):
    """{topic, kind, traffic, coverage, score}"""


def traffic(text: str) -> int:
    """'200K+' -> 200000, '2M+' -> 2000000, '500+' -> 500."""
    match = re.match(r"\s*([\d,.]+)\s*([KkMm]?)", str(text or ""))
    if not match:
        return 0
    value = float(match.group(1).replace(",", "") or 0)
    return int(value * {"": 1, "k": 1_000, "m": 1_000_000}[match.group(2).lower()])


def clean_title(title: str) -> str:
    return re.sub(r"\s+-\s+[^-]{2,40}$", "", str(title or "")).strip()


def read_feed(url: str):
    import feedparser

    return feedparser.parse(url).entries[:12]


def discover(limit: int = 12, read=read_feed) -> list[Topic]:
    """Candidate topics, best first. A feed that fails is skipped."""
    items = []
    for kind, url in FEEDS:
        try:
            entries = read(url)
        except Exception as exc:  # noqa: BLE001
            print(f"⚠️ Trending feed failed ({kind}): {str(exc)[:80]}")
            continue
        for entry in entries:
            title = clean_title(entry.get("title", ""))
            if not title or content_rules.skip_news(title, ""):
                continue
            items.append({"topic": title, "kind": kind, "traffic": traffic(entry.get("ht_approx_traffic", "")),
                          "title": entry.get("title", title), "publisher": entry.get("source", {}).get("title", "") if isinstance(entry.get("source"), dict) else ""})
    fake = [type("C", (), {"title": it["title"], "summary": "", "feed": it["kind"]}) for it in items]
    counts = editorial_desk.coverage_counts(fake) if fake else []
    topics: list[Topic] = []
    for it, cover, cand in zip(items, counts, fake):
        reason = editorial_desk.rejection(type("C", (), {"title": it["topic"], "summary": it["topic"], "feed": ""}))
        if reason.startswith(("unverified", "opinion", "clickbait")):
            continue
        score = cover + min(3.0, it["traffic"] / 100_000)
        topics.append(Topic(topic=it["topic"], kind=it["kind"], traffic=it["traffic"], coverage=cover, score=round(score, 2)))
    topics.sort(key=lambda t: -t["score"])
    unique: list[Topic] = []
    seen: list[set[str]] = []
    for t in topics:
        tok = editorial_desk.tokens(t["topic"])
        if any(editorial_desk.same_story(tok, o) for o in seen):
            continue
        seen.append(tok)
        unique.append(t)
    # keep the mix wide: no more than 3 of one kind among the first picks
    out, per_kind = [], {}
    for t in unique:
        if per_kind.get(t["kind"], 0) >= 3:
            continue
        per_kind[t["kind"]] = per_kind.get(t["kind"], 0) + 1
        out.append(t)
    return out[:limit]
