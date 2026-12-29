import fetch_news
import pipeline


class FakeQueue:
    def __init__(self):
        self.added = []

    def known_keys(self):
        return set()

    def append_pending(self, raw, url):
        self.added.append((raw, url))


import pytest


@pytest.fixture(autouse=True)
def _no_desk(monkeypatch):
    monkeypatch.setattr(pipeline, "DESK_ENABLED", False)  # these tests are about readable articles, not ranking


TITLES = ["पुण्यात मेट्रो मार्ग सुरू", "नागपूरमध्ये पाऊस कोसळला", "नाशिकला कांदा भाव वाढले", "कोल्हापूरात रस्ता अपघात झाला", "सोलापूरमध्ये शाळा बंद"]


def candidates(n):
    return [fetch_news.Candidate(TITLES[i] if i < len(TITLES) else " ".join(f"{w}{i}" for w in ("पुणे", "मेट्रो", "मार्ग", "सुरू")), "सारांश", f"https://news.google.com/rss/articles/{i}") for i in range(n)]


def test_only_stories_with_a_readable_article_are_queued(monkeypatch):
    monkeypatch.setattr(fetch_news, "iter_candidates", lambda: iter(candidates(4)))
    monkeypatch.setattr(fetch_news, "resolve_article_url", lambda link: link.replace("news.google.com/rss/articles", "pub.com/a"))
    # items 0 and 1 cannot be read, 2 and 3 can
    monkeypatch.setattr(fetch_news, "fetch_article_text", lambda url: "x" * 400 if url.endswith(("/2", "/3")) else "")
    queue = FakeQueue()
    assert pipeline.queue_new_items(queue, max_items=2) == 2
    assert [url for _raw, url in queue.added] == ["https://pub.com/a/2", "https://pub.com/a/3"]


def test_unreadable_items_are_never_queued(monkeypatch):
    monkeypatch.setattr(fetch_news, "iter_candidates", lambda: iter(candidates(3)))
    monkeypatch.setattr(fetch_news, "resolve_article_url", lambda link: link)
    monkeypatch.setattr(fetch_news, "fetch_article_text", lambda url: "")
    queue = FakeQueue()
    assert pipeline.queue_new_items(queue) == 0
    assert queue.added == []


def test_scan_stops_after_candidate_limit(monkeypatch):
    seen = []
    monkeypatch.setattr(fetch_news, "iter_candidates", lambda: iter(candidates(40)))
    monkeypatch.setattr(fetch_news, "resolve_article_url", lambda link: link)
    monkeypatch.setattr(fetch_news, "fetch_article_text", lambda url: seen.append(url) or "")
    pipeline.queue_new_items(FakeQueue())
    assert len(seen) == pipeline.MAX_CANDIDATES_TO_CHECK


def test_instagram_is_opt_in_and_credentials_stay_in_the_environment(monkeypatch):
    from pathlib import Path

    root = Path(pipeline.__file__).parent.parent
    monkeypatch.delenv("ENABLE_INSTAGRAM", raising=False)
    assert pipeline.post_reel_to_instagram({"social_caption": "x"}) == ""  # off unless ENABLE_INSTAGRAM == "true"
    workflow = (root / ".github" / "workflows" / "runner.yml").read_text(encoding="utf-8")
    assert "secrets.INSTAGRAM_ACCESS_TOKEN" in workflow
    assert "ENABLE_INSTAGRAM: ${{ vars.ENABLE_INSTAGRAM }}" in workflow  # on only when the repository variable is 'true'
    source = (root / "scripts" / "publish_instagram.py").read_text(encoding="utf-8")
    assert "EAA" not in source and 'get_env_value("INSTAGRAM_ACCESS_TOKEN")' in source


