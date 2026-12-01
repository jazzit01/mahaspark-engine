import explainer
import trending_topics as tt


import pytest


@pytest.fixture(autouse=True)
def _trending_on(monkeypatch):
    monkeypatch.setenv("EXPLAINER_TRENDING", "1")


class Entry(dict):
    pass


def feed(titles, traffic=""):
    return [Entry(title=t, ht_approx_traffic=traffic) for t in titles]


def test_traffic_parsing():
    assert tt.traffic("200K+") == 200000 and tt.traffic("2M+") == 2000000 and tt.traffic("500+") == 500 and tt.traffic("") == 0


def test_discovery_ranks_by_publishers_and_drops_rumours_and_savarkar():
    feeds = {
        "trends.google": feed(["भारत ऑस्ट्रेलिया मालिका सामना"], "500K+"),
        "NATION": feed(["अर्थसंकल्प अधिवेशन सुरू होणार - Lokmat", "अर्थसंकल्प अधिवेशन सुरू होणार - Sakal", "सूत्रांकडून मिळालेली माहिती मंत्री बदलणार"]),
        "WORLD": feed(["सावरकर यांच्याबद्दल नवा वाद"]),
    }
    read = lambda url: next((v for k, v in feeds.items() if k in url), [])  # noqa: E731
    topics = tt.discover(read=read)
    names = [t["topic"] for t in topics]
    assert "भारत ऑस्ट्रेलिया मालिका सामना" in names
    assert sum(n.startswith("अर्थसंकल्प") for n in names) == 1  # two publishers = one topic
    assert not any("सूत्रांकडून" in n or "सावरकर" in n for n in names)
    assert topics[0]["score"] >= topics[-1]["score"]


def test_a_failing_feed_is_skipped():
    def read(url):
        if "trends" in url:
            raise RuntimeError("down")
        return feed(["मुंबईत नवीन मेट्रो मार्ग सुरू होणार आहे"])

    assert tt.discover(read=read)


def test_trending_prompt_is_not_the_evergreen_one():
    assert "trending or upcoming" in explainer.TRENDING_INSTRUCTION and "timeless" not in explainer.TRENDING_INSTRUCTION
    assert "NEVER stated as fact" in explainer.TRENDING_INSTRUCTION


def test_trending_needs_two_readable_reports(monkeypatch):
    monkeypatch.setattr(tt, "discover", lambda: [tt.Topic(topic="विषय", kind="india", traffic=0, coverage=2, score=2)])
    monkeypatch.setattr(explainer.drafts, "topic_reports", lambda topic, urls, limit: [("a.com", "https://a.com/1", "x" * 1500)])
    monkeypatch.setattr(explainer, "write_explainer", lambda *a, **k: (_ for _ in ()).throw(AssertionError("written")))
    assert explainer.trending_story(set(), True) is None


def test_trending_story_is_written_from_reports(monkeypatch):
    monkeypatch.setattr(tt, "discover", lambda: [tt.Topic(topic="विषय", kind="india", traffic=0, coverage=2, score=2)])
    monkeypatch.setattr(explainer.drafts, "topic_reports", lambda topic, urls, limit: [("a.com", "https://a.com/1", "x" * 1500), ("b.com", "https://b.com/2", "y" * 1500)])
    seen = {}
    monkeypatch.setattr(explainer, "write_explainer", lambda *a, **k: seen.update(k) or {"source": {}, "fact_notes": []})
    ex, urls = explainer.trending_story(set(), True)
    assert seen["trending"] is True and urls == ["https://a.com/1", "https://b.com/2"] and ex["source"]["url"] == "https://a.com/1"


def test_viewer_requests_come_before_trending(monkeypatch):
    monkeypatch.setattr("editorial_desk.load_audience", lambda *a: {"category_weights": {}, "topic_boosts": {}, "explainer_requests": ["शिवनेरी"]})
    monkeypatch.setattr(tt, "discover", lambda: (_ for _ in ()).throw(AssertionError("discovered")))
    assert explainer.trending_story(set(), True) is None
