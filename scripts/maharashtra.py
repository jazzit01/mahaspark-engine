"""Is a story from (or about) Maharashtra? Deterministic, no AI call.

Marathi news rarely says "महाराष्ट्र": a road accident is in "नाशिकजवळ", a murder in "पुण्यात", a scheme of "राज्य सरकार".
Words are therefore matched as STEMS (``पुण्य`` also catches पुण्यात, पुण्याचा) over every district, the big towns and
talukas, the region names, state bodies and the state's leaders and parties. A story with no place at all in a Maharashtra
feed is more likely local than not, so it is neutral; only a clear other-state or foreign marker pushes it down.
Used by ``bulletin.lead_score`` (title and thumbnail story)."""

from __future__ import annotations

# 36 districts and their Marathi inflection stems, big cities and towns, regions
PLACES = [
    "महाराष्ट्र", "मुंब", "ठाण", "पालघर", "रायगड", "रत्नागिरी", "सिंधुदुर्ग", "पुणे", "पुण्य", "सातारा", "साताऱ्", "सांगली", "कोल्हापूर",
    "सोलापूर", "नाशिक", "अहिल्यानगर", "अहमदनगर", "धुळे", "नंदुरबार", "जळगाव", "संभाजीनगर", "औरंगाबाद", "जालना", "बीड", "लातूर",
    "धाराशिव", "उस्मानाबाद", "नांदेड", "परभणी", "हिंगोली", "अमरावती", "अकोला", "वाशिम", "वाशीम", "बुलढाणा", "बुलडाणा", "यवतमाळ",
    "नागपूर", "वर्धा", "भंडारा", "गोंदिया", "चंद्रपूर", "गडचिरोली",
    "पिंपरी", "चिंचवड", "कल्याण", "डोंबिवली", "भिवंडी", "वसई", "विरार", "मीरा भाईंदर", "उल्हासनगर", "अंबरनाथ", "बदलापूर", "पनवेल",
    "खारघर", "मालेगाव", "इचलकरंजी", "पंढरपूर", "शिर्डी", "लोणावळा", "खंडाळा", "महाबळेश्वर", "बारामती", "कराड", "तळेगाव", "हिंजवडी",
    "मावळ", "शिरूर", "जुन्नर", "इंदापूर", "अलिबाग", "चिपळूण", "महाड", "अकलूज", "सिन्नर", "इगतपुरी", "त्र्यंबक", "अचलपूर", "भुसावळ",
    "अंबाजोगाई", "उदगीर", "तुळजापूर", "माळशिरस", "मंगळवेढा", "कोकण", "विदर्भ", "मराठवाडा", "खान्देश", "खानदेश", "सह्याद्री", "ताडोबा",
    "सिंहगड", "रायगड", "समृद्धी महामार्ग", "मुंबई-पुणे", "जेजुरी", "आळंदी", "देहू", "वारी", "लालबाग", "दादर", "बांद्रा", "वांद्रे", "अंधेरी",
    "बोरीवली", "घाटकोपर", "कुर्ला", "मानखुर्द", "धारावी", "हडपसर", "कोथरूड", "स्वारगेट", "शिवाजीनगर", "येरवडा", "कात्रज", "वाघोली",
]
# state bodies, services, leaders and parties
STATE_TERMS = [
    "मंत्रालय", "विधानसभा", "विधान परिषद", "विधानभवन", "मंत्रिमंडळ", "राज्य सरकार", "राज्यातील", "राज्यभरात", "राज्य परिवहन", "एसटी", "लालपरी",
    "बेस्ट", "महापालिका", "नगरपालिका", "नगरपरिषद", "जिल्हा परिषद", "ग्रामपंचायत", "जिल्हाधिकारी", "तहसील", "म्हाडा", "सिडको", "एमएसआरडीसी",
    "महावितरण", "पीएमआरडीए", "बीएमसी", "पीएमपी", "मेट्रो", "लाडकी बहीण", "मराठा आरक्षण", "ओबीसी आरक्षण", "मराठी", "मनसे", "शिवसेना", "राष्ट्रवादी",
    "महायुती", "महाविकास आघाडी", "फडणवीस", "शिंदे", "अजित पवार", "शरद पवार", "ठाकरे", "पटोले", "बावनकुळे", "मुंबई पोलीस", "पुणे पोलीस",
]
# clear other-state / foreign / national markers (only count when no Maharashtra word is present)
OTHER = [
    "दिल्ली", "उत्तर प्रदेश", "बिहार", "गुजरात", "पंजाब", "कर्नाटक", "तमिळनाडू", "केरळ", "बंगाल", "राजस्थान", "मध्य प्रदेश", "हरियाणा",
    "काश्मीर", "ओडिशा", "आसाम", "तेलंगणा", "आंध्र", "हैदराबाद", "बेंगळुरू", "बंगळुरू", "कोलकाता", "चेन्नई", "लखनौ", "जयपूर", "अहमदाबाद", "गोव्य",
    "अमेरिक", "चीन", "रशिय", "युक्रेन", "इस्रायल", "गाझा", "पाकिस्तान", "बांगलादेश", "इराण", "ब्रिटन", "युरोप", "ट्रम्प", "संसद", "लोकसभा",
    "राज्यसभा", "केंद्र सरकार", "सर्वोच्च न्यायालय", "रिझर्व्ह बँक", "सेन्सेक्स", "निफ्टी",
]
# everyday local-incident words: a small extra push, never a place on their own
LOCAL_WORDS = [
    "अपघात", "खून", "हत्या", "पोलीस", "अटक", "रस्ता", "आगी", "पाणी", "वीज", "शेतकरी", "शाळा", "रुग्णालय", "पूर", "पाऊस", "दरड",
    "बलात्कार", "चोरी", "दरोडा", "फसवणूक", "आंदोलन", "मोर्चा", "निवडणूक", "वाहतूक", "कोंडी", "धरण", "टँकर", "विद्यार्थी",
]


def has_place(text: str) -> bool:
    low = text.lower()
    return any(p in low for p in PLACES) or any(t in low for t in STATE_TERMS)


def has_other(text: str) -> bool:
    low = text.lower()
    return any(o in low for o in OTHER)


def local_words(text: str) -> int:
    low = text.lower()
    return sum(1 for w in LOCAL_WORDS if w in low)


def maharashtra_score(headline: str, context: str = "", category: str = "") -> float:
    """0..~0.8. A named place or state body counts most (more in the headline); no place and no other-state marker is neutral
    (these feeds are Maharashtra's), a clear other-state/foreign marker without any Maharashtra word counts against."""
    whole = f"{headline} {context} {category}"
    score = 0.0
    if has_place(whole):
        score += 0.45 + (0.1 if has_place(headline) else 0.0)
    elif has_other(whole):
        score -= 0.25
    else:
        score += 0.25
    score += min(0.15, 0.05 * local_words(whole))
    return round(score, 4)