def test_tts_failure_falls_back_to_a_voiceless_story(monkeypatch, tmp_path):
    import json

    import editorial_engine
    from helpers import valid_story
    from llm_providers import LLMUnavailableError

    story = valid_story()
    story["tts_narration_script"] = " ".join(s["tts_text"] for s in story["scenes"])
    story_path = tmp_path / "story.json"
    story_path.write_text(json.dumps(story, ensure_ascii=False), encoding="utf-8")
    voice_path = tmp_path / "voiceover.wav"
    voice_path.write_bytes(b"stale")

    monkeypatch.setattr(pipeline, "STORY_PATH", story_path)
    monkeypatch.setattr(pipeline, "VOICEOVER_PATH", voice_path)
    monkeypatch.setattr(editorial_engine, "synthesize_voiceover", lambda *a, **k: (_ for _ in ()).throw(LLMUnavailableError("no tts")))

    result = pipeline.add_voice_and_timings(story)
    assert result["audio"] is False and not voice_path.exists()
    assert json.loads(story_path.read_text(encoding="utf-8"))["words"]


def test_deliver_marks_voiceless_posts(monkeypatch):
    monkeypatch.setattr(pipeline.send_telegram, "send_reel", lambda *a, **k: True)
    assert pipeline.deliver({"audio": False}, "u") == "SUCCESS (voiceless) - Telegram: OK"
    assert pipeline.deliver({"audio": True}, "u") == "SUCCESS - Telegram: OK"


def test_render_concurrency_never_exceeds_cpu_cores(monkeypatch):
    monkeypatch.setattr(pipeline.os, "cpu_count", lambda: 2)
    monkeypatch.delenv("REMOTION_CONCURRENCY", raising=False)
    assert pipeline.render_concurrency() == 2  # default: all cores
    monkeypatch.setenv("REMOTION_CONCURRENCY", "3")
    assert pipeline.render_concurrency() == 2  # the value that crashed the CI run is capped
    monkeypatch.setenv("REMOTION_CONCURRENCY", "1")
    assert pipeline.render_concurrency() == 1
    monkeypatch.setenv("REMOTION_CONCURRENCY", "abc")
    assert pipeline.render_concurrency() == 2
    monkeypatch.setattr(pipeline.os, "cpu_count", lambda: None)
    assert pipeline.render_concurrency() == 1


class RunQueue(FakeQueue):
    def __init__(self, rows):
        super().__init__()
        self.rows = rows
        self.statuses = {}

    def pending_rows(self):
        return self.rows

    def set_status(self, row, status, note=None):
        self.statuses[row] = status


def _run_with_rows(monkeypatch, produce):
    from sheet_queue import PendingRow

    queue = RunQueue([PendingRow(i, f"शीर्षक {i} - सारांश", "https://pub.com/x") for i in (1, 2, 3)])
    monkeypatch.setattr(pipeline.SheetQueue, "connect", classmethod(lambda cls: queue))
    monkeypatch.setattr(pipeline, "queue_new_items", lambda q: 0)
    monkeypatch.setattr(pipeline.time, "sleep", lambda _s: None)
    monkeypatch.setattr(pipeline, "MAX_STORIES_PER_RUN", 1)
    monkeypatch.setattr(pipeline.fetch_news, "resolve_article_url", lambda u: u)
    monkeypatch.setattr(pipeline.fetch_news, "fetch_article_text", lambda u: "x" * 400)
    monkeypatch.setattr(pipeline, "produce_reel", lambda *a, **k: produce(*a))
    monkeypatch.setattr(pipeline, "deliver", lambda story, url: "SUCCESS - Telegram: OK")
    monkeypatch.setattr(queue, "write_story", lambda *a, **k: None, raising=False)
    return pipeline.run_scheduled(), queue


def test_a_failing_story_counts_toward_the_run_limit(monkeypatch):
    def boom(*a):
        raise RuntimeError("Remotion render failed")

    code, queue = _run_with_rows(monkeypatch, boom)
    assert queue.statuses.get(1) == "ERROR"
    assert 2 not in queue.statuses and 3 not in queue.statuses  # the other rows were not touched or spent
    assert code == 1  # the workflow run shows as failed


def test_successful_story_exits_cleanly(monkeypatch):
    code, queue = _run_with_rows(monkeypatch, lambda *a: {"audio": True})
    assert queue.statuses.get(1) == "DONE" and 2 not in queue.statuses
    assert code == 0


