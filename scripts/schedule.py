"""Fixed daily posting slots for reels and Shorts (owner decision, Dec 2026): 10 reels a day, always at these IST times.

A run is started a little BEFORE a slot (``SLOT_LEAD_MINUTES``, default 45) so the script, voice and render are ready,
then ``wait_until`` holds the finished video until the slot time and only then is it delivered. A run that starts
late may still take a slot up to ``SLOT_GRACE_MINUTES`` (default 40) after its time; after that the slot is skipped.
A slot is taken once, whichever trigger (GitHub cron, cron-job.org, a retry) reaches it first: the Sheet note of the
reel carries ``Slot: <date> <HH:MM>``.

``SLOT_SCHEDULE=0`` or a manual run with ``force`` switches the slots off (any run publishes at once).
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
SLOTS = ("07:30", "09:00", "11:00", "13:00", "15:30", "17:30", "19:00", "20:00", "21:00", "22:00")
MAX_WAIT_MINUTES = 70  # never hold a finished video longer than this


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, "") or default)
    except ValueError:
        return default


def enabled() -> bool:
    off = os.getenv("SLOT_SCHEDULE", "1").strip().lower() in ("0", "false", "no", "off")
    force = os.getenv("SLOT_FORCE", "").strip().lower() in ("1", "true", "yes")
    return not off and not force


def slot_times(day: datetime) -> list[datetime]:
    """The slots of ``day`` (IST) as aware datetimes."""
    out = []
    for text in SLOTS:
        hour, minute = (int(x) for x in text.split(":"))
        out.append(day.astimezone(IST).replace(hour=hour, minute=minute, second=0, microsecond=0))
    return out


def slot_key(slot: datetime) -> str:
    return slot.astimezone(IST).strftime("%Y-%m-%d %H:%M")


def pick_slot(now: datetime, taken) -> datetime | None:
    """The earliest slot that is open now (from ``lead`` minutes before to ``grace`` minutes after its time) and not
    yet taken; ``taken(key) -> bool``. None when no slot is open."""
    lead = timedelta(minutes=_int_env("SLOT_LEAD_MINUTES", 45))
    grace = timedelta(minutes=_int_env("SLOT_GRACE_MINUTES", 40))
    now = now.astimezone(IST)
    for day in (now - timedelta(days=1), now, now + timedelta(days=1)):
        for slot in slot_times(day):
            if slot - lead <= now <= slot + grace and not taken(slot_key(slot)):
                return slot
    return None


def seconds_until(slot: datetime, now: datetime | None = None) -> float:
    return max(0.0, (slot - (now or datetime.now(IST))).total_seconds())


def wait_until(slot: datetime, sleep=time.sleep, now_fn=lambda: datetime.now(IST)) -> float:
    """Hold until the slot time (at most ``MAX_WAIT_MINUTES``). Returns the seconds waited."""
    wait = min(seconds_until(slot, now_fn()), MAX_WAIT_MINUTES * 60)
    if wait > 0:
        print(f"⏰ Video ready; holding {wait / 60:.0f} min until the {slot.strftime('%H:%M')} slot.")
        sleep(wait)
    return wait


BULLETIN_TIMES = ("05:00", "17:00")  # the two news bulletins: the main YouTube videos, always on time


def hold_for_times(times=BULLETIN_TIMES, now: datetime | None = None, sleep=time.sleep) -> float:
    """Hold a finished long video until the NEXT fixed time in ``times`` when that time is at most ``MAX_WAIT_MINUTES`` away
    (the run was started a little early on purpose). A late run, a manual ``force`` run or ``SLOT_SCHEDULE=0`` publishes at once."""
    if not enabled():
        return 0.0
    now = (now or datetime.now(IST)).astimezone(IST)
    for day in (now, now + timedelta(days=1)):
        for text in times:
            hour, minute = (int(x) for x in text.split(":"))
            at = day.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if now <= at and (at - now) <= timedelta(minutes=MAX_WAIT_MINUTES):
                wait = (at - now).total_seconds()
                print(f"⏰ Video ready; holding {wait / 60:.0f} min until {text} IST.")
                sleep(wait)
                return wait
    return 0.0
