import editorial_desk as desk
import fetch_news


def test_feeds_cover_every_region_and_are_valid_urls():
    feeds = fetch_news.DEFAULT_RSS_FEEDS
    assert len(feeds) >= 15 and all(f.isascii() and f.startswith("https://") for f in feeds)  # Marathi queries are percent-encoded
    joined = " ".join(feeds)
    for q in ("%E0%A4%AE%E0%A5%81%E0%A4%82%E0%A4%AC%E0%A4%88", "%E0%A4%AA%E0%A5%81%E0%A4%A3%E0%A5%87", "%E0%A4%A8%E0%A4%BE%E0%A4%97%E0%A4%AA%E0%A5%82%E0%A4%B0"):  # मुंबई, पुणे, नागपूर
        assert q in joined
    assert fetch_news.gnews_search("पुणे").endswith("&hl=mr&gl=IN&ceid=IN:mr") and "when%3A12h" in fetch_news.gnews_search("पुणे")


def test_new_categories_for_clashes_central_government_and_civic_news():
    assert desk.classify("कोल्हापुरात दोन गटांत हाणामारी, परिसरात तणाव") == "incident"
    assert desk.classify("केंद्र सरकारचा मोठा निर्णय, पंतप्रधानांची घोषणा") == "government"
    assert desk.classify("पुणे महापालिकेकडून खड्डे बुजवण्याची मोहीम") == "local"
    assert desk.classify("पोलिसांनी आरोपीला अटक केली") == "crime"  # older kinds still win ties
    assert desk.category_label("incident") and desk.category_label("local")