def test_every_queued_story_is_processed_until_the_limit_and_the_time_budget(monkeypatch):
    done = []

    def ok(*a):
        done.append(a[0])
        return {"audio": True}

    monkeypatch.setattr(pipeline, "MAX_STORIES_PER_RUN", 3)
    from sheet_queue import PendingRow

    queue = RunQueue([PendingRow(i, f"शीर्षक {i} - सारांश", "https://pub.com/x") for i in (1, 2, 3, 4)])
    monkeypatch.setattr(pipeline.SheetQueue, "connect", classmethod(lambda cls: queue))
    monkeypatch.setattr(pipeline, "queue_new_items", lambda q: 0)
    monkeypatch.setattr(pipeline.time, "sleep", lambda _s: None)
    monkeypatch.setattr(pipeline.fetch_news, "resolve_article_url", lambda u: u)
    monkeypatch.setattr(pipeline.fetch_news, "fetch_article_text", lambda u: "x" * 400)
    monkeypatch.setattr(pipeline, "produce_reel", lambda *a, **k: ok(*a))
    monkeypatch.setattr(pipeline, "deliver", lambda story, url: "SUCCESS - Telegram: OK")
    monkeypatch.setattr(queue, "write_story", lambda *a, **k: None, raising=False)
    assert pipeline.run_scheduled() == 0
    assert len(done) == 3  # the limit stops the fourth

    done.clear()
    monkeypatch.setattr(pipeline, "RUN_BUDGET_SECONDS", -1)  # budget already used after the first story
    pipeline.run_scheduled()
    assert len(done) == 1


def test_stale_entries_are_detected():
    import calendar
    import time

    now = 1_800_000_000
    fresh = {"published_parsed": time.gmtime(now - 3600)}
    old = {"published_parsed": time.gmtime(now - 18 * 86400)}
    assert not fetch_news.is_stale(fresh, now=now, max_hours=36)
    assert fetch_news.is_stale(old, now=now, max_hours=36)
    assert not fetch_news.is_stale({}, now=now, max_hours=36)  # undated entries pass


def test_a_duplicate_event_is_rejected_before_anything_is_produced(monkeypatch):
    import dedup

    def duplicate(title, summary, url, history):
        if title.endswith("1"):
            raise dedup.DuplicateEvent("Same event as published story 1")

    monkeypatch.setattr(pipeline.dedup, "check", duplicate)
    monkeypatch.setattr(pipeline.dedup, "recent_history", lambda queue: [])
    made = []
    code, queue = _run_with_rows(monkeypatch, lambda *a: made.append(a) or {"audio": True})
    assert len(made) == 1 and queue.statuses.get(1) == "REJECTED"
    assert queue.statuses.get(2) == "DONE"  # a rejected duplicate does not use up the run
    assert code == 0


def test_a_sheet_error_in_the_duplicate_guard_does_not_stop_production(monkeypatch):
    monkeypatch.setattr(pipeline.dedup, "recent_history", lambda queue: (_ for _ in ()).throw(RuntimeError("503")))
    code, queue = _run_with_rows(monkeypatch, lambda *a: {"audio": True})
    assert queue.statuses.get(1) == "DONE" and code == 0


