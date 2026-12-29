from datetime import datetime, timedelta

import pytest

import pipeline
import schedule as sch
from sheet_queue import PendingRow

IST = sch.IST


def at(h, m=0, day=20):
    return datetime(2026, 12, day, h, m, tzinfo=IST)


def test_there_are_exactly_ten_fixed_slots():
    assert sch.SLOTS == ("07:30", "09:00", "11:00", "13:00", "15:30", "17:30", "19:00", "20:00", "21:00", "22:00")


def test_a_slot_opens_45_minutes_before_and_closes_40_minutes_after():
    assert sch.pick_slot(at(6, 20), lambda k: False) is None
    assert sch.pick_slot(at(6, 50), lambda k: False).strftime("%H:%M") == "07:30"
    assert sch.pick_slot(at(8, 20), lambda k: False).strftime("%H:%M") == "09:00"  # 07:30 closed at 08:10
    assert sch.pick_slot(at(5, 0), lambda k: False) is None


def test_a_taken_slot_is_not_used_twice():
    taken = {"2026-12-20 07:30"}
    assert sch.pick_slot(at(7, 40), lambda k: k in taken) is None  # 09:00 opens at 08:15
    assert sch.pick_slot(at(8, 20), lambda k: k in taken).strftime("%H:%M") == "09:00"


def test_late_night_slot_is_reached_from_the_evening_run():
    assert sch.pick_slot(at(21, 20), lambda k: False).strftime("%H:%M") == "21:00"
    assert sch.pick_slot(at(21, 20), lambda k: k.endswith("21:00")).strftime("%H:%M") == "22:00"


def test_wait_until_holds_the_video_until_the_slot_time():
    slept = []
    slot = at(9, 0)
    waited = sch.wait_until(slot, sleep=slept.append, now_fn=lambda: at(8, 40))
    assert waited == slept[0] == 20 * 60
    assert sch.wait_until(slot, sleep=slept.append, now_fn=lambda: at(9, 5)) == 0  # late: publish at once


def test_force_or_switch_turns_the_slots_off(monkeypatch):
    monkeypatch.delenv("SLOT_SCHEDULE", raising=False)
    monkeypatch.delenv("SLOT_FORCE", raising=False)
    assert sch.enabled()
    monkeypatch.setenv("SLOT_FORCE", "true")
    assert not sch.enabled()
    monkeypatch.delenv("SLOT_FORCE")
    monkeypatch.setenv("SLOT_SCHEDULE", "0")
    assert not sch.enabled()


class Q:
    def __init__(self):
        self.statuses, self.notes, self.taken = {}, {}, set()

    def purge_old_rows(self, days):
        return 0

    def last_theme(self):
        return None

    def slot_taken(self, key):
        return key in self.taken

    def pending_rows(self):
        return [PendingRow(2, "वेगळी बातमी पुणे मेट्रो - सारांश", "https://pub.com/x"), PendingRow(3, "दुसरी बातमी नागपूर पाऊस - सारांश", "https://pub.com/y")]

    def set_status(self, row, status, note=None):
        self.statuses[row] = status
        self.notes[row] = note

    def write_story(self, *a, **k):
        pass


def _setup(monkeypatch, now):
    queue = Q()
    monkeypatch.setenv("SLOT_SCHEDULE", "1")
    monkeypatch.setattr(pipeline.SheetQueue, "connect", classmethod(lambda cls: queue))
    monkeypatch.setattr(pipeline, "queue_new_items", lambda q: 0)
    monkeypatch.setattr(pipeline.time, "sleep", lambda _s: None)
    monkeypatch.setattr(pipeline.fetch_news, "resolve_article_url", lambda u: u)
    monkeypatch.setattr(pipeline.fetch_news, "fetch_article_text", lambda u: "x" * 400)
    monkeypatch.setattr(pipeline.dedup, "recent_history", lambda q: [])
    monkeypatch.setattr(pipeline, "produce_reel", lambda *a, **k: {"audio": True})
    monkeypatch.setattr(pipeline, "deliver", lambda story, url: "SUCCESS")
    monkeypatch.setattr(pipeline, "upload_reel_to_youtube", lambda q, s: "")
    monkeypatch.setattr(pipeline, "post_reel_to_instagram", lambda s: "")
    monkeypatch.setattr(pipeline, "post_reel_to_facebook", lambda s: "")
    monkeypatch.setattr(pipeline, "datetime", type("D", (), {"now": staticmethod(lambda tz=None: now)}))
    return queue


def test_no_open_slot_publishes_nothing(monkeypatch):
    queue = _setup(monkeypatch, at(12, 10))
    assert pipeline.run_scheduled() == 0
    assert queue.statuses == {}


def test_an_open_slot_publishes_exactly_one_reel_at_the_slot_time(monkeypatch):
    queue = _setup(monkeypatch, at(8, 30))
    waits = []
    monkeypatch.setattr(pipeline.schedule, "wait_until", lambda slot: waits.append(slot.strftime("%H:%M")))
    assert pipeline.run_scheduled() == 0
    assert list(queue.statuses.values()) == ["DONE"] and len(queue.statuses) == 1  # one reel per slot: the other row is untouched
    assert waits == ["09:00"]
    assert "Slot: 2026-12-20 09:00" in next(iter(queue.notes.values()))


def test_hottest_waiting_story_takes_the_slot_and_the_other_stays_pending(monkeypatch):
    queue = _setup(monkeypatch, at(8, 30))
    queue.pending_rows = lambda: [
        PendingRow(2, "नगरपालिकेची सभा झाली - साधी बातमी", "https://pub.com/x", ""),
        PendingRow(3, "पुण्यात भीषण अपघात, ५ जणांचा मृत्यू, पोलिसांनी गुन्हा दाखल केला - बातमी", "https://pub.com/y", ""),
    ]
    monkeypatch.setattr(pipeline.schedule, "wait_until", lambda slot: None)
    pipeline.run_scheduled()
    assert queue.statuses == {3: "DONE"}  # the hot one went first; row 2 is untouched (PENDING), not rejected


def test_bulletin_is_held_until_its_exact_time(monkeypatch):
    monkeypatch.setenv("SLOT_SCHEDULE", "1")
    slept = []
    assert sch.hold_for_times(now=at(16, 40), sleep=slept.append) == 20 * 60 and slept == [1200]
    assert sch.hold_for_times(now=at(17, 5), sleep=slept.append) == 0  # late: upload at once
    assert sch.hold_for_times(now=at(12, 0), sleep=slept.append) == 0  # not near a bulletin time
    monkeypatch.setenv("SLOT_FORCE", "true")
    assert sch.hold_for_times(now=at(16, 40), sleep=slept.append) == 0  # manual run
