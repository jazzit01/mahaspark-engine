"""Editorial desk: what is worth a video, decided without any AI call (so it costs no quota).

RSS is only DISCOVERY. Every feed item is classified into one of four core categories, grouped with the same story from
other publishers (coverage = demand), scored and ranked; low-value, repetitive and unverified items are rejected here.
Passing the desk only QUEUES a story. Publishing still needs the full pipeline: article text, fact-only script,
validators and the duplicate guard.

Score (0-1) = 0.25 audience relevance + 0.25 public impact + 0.20 demand (how many publishers carry it) + 0.15 freshness
+ 0.15 explanatory potential, times the audience weight of the category (``data/audience.json``) and a balance factor
that favours a category that has not aired lately.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

AUDIENCE_FILE = Path(__file__).resolve().parent.parent / "data" / "audience.json"

CATEGORIES = {
    "politics": "महाराष्ट्र राजकारण",
    "crime": "गुन्हे आणि अपघात",
    "government": "शासकीय निर्णय",
    "public": "जनहिताच्या बातम्या",
    "incident": "घटना आणि संघर्ष",
    "local": "स्थानिक बातम्या",
}
TIE_ORDER = ["crime", "government", "politics", "incident", "local", "public"]

KEYWORDS = {
    "politics": ["आमदार", "खासदार", "मुख्यमंत्री", "उपमुख्यमंत्री", "विधानसभा", "विधान परिषद", "निवडणूक", "महायुती", "महाविकास", "भाजप",
                 "शिवसेना", "राष्ट्रवादी", "काँग्रेस", "मनसे", "फडणवीस", "शिंदे", "पवार", "ठाकरे", "युती", "आघाडी", "मतदार", "राजीनामा",
                 "पक्षप्रवेश", "प्रचार", "उमेदवार", "pawar", "thackeray", "shinde", "fadnavis", "sharad", "ajit", "congress", "shiv sena", "bjp", "ncp", "mla", "election", "assembly", "politics"],
    "crime": ["गुन्हा", "अटक", "खून", "हत्या", "बलात्कार", "चोरी", "दरोडा", "फसवणूक", "पोलीस", "पोलिस", "आरोपी", "अपघात", "जखमी",
              "स्फोट", "आग लागली", "आगीत", "कोसळ", "तस्करी", "हल्ला", "एफआयआर", "accident", "murder", "arrest", "police", "fir", "crash"],
    "government": ["शासन निर्णय", "जीआर", "मंत्रिमंडळ", "निर्णय", "योजना", "अनुदान", "मंजूर", "अध्यादेश", "अधिसूचना", "धोरण", "भरती",
                   "परिपत्रक", "विधेयक", "कायदा", "सरकारी", "शासन", "अर्थसंकल्प", "नियमावली", "कामगार", "वेतन", "किमान वेतन", "कामाची वेळ",
                   "कामाचे तास", "केंद्र सरकार", "केंद्रीय", "पंतप्रधान", "संसद", "लोकसभा", "राज्यसभा", "सर्वोच्च न्यायालय", "रिझर्व्ह बँक", "जीएसटी", "union cabinet", "supreme court", "wage", "rules", "labour", "law", "policy", "cabinet", "scheme", "notification", "subsidy", "bill", "gr "],
    "public": ["पाणी", "पाऊस", "हवामान", "शेतकरी", "कांदा", "भाव", "आरोग्य", "रुग्णालय", "वैद्यकीय", "वैद्यक", "लस", "कर्करोग", "एचपीव्ही", "आजार", "डॉक्टर", "औषध", "फी", "शुल्क", "वैद्यकीय शिक्षण",
               "vaccine", "vaccination", "cancer", "medical", "health", "fees",
               # sport and film news are kept (owner decision): they run as public-interest stories
               "क्रिकेट", "आयपीएल", "कबड्डी", "फुटबॉल", "ऑलिम्पिक", "खेळाडू", "चित्रपट", "सिनेमा", "अभिनेत्री", "अभिनेता",
               "ट्रेलर", "ओटीटी", "बॉलिवूड", "ipl", "cricket", "football", "movie", "film", "bollywood", "box office", "trailer", "शाळा", "शिक्षण", "वीज", "रस्ता", "मेट्रो",
               "रेल्वे", "वाहतूक", "महागाई", "पेट्रोल", "डिझेल", "अलर्ट", "पूर", "दुष्काळ", "रेशन", "धरण", "लसीकरण", "विमानतळ", "टर्मिनल", "उद्घाटन", "पाणीकपात", "airport", "weather", "farmers",
               "price", "hospital", "school", "metro", "traffic", "alert"],
    "incident": ["हाणामारी", "राडा", "दंगल", "तणाव", "आंदोलन", "मोर्चा", "संघर्ष", "वाद पेटला", "बंद पुकारला", "लाठीचार्ज", "दगडफेक", "जाळपोळ",
                 "भूकंप", "दरड", "चेंगराचेंगरी", "clash", "protest", "riot", "tension", "stone pelting", "landslide"],
    "local": ["महापालिका", "महानगरपालिका", "नगरपालिका", "जिल्हा परिषद", "ग्रामपंचायत", "नगरसेवक", "खड्डे", "वाहतूक कोंडी", "कचरा", "पाणीपुरवठा",
              "स्थानिक", "नागरिकांना त्रास", "civic", "municipal", "corporation", "potholes"],
}
MAHARASHTRA = ["महाराष्ट्र", "मुंबई", "पुणे", "नागपूर", "नाशिक", "ठाणे", "कोल्हापूर", "संभाजीनगर", "औरंगाबाद", "सोलापूर", "पिंपरी", "चिंचवड",
               "अहिल्यानगर", "नगर", "लातूर", "नांदेड", "मराठवाडा", "विदर्भ", "कोकण", "सातारा", "सांगली", "जळगाव", "अमरावती", "रायगड",
               "maharashtra", "mumbai", "pune", "nagpur", "nashik", "thane"]
IMPACT = ["कोटी", "लाख", "हजार", "टक्के", "मृत्यू", "ठार", "बंद", "लागू", "वाढ", "दरवाढ", "कपात", "सर्वांना", "नागरिक", "शेतकऱ्यांना",
          "विद्यार्थ्यां", "प्रवाशां", "रुग्ण", "अलर्ट", "नियम", "आदेश", "निर्णय", "मुदत", "अंतिम तारीख"]
EXPLAIN = ["का ", "कसे", "कारण", "परिणाम", "पुढे काय", "आता काय", "काय बदलणार", "नियम", "प्रक्रिया", "इतिहास", "यापूर्वी", "तुलनेत",
           "वर्षांनंतर", "पहिल्यांदा", "मागणी", "वाद"]

# Hard rejections: no video at all.
LOW_VALUE = ["राशिभविष्य", "राशी भविष्य", "व्हायरल", "फोटो गॅलरी", "फोटोगॅलरी", "लग्न सोहळा",
             "horoscope", "viral", "photo gallery"]
UNVERIFIED = ["अफवा", "सूत्रांकडून", "सूत्रांनुसार", "सूत्रांच्या हवाल्याने", "म्हणे", "रंगली चर्चा", "चर्चेला उधाण", "दावा खोटा", "rumour", "rumor"]
OPINION = ["अग्रलेख", "संपादकीय", "ब्लॉग", "मत :", "भाष्य", "opinion", "editorial"]
CLICKBAIT = ["विश्वास बसणार नाही", "पाहा व्हिडिओ", "बघा व्हिडिओ", "धक्का बसेल", "जाणून घ्या सर्व काही"]

WEIGHTS = {"relevance": 0.25, "impact": 0.25, "demand": 0.20, "freshness": 0.15, "explain": 0.15}
MIN_SCORE = 0.22  # deliberately low: the hard rejections do the filtering, this only drops thin items
MIN_CHARS = 40
STOP = set("आणि या हा ही हे तर की का ते त्या ला ने चा ची चे च व वर साठी मध्ये पासून आहे होते असे करून केले केली झाली झाला दिली दिला".split())


@dataclass
class Scored:
    candidate: object
    category: str | None
    score: float = 0.0
    coverage: int = 1
    parts: dict = field(default_factory=dict)
    rejected: str = ""


def _text(candidate) -> str:
    return f"{candidate.title} {candidate.summary}".lower()


def classify(title: str, summary: str = "") -> str | None:
    """One of ``CATEGORIES`` or None (sports, entertainment, anything outside the four core categories)."""
    text = f"{title} {title} {summary}".lower()  # the headline counts double
    hits = {key: sum(text.count(word) for word in words) for key, words in KEYWORDS.items()}
    best = max(hits.values())
    if best == 0:
        return None
    return next(key for key in TIE_ORDER if hits[key] == best)


def rejection(candidate) -> str:
    """Why an item must not become a video ('' when it may continue)."""
    text = _text(candidate)
    if len(candidate.title) + len(candidate.summary) < MIN_CHARS:
        return "too little text"
    for label, words in (("low-value", LOW_VALUE), ("unverified", UNVERIFIED), ("opinion", OPINION), ("clickbait", CLICKBAIT)):
        hit = next((w for w in words if w in text), "")
        if hit:
            return f"{label} ('{hit.strip()}')"
    return ""


def tokens(title: str) -> set[str]:
    title = re.sub(r"\s+-\s+[^-]{2,40}$", "", title)  # drop the " - Publisher" tail of Google News titles
    return {t for t in re.findall(r"[ऀ-ॿa-zA-Z0-9]+", title.lower()) if len(t) >= 3 and t not in STOP}


def same_story(a: set[str], b: set[str]) -> bool:
    shared = len(a & b)
    return bool(a and b) and (shared >= 4 or shared / len(a | b) >= 0.4)


def publisher(candidate) -> str:
    tail = re.search(r"\s+-\s+([^-]{2,40})$", candidate.title)
    return (tail.group(1).strip().lower() if tail else "") or getattr(candidate, "feed", "") or "?"


def coverage_counts(candidates: list) -> list[int]:
    """For each candidate, how many DIFFERENT publishers carry the same story (itself included): the demand signal."""
    toks = [tokens(c.title) for c in candidates]
    counts = []
    for i, base in enumerate(toks):
        who = {publisher(candidates[j]) for j, other in enumerate(toks) if j == i or same_story(base, other)}
        counts.append(len(who))
    return counts


def load_audience(path: Path = AUDIENCE_FILE) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    return {"category_weights": data.get("category_weights") or {}, "topic_boosts": data.get("topic_boosts") or {},
            "explainer_requests": [t for t in data.get("explainer_requests") or [] if str(t).strip()]}


def _ratio(text: str, words: list[str], cap: int) -> float:
    return min(1.0, sum(1 for w in words if w in text) / cap)


def freshness(age_hours: float | None) -> float:
    if age_hours is None:
        return 0.5  # undated: neither fresh nor stale
    return max(0.0, 1.0 - age_hours / 18.0)


def score_one(candidate, category: str, coverage: int, audience: dict, balance: dict | None = None) -> tuple[float, dict]:
    text = _text(candidate)
    relevance = min(1.0, 0.35 + 0.5 * _ratio(text, MAHARASHTRA, 1) + 0.15 * _ratio(text, KEYWORDS[category], 3))
    impact = min(1.0, _ratio(text, IMPACT, 3) + (0.2 if re.search(r"[0-9०-९]", text) else 0.0))
    demand = min(1.0, (coverage - 1) / 3)
    fresh = freshness(getattr(candidate, "age_hours", None))
    explain = min(1.0, _ratio(text, EXPLAIN, 2) + min(0.4, len(candidate.summary) / 500))
    parts = {"relevance": relevance, "impact": impact, "demand": demand, "freshness": fresh, "explain": explain}
    total = sum(WEIGHTS[k] * v for k, v in parts.items())
    total *= float(audience["category_weights"].get(category, 1.0))
    total += min(0.3, sum(float(boost) for word, boost in audience["topic_boosts"].items() if str(word).lower() in text))
    total *= (balance or {}).get(category, 1.0)
    return round(total, 4), parts


class _QueuedRow:
    """A queued Sheet row seen as a desk candidate (title, summary, age)."""

    def __init__(self, raw: str, age_hours: float | None):
        self.title, _, self.summary = raw.partition(" - ")
        self.age_hours = age_hours


def row_priority(raw: str, age_hours: float | None, audience: dict | None = None) -> float:
    """Desk score of an already queued row (no AI call): which waiting story is the hottest for the next posting slot.
    Impact, Maharashtra relevance, figures and freshness count; the older a story gets, the lower it ranks."""
    row = _QueuedRow(raw, age_hours)
    category = classify(row.title, row.summary) or "public"
    return score_one(row, category, 1, audience or load_audience())[0]


def balance_factors(recent_titles: list[str]) -> dict:
    """A category that has not aired in the last few stories gets a small lift; one that dominated gets a small cut."""
    counts = Counter(c for c in (classify(t) for t in recent_titles) if c)
    total = sum(counts.values()) or 1
    return {key: 1.15 if counts.get(key, 0) == 0 else 0.9 if counts[key] / total > 0.5 else 1.0 for key in CATEGORIES}


def rank(candidates: list, recent_titles: list[str] | None = None, audience: dict | None = None, min_score: float = MIN_SCORE) -> list[Scored]:
    """Accepted items, best first. Rejected ones are returned by ``rejected`` for the log."""
    return [s for s in evaluate(candidates, recent_titles, audience, min_score) if not s.rejected]


def evaluate(candidates: list, recent_titles: list[str] | None = None, audience: dict | None = None, min_score: float = MIN_SCORE) -> list[Scored]:
    audience = audience or load_audience()
    balance = balance_factors(recent_titles or [])
    counts = coverage_counts(candidates)
    recent_tokens = [tokens(t) for t in recent_titles or []]
    out: list[Scored] = []
    for cand, cover in zip(candidates, counts):
        scored = Scored(cand, classify(cand.title, cand.summary), coverage=cover)
        scored.rejected = rejection(cand)
        if not scored.rejected and scored.category is None:
            scored.category = "public"  # unknown keywords are not a reason to drop real public news
        if not scored.rejected and any(same_story(tokens(cand.title), old) for old in recent_tokens):
            scored.rejected = "repeats a recently published story"
        if not scored.rejected:
            scored.score, scored.parts = score_one(cand, scored.category, cover, audience, balance)
            if scored.score < min_score:
                scored.rejected = f"low score {scored.score}"
        out.append(scored)
    # the same story from several publishers is ONE candidate: keep its best-scoring copy
    out.sort(key=lambda s: (bool(s.rejected), -s.score))
    seen: list[set[str]] = []
    for s in out:
        if s.rejected:
            continue
        t = tokens(s.candidate.title)
        if any(same_story(t, o) for o in seen):
            s.rejected = "same story as a higher-ranked item"
        else:
            seen.append(t)
    out.sort(key=lambda s: (bool(s.rejected), -s.score))
    return out


def category_label(key: str | None) -> str:
    return CATEGORIES.get(key or "", "")