def test_old_queued_rows_are_rejected_as_stale_and_do_not_use_the_run(monkeypatch):
    from datetime import datetime, timedelta
    from sheet_queue import IST, PendingRow

    fmt = "%d-%m-%Y %I:%M:%S %p"
    old = (datetime.now(IST) - timedelta(hours=60)).strftime(fmt)
    fresh = (datetime.now(IST) - timedelta(hours=2)).strftime(fmt)
    queue = RunQueue([PendingRow(1, "जुनी - सारांश", "https://pub.com/a", old), PendingRow(2, "ताजी - सारांश", "https://pub.com/b", fresh)])
    monkeypatch.setattr(pipeline.SheetQueue, "connect", classmethod(lambda cls: queue))
    monkeypatch.setattr(pipeline, "queue_new_items", lambda q: 0)
    monkeypatch.setattr(pipeline.time, "sleep", lambda _s: None)
    monkeypatch.setattr(pipeline, "MAX_STORIES_PER_RUN", 1)
    monkeypatch.setattr(pipeline.fetch_news, "resolve_article_url", lambda u: u)
    monkeypatch.setattr(pipeline.fetch_news, "fetch_article_text", lambda u: "x" * 400)
    monkeypatch.setattr(pipeline, "produce_reel", lambda *a, **k: {"audio": True})
    monkeypatch.setattr(pipeline, "deliver", lambda story, url: "SUCCESS")
    monkeypatch.setattr(pipeline.editorial_desk if hasattr(pipeline, "editorial_desk") else __import__("editorial_desk"), "row_priority", lambda raw, age, aud=None: 0.0)  # keep sheet order
    monkeypatch.setattr(queue, "write_story", lambda *a, **k: None, raising=False)
    assert pipeline.run_scheduled() == 0
    assert queue.statuses[1] == "REJECTED"  # stale, never aired
    assert queue.statuses[2] == "DONE"  # the fresh one still got the single slot


def test_age_hours_of_reads_the_sheet_timestamp():
    from datetime import datetime, timedelta
    from sheet_queue import IST, age_hours_of

    stamp = (datetime.now(IST) - timedelta(hours=5)).strftime("%d-%m-%Y %I:%M:%S %p")
    assert 4.9 < age_hours_of(stamp) < 5.1
    assert age_hours_of("") is None and age_hours_of("garbage") is None
def test_purge_old_rows_deletes_only_rows_older_than_seven_days():
    from datetime import datetime, timedelta
    from sheet_queue import IST, SheetQueue

    fmt = "%d-%m-%Y %I:%M:%S %p"
    now = datetime.now(IST)

    def row(hours):
        r = [""] * 16
        r[11] = (now - timedelta(hours=hours)).strftime(fmt) if hours is not None else ""
        return r

    rows = [["h"] * 16, row(400), row(300), row(5), row(None), row(200)]

    class Sheet:
        deleted = []

        def get_all_values(self):
            return rows

        def delete_rows(self, a, b):
            self.deleted.append((a, b))

    q = SheetQueue.__new__(SheetQueue)
    q.sheet = Sheet()
    assert q.purge_old_rows(7, now) == 3
    assert q.sheet.deleted == [(6, 6), (2, 3)]  # bottom block first; fresh and undated rows stay


def test_dedup_blocks_a_reworded_repeat_without_any_model_call():
    import dedup

    history = [("पुण्यात १ जानेवारीपासून टॅक्सी कॅब प्रवास महागणार", "https://a.com/1")]
    with pytest.raises(dedup.DuplicateEvent):
        dedup.check("पुण्यात टॅक्सी आणि कॅब प्रवास १ जानेवारीपासून महागणार", "", "https://b.com/2", history)
    assert not dedup.similar("नागपूरमध्ये पाऊस कोसळला", "कोल्हापूरात रस्ता अपघात झाला")


def test_a_story_already_waiting_in_the_queue_is_not_queued_again(monkeypatch):
    queue = FakeQueue()
    queue.pending_rows = lambda: [type("R", (), {"raw_input": "पुण्यात मेट्रो मार्ग सुरू - सारांश"})()]
    cands = [fetch_news.Candidate("पुण्यात मेट्रो मार्ग सुरू झाला", "सारांश", "https://news.google.com/rss/articles/9"), *candidates(2)[1:]]
    monkeypatch.setattr(fetch_news, "iter_candidates", lambda: iter(cands))
    monkeypatch.setattr(fetch_news, "resolve_article_url", lambda link: link.replace("news.google.com/rss/articles", "pub.com/a"))
    monkeypatch.setattr(fetch_news, "fetch_article_text", lambda url: "x" * 400)
    pipeline.queue_new_items(queue)
    assert all("मेट्रो" not in raw for raw, _ in queue.added)
    assert queue.added  # the other story still got in
