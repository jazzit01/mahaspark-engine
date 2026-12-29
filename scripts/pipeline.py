"""End-to-end MahaSpark pipeline (one story per run).

RSS fetch -> Sheet queue -> prime-time 5W1H + phonetic TTS script -> Gemini voiceover ->
faster-whisper alignment -> Remotion render -> Telegram.

Scheduled use (GitHub Actions):   python scripts/pipeline.py
Local one-off, no Sheet needed:   python scripts/pipeline.py --text "<article text>" --url <url> --skip-telegram
"""

from __future__ import annotations

import argparse
import json
import re
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import align_timings
import dedup
import editorial_engine
import fetch_news
import media_fetch
import poster_frame
import schedule
import send_telegram
import publish_facebook
import publish_instagram
import youtube_upload
from config import COMPOSITION_ID, OUT_DIR, SHORT_COMPOSITION_ID, REEL_PATH, REMOTION_DIR, STORY_PATH, VOICEOVER_PATH
from llm_providers import ContentRejected, LLMUnavailableError
from sheet_queue import age_hours_of, DONE, ERROR, PENDING, PROCESSING, REJECTED, SheetQueue

MAX_NEW_ITEMS_PER_RUN = 2
MIN_CONTEXT_CHARS = 80  # title + RSS summary needed when the article page cannot be read
MAX_CANDIDATES_TO_CHECK = 15  # feed items inspected per run while looking for readable articles
MAX_STORIES_PER_RUN = int(os.getenv("MAX_STORIES_PER_RUN", "2") or "2")  # matches the 2 items queued per run
RUN_BUDGET_SECONDS = int(os.getenv("RUN_BUDGET_SECONDS", "1800") or "1800")  # no new story is started after this


DESK_ENABLED = os.getenv("EDITORIAL_DESK", "1") != "0"  # RSS = discovery: rank by the editorial desk before queueing


def desk_candidates(queue: SheetQueue, candidates: list, known: set[str]) -> list:
    """Candidates the editorial desk accepts, best first (four core categories, demand, impact, freshness, explanatory
    potential). Rejections are logged. A desk failure falls back to the plain feed order."""
    import editorial_desk

    try:
        try:
            recent = [title for title, _url in dedup.recent_history(queue)]
        except Exception as exc:  # noqa: BLE001 - history is a nicety for the desk
            print(f"ℹ️ Desk could not read recent stories ({str(exc)[:80]}).")
            recent = []
        scored = editorial_desk.evaluate(candidates, recent)
    except Exception as exc:  # noqa: BLE001
        print(f"⚠️ Editorial desk skipped: {type(exc).__name__}: {str(exc)[:120]}")
        return candidates
    accepted = []
    for item in scored:
        if item.rejected:
            print(f"🗞️ Desk rejected ({item.rejected}): {item.candidate.title[:60]}")
        elif item.candidate.raw_input.lower() in known or item.candidate.title.lower() in known:
            continue
        else:
            print(f"🗞️ Desk: {editorial_desk.category_label(item.category)} | score {item.score} | {item.coverage} publisher(s) | {item.candidate.title[:60]}")
            accepted.append(item.candidate)
    return accepted


def queue_new_items(queue: SheetQueue, max_items: int = MAX_NEW_ITEMS_PER_RUN) -> int:
    known = queue.known_keys()
    added = checked = 0
    queued_titles: list[str] = []  # already waiting in the queue, plus those added in this run: never queue the same event twice
    try:
        queued_titles = [row.raw_input.partition(" - ")[0] for row in queue.pending_rows()]
    except Exception:  # noqa: BLE001 - a nicety on top of the processing-time guard
        pass
    print("🔍 Scanning RSS feeds for Maharashtra and national updates...")
    found = list(fetch_news.iter_candidates())
    if DESK_ENABLED:
        found = desk_candidates(queue, found, known)
    for candidate in found:
        if added >= max_items or checked >= MAX_CANDIDATES_TO_CHECK:
            break
        raw = candidate.raw_input
        if raw.lower() in known or candidate.title.lower() in known:
            continue
        twin = dedup.similar_to_any(candidate.title, queued_titles)
        if twin:
            print(f"♻️ Skipped, same story is already queued: {candidate.title[:60]}")
            continue
        checked += 1
        url = fetch_news.resolve_article_url(candidate.link)
        if url and url.lower() in known:
            continue
        # A story can be written from the headline and RSS summary alone, so an unreadable publisher page is
        # no longer a reason to skip it. Only items with almost no text at all are left out.
        if not fetch_news.fetch_article_text(url) and len(candidate.title) + len(candidate.summary) < MIN_CONTEXT_CHARS:
            print(f"⏭️ Skipped, too little text to write from: {candidate.title[:70]}")
            continue
        queue.append_pending(raw, url)
        known.update({raw.lower(), candidate.title.lower(), url.lower()})
        queued_titles.append(candidate.title)
        added += 1
        print(f"📥 Queued: {candidate.title}")
    print(f"✅ Ingestion complete: {added} new item(s) queued.")
    return added


def render_concurrency() -> int:
    """Remotion refuses a concurrency above the CPU core count (GitHub runners have only 2 cores)."""
    cores = max(1, os.cpu_count() or 1)
    try:
        wanted = int(os.getenv("REMOTION_CONCURRENCY", "") or cores)
    except ValueError:
        wanted = cores
    return max(1, min(wanted, cores))


def render_reel(output=REEL_PATH, crf: int = 18, composition: str = COMPOSITION_ID) -> None:
    """Render the Remotion composition with the studio chosen by story.json's visual_theme."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [
        "npx",
        "remotion",
        "render",
        "src/index.ts",
        composition,
        str(output),
        "--props=public/story.json",
        "--codec=h264",
        f"--crf={crf}",
        f"--concurrency={render_concurrency()}",
    ]
    print("🎬 Rendering reel with Remotion...")
    result = subprocess.run(cmd, cwd=REMOTION_DIR)
    if result.returncode != 0 or not os.path.exists(output):
        raise RuntimeError(f"Remotion render failed with exit code {result.returncode}")


def add_voice_and_timings(story: dict) -> dict:
    """Voiceover + word timings. If no TTS model works, fall back to a voiceless story (never lose the post)."""
    try:
        editorial_engine.synthesize_voiceover(story["tts_narration_script"], VOICEOVER_PATH)
        return align_timings.main(STORY_PATH, VOICEOVER_PATH)
    except LLMUnavailableError as exc:
        print(f"🔇 Voiceover unavailable, rendering a voiceless reel instead: {str(exc)[:300]}")
        VOICEOVER_PATH.unlink(missing_ok=True)
        return align_timings.main_voiceless(STORY_PATH)


def reel_visuals_enabled() -> bool:
    """Reels use the animated studios only (photos did not match the news well). ``REEL_VISUALS=1`` turns the
    per-scene Commons/Pexels visuals back on; the news bulletin has its own photo step and is not affected."""
    return os.getenv("REEL_VISUALS", "").strip().lower() in ("1", "true", "yes", "on")


def add_visuals(story: dict) -> dict:
    """Per-scene stock footage / public-figure photo. Any failure just leaves the studio backgrounds."""
    if not reel_visuals_enabled():
        return story
    try:
        return media_fetch.attach_media(story)
    except Exception as exc:  # noqa: BLE001
        print(f"ℹ️ Visuals skipped: {type(exc).__name__}: {str(exc)[:120]}")
        return story


def is_short(story: dict) -> bool:
    """True for the 9:16 Short that thin stories become."""
    return story.get("format") == "portrait"


def reel_crf(story: dict) -> int:
    """Footage is busier than the studios; a slightly higher CRF keeps the file under Telegram's 50 MB limit."""
    return 21 if media_fetch.has_media(story) else 18


def research_news(title: str, summary: str, article: str) -> str:
    """Append a Google Search-grounded fact sheet (other publishers' reports of the same event) when the source text is
    shorter than NEWS_RESEARCH_BELOW characters, so more stories carry enough verified facts for a 16:9 video.
    `NEWS_RESEARCH=0` turns it off. Any failure returns the text unchanged."""
    if os.environ.get("NEWS_RESEARCH", "1") == "0":
        return article
    try:
        below = int(os.environ.get("NEWS_RESEARCH_BELOW") or 4500)
        if len(title) + len(summary) + len(article) >= below:
            return article
        import research

        notes = research.news_dossier(title, summary, article)
    except Exception as exc:  # noqa: BLE001 - research is a bonus, never a reason to fail the story
        print(f"ℹ️ News research skipped: {type(exc).__name__}: {str(exc)[:120]}")
        return article
    return f"{article}\n\n{notes}"[: fetch_news.MAX_COMBINED_CHARS] if notes else article


def long_allowed_today(queue) -> bool:
    """At most LONG_MAX_PER_DAY (default 5) 16:9 videos a day; the rest are written as 9:16 Shorts, because Facebook
    Reels only take vertical video. A Sheet error allows long."""
    try:
        limit = int(os.environ.get("LONG_MAX_PER_DAY") or 5)
        today = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d")
        return queue.long_videos_today(today) < limit
    except Exception as exc:  # noqa: BLE001
        print(f"⚠️ Long-video count skipped: {str(exc)[:100]}")
        return True


def produce_reel(title: str, summary: str, article_text: str, source_url: str, allow_long: bool = True) -> dict:
    """Script -> voiceover -> alignment -> render. Returns the final story dict."""
    story = editorial_engine.write_story(title, summary, article_text, source_url, allow_long=allow_long)
    editorial_engine.save_story(story)
    print(f"📝 Script ready ({story.get('format')}, {story['visual_theme']}, {story['audio_mood']}): {story['scenes'][0]['headline']}")

    story = add_voice_and_timings(story)
    story = add_visuals(story)
    render_reel(crf=reel_crf(story), composition=SHORT_COMPOSITION_ID if is_short(story) else COMPOSITION_ID)
    poster_frame.add_poster_frame(REEL_PATH, crf=reel_crf(story))  # frame 0 shows the story, not an empty frame
    return story


def deliver(story: dict, source_url: str) -> str:
    """Send to Telegram. Returns the status text for the Sheet."""
    telegram_ok = send_telegram.send_reel(REEL_PATH, story, source_url)
    voice = " (voiceless)" if story.get("audio") is False else ""
    return f"SUCCESS{voice} - Telegram: {'OK' if telegram_ok else 'FAIL'}"


def post_reel_to_instagram(story: dict) -> str:
    """Best-effort Instagram Reel (16:9 videos and 9:16 Shorts). Returns a Sheet note fragment; never fails the story."""
    if not publish_instagram.instagram_enabled():
        return ""
    try:
        post_id = publish_instagram.post_reel_to_instagram(str(REEL_PATH), publish_instagram.build_caption(story))
        return f" - Instagram: OK {post_id}"
    except Exception as exc:  # noqa: BLE001 - the reel is already delivered to Telegram
        print(f"⚠️ Instagram Reel failed: {type(exc).__name__}: {str(exc)[:200]}")
        return f" - Instagram: FAIL {str(exc)[:80]}"


def post_reel_to_facebook(story: dict) -> str:
    """Best-effort Facebook Page Reel (9:16 Shorts only: Facebook Reels must be vertical and 3-90 s). Returns a Sheet note fragment."""
    if not publish_facebook.facebook_enabled():
        return ""
    reason = publish_facebook.reel_skip_reason(story)
    if reason:
        print(f"ℹ️ Facebook Reel skipped: {reason}.")
        return ""
    try:
        video_id = publish_facebook.post_reel_to_facebook(str(REEL_PATH), publish_instagram.build_caption(story, "facebook"))
        return f" - Facebook: OK {video_id}"
    except Exception as exc:  # noqa: BLE001 - the video is already delivered to Telegram
        print(f"⚠️ Facebook Reel failed: {type(exc).__name__}: {str(exc)[:200]}")
        return f" - Facebook: FAIL {str(exc)[:80]}"


REEL_THUMB_JSON = REMOTION_DIR / "public" / "reel_thumb.json"
REEL_THUMB_PATH = OUT_DIR / "reel_thumb.jpg"


THUMB_TAGS = {  # the red strip of the thumbnail: the kind of story, never a generic "fresh news"
    "crime": "गुन्हे वृत्त", "weather": "हवामान", "sports": "क्रीडा", "business": "अर्थकारण", "health": "आरोग्य",
    "politics": "राजकारण", "government": "शासन निर्णय", "world": "जगभर", "agri": "शेती",
}


def reel_thumbnail_props(story: dict) -> dict:
    """The thumbnail line (the model's short `thumb_text`, else the hook headline), a red tag for the kind of story, the
    key figure and one context line under the headline."""
    from bulletin import highlight_for  # lazy: only needed when a thumbnail is made

    scenes = story.get("scenes") or [{}]
    figure = ""
    for scene in scenes:
        figure = highlight_for({"headline": scene.get("headline", ""), "context": scene.get("description", "")})
        if figure:
            break
    if story.get("visual_theme") == "BreakingNewsStudio":
        tag = "ब्रेकिंग"
    else:
        tag = THUMB_TAGS.get(str(story.get("story_type") or ""), "ताजी बातमी")
    from editorial_engine import dedupe_repeats
    from thumbnails import short_text

    text = story.get("thumb_text") or short_text(dedupe_repeats(scenes[0].get("headline", "")), max_words=8, max_chars=56)
    sub = scenes[1].get("description", "") if len(scenes) > 1 else ""
    # say a number once: if the headline already carries the figure (or the context line repeats a number of the
    # headline), the big gold figure / small context line is left out instead of showing "२५%" twice
    nums = lambda t: set(re.findall(r"[0-9०-९][0-9०-९,.]*", str(t or "")))  # noqa: E731
    if figure and (nums(text) or nums(figure) & nums(text)):
        figure = ""  # the headline already has a number: a second, different number only competes with it
    if sub and nums(sub) & (nums(text) | nums(figure)):
        sub = ""
    from thumbnails import anchor_for, motif_for

    # the picture is chosen from everything the story says (title, thumbnail line, scene headlines), the headline first
    about = " ".join([str(text), str(story.get("social_title", "")), *[str(sc.get("headline", "")) for sc in scenes]])
    return {"headline": text, "tag": tag, "figure": figure, "photo": None, "sub": sub, "motif": motif_for(about, str(story.get("story_type") or "")),
            "anchor": anchor_for(str(story.get("audio_mood") or ""), str(story.get("story_type") or ""), about)}


def render_reel_thumbnail(story: dict) -> Path | None:
    """Thumbnail variants for the video (thumbnails.py); returns the one to upload, or None. Failure never stops the story."""
    try:
        import thumbnails

        props = reel_thumbnail_props(story)
        made = thumbnails.render_variants("reel", props["headline"], props["tag"], props["figure"], None, story.get("bg_hue", 0), name="reel", sub=props["sub"], motif=props["motif"], anchor=props["anchor"])
        return made[0] if made else None
    except Exception as exc:  # noqa: BLE001
        print(f"⚠️ Reel thumbnail render failed: {exc}")
        return None


def upload_reel_to_youtube(queue, story: dict) -> str:
    """Best-effort YouTube upload of a 16:9 single-story video, within the daily limit (Shorts only if YOUTUBE_UPLOAD_SHORTS=1). Returns a Sheet note fragment."""
    short = is_short(story)
    if not youtube_upload.reel_uploads_enabled():
        return " - YouTube: skipped (reel uploads are switched off)"
    if short and not youtube_upload.shorts_uploads_enabled():
        print("⏭️ YouTube: Shorts are switched off (YOUTUBE_UPLOAD_SHORTS=0).")
        return " - YouTube: skipped (Shorts are switched off)"
    try:
        youtube_upload.credentials()
    except youtube_upload.YouTubeUnavailable:
        return ""
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    day = now.strftime("%Y-%m-%d")
    try:
        long_done, short_done = queue.youtube_uploads_today(day)
        if not youtube_upload.allowed_upload(long_done, short_done, short):
            why = "kept free for 16:9 videos" if short and long_done + short_done < youtube_upload.daily_upload_limit() else "daily limit reached"
            print(f"⏭️ YouTube: {why} ({long_done} long + {short_done} Shorts today).")
            return f" - YouTube: skipped ({why}; {long_done} long + {short_done} Shorts today)"
        playlist_id = None
        if not short and youtube_upload.playlists_enabled():  # long videos join the playlist of their week
            playlist_id = youtube_upload.ensure_week_playlist(now.date())
        url = youtube_upload.upload_video(
            REEL_PATH,
            story.get("social_title") or story["scenes"][0]["headline"],
            youtube_upload.build_reel_description(story, short=short, playlist_url=youtube_upload.playlist_url(playlist_id) if playlist_id else ""),
            list(story.get("seo_keywords") or []) + ["MahaSpark", "मराठी बातम्या"] + (["Shorts"] if short else []),
        )
        print(f"▶️ Uploaded to YouTube{' (Short)' if short else ''}: {url}")
        thumb = None if short else render_reel_thumbnail(story)  # the 16:9 thumbnail does not fit a Short
        if thumb:
            try:
                youtube_upload.set_thumbnail(url, thumb)
            except Exception as exc:  # noqa: BLE001
                print(f"⚠️ Thumbnail upload failed: {exc}")
        if playlist_id and youtube_upload.add_to_playlist(playlist_id, url):
            print("📚 Added to the weekly playlist.")
        return f" - YouTube: OK {day} {url}" + (" [Short]" if short else "")
    except Exception as exc:  # noqa: BLE001 - the reel is already delivered; never fail the story over YouTube
        print(f"⚠️ YouTube upload failed: {type(exc).__name__}: {str(exc)[:160]}")
        return f" - YouTube: FAIL {str(exc)[:80]}"


def run_scheduled() -> int:
    queue = SheetQueue.connect()
    try:
        days = float(os.environ.get("SHEET_KEEP_DAYS") or 7)
        removed = queue.purge_old_rows(days)
        if removed:
            print(f"🧹 Deleted {removed} sheet rows older than {days:g} days.")
    except Exception as exc:  # noqa: BLE001 - housekeeping must never stop the news
        print(f"⚠️ Sheet cleanup skipped: {exc}")
    try:
        queue_new_items(queue)
    except Exception as exc:  # noqa: BLE001
        print(f"⚠️ Ingestion error: {exc}")

    try:
        editorial_engine.set_avoid_theme(queue.last_theme())
    except Exception as exc:  # noqa: BLE001 - variety is a nicety, never a blocker
        print(f"ℹ️ Could not read the previous studio: {exc}")

    slot = None
    if schedule.enabled():
        try:
            slot = schedule.pick_slot(datetime.now(ZoneInfo("Asia/Kolkata")), queue.slot_taken)
        except Exception as exc:  # noqa: BLE001 - if the Sheet cannot say, do not publish blind and double-post
            print(f"⚠️ Could not check the posting slots: {exc}")
            return 1
        if slot is None:
            print("🕒 No posting slot is open now (slots: " + ", ".join(schedule.SLOTS) + " IST). The queue is filled; nothing is published.")
            return 0
        print(f"🕒 Posting slot {slot.strftime('%H:%M')} IST: one reel will be published at that time.")

    print("\n⚙️ Scanning the sheet for PENDING items...")
    processed = published = 0  # processed counts every story attempted, so failures also respect the limit
    started = time.monotonic()
    waiting = queue.pending_rows()
    try:  # the hottest waiting story first (stable: equal scores keep the oldest first); the rest wait for the next slot
        import editorial_desk

        audience = editorial_desk.load_audience()
        waiting = sorted(waiting, key=lambda r: -editorial_desk.row_priority(r.raw_input, age_hours_of(r.created_at), audience))
    except Exception as exc:  # noqa: BLE001 - ordering is a nicety, never a reason to stop
        print(f"⚠️ Could not rank the waiting stories: {exc}")
    for row in waiting:
        if processed >= MAX_STORIES_PER_RUN:
            break
        if processed and time.monotonic() - started > RUN_BUDGET_SECONDS:
            print("⏱️ Run time budget used; the remaining stories stay PENDING for the next run.")
            break
        age = age_hours_of(row.created_at)
        if age is not None and age > fetch_news.max_news_age_hours():
            # Queued long ago (AI outage, run cap): by now it is old news. Never air it; it does not use up the run.
            print(f"🕰️ Row {row.index} is {age:.0f} h old; skipped as stale news.")
            queue.set_status(row.index, REJECTED, f"Stale: queued {age:.0f} h ago")
            continue
        print(f"\n⚡ Processing row {row.index}: {row.raw_input[:70]}...")
        queue.set_status(row.index, PROCESSING, f"Slot: {schedule.slot_key(slot)}" if slot else None)
        title, _, summary = row.raw_input.partition(" - ")

        try:
            # Older rows may still hold an unresolved Google News link, so resolve it again here.
            source_url = fetch_news.resolve_article_url(row.source_url)
            article = fetch_news.fetch_article_text(source_url)
            if not article:
                print("ℹ️ No full article text available; using the RSS title and summary only.")
            try:
                dedup.check(title, summary, source_url, dedup.recent_history(queue))
            except ContentRejected:
                raise  # an already published event: skip it before any script, voice or render is made
            except LLMUnavailableError:
                raise
            except Exception as exc:  # noqa: BLE001 - the guard must never stop production on a Sheet hiccup
                print(f"⚠️ Duplicate check skipped: {type(exc).__name__}: {str(exc)[:160]}")
            article = fetch_news.enrich_thin_source(title, summary, article, source_url)
            article = research_news(title, summary, article)
            source_chars = len(title) + len(summary) + len(article)
            story = produce_reel(title, summary, article, source_url, allow_long=long_allowed_today(queue))
            print(f"📏 Source {source_chars} characters (need {fetch_news.THIN_SOURCE_CHARS} for a 16:9 video) -> {story.get('format')}")
            story["source_chars"] = source_chars
            try:
                import editorial_desk

                story["desk_category"] = editorial_desk.category_label(editorial_desk.classify(title, summary))
            except Exception:  # noqa: BLE001 - a label only
                pass
            queue.write_story(row.index, story)
            if slot:
                schedule.wait_until(slot)  # the finished video goes out exactly at the slot time
            status_note = f"[{'16:9' if story.get('format') != 'portrait' else 'Short'} src {story.get('source_chars', 0)}] " + deliver(story, source_url) + upload_reel_to_youtube(queue, story) + post_reel_to_instagram(story) + post_reel_to_facebook(story)
            queue.set_status(row.index, DONE, status_note + (f" - Slot: {schedule.slot_key(slot)}" if slot else ""))
            print(f"✅ Row {row.index} completed.")
            processed += 1
            published += 1
            if slot:
                break  # one reel per slot

        except ContentRejected as exc:
            print(f"🚫 Row {row.index} rejected: {exc}")
            queue.set_status(row.index, REJECTED, f"Rejected: {str(exc)[:240]}")

        except LLMUnavailableError as exc:
            # The story is fine; no AI provider could be used. Requeue it (ERROR is never retried).
            print(f"⏸️ Row {row.index} returned to PENDING: {exc}")
            queue.set_status(row.index, PENDING, f"AI unavailable, will retry next run: {str(exc)[:220]}")
            print("❌ No AI provider could be used in this run. Check the API keys and model names above.")
            return 1

        except Exception as exc:  # noqa: BLE001
            message = f"{type(exc).__name__}: {str(exc)[:250]}"
            print(f"❌ Error on row {row.index}: {message}")
            queue.set_status(row.index, ERROR, message)
            processed += 1

        time.sleep(2)

    if published == 0:
        print("ℹ️ Nothing was published in this run.")
        if processed > 0:
            return 1  # a story was attempted and failed: make the workflow run show as failed
    return 0


def run_adhoc(text: str, url: str, skip_telegram: bool, skip_render: bool) -> int:
    """Local one-off run from pasted text; does not touch the Google Sheet."""
    title, _, rest = text.strip().partition("\n")
    story = editorial_engine.write_story(title, "", rest or title, url)
    editorial_engine.save_story(story)
    story = add_voice_and_timings(story)
    story = add_visuals(story)
    if skip_render:
        print(f"✅ Script, voiceover and timings are ready in {STORY_PATH.parent}")
        return 0
    render_reel(crf=reel_crf(story))
    poster_frame.add_poster_frame(REEL_PATH, crf=reel_crf(story))
    if skip_telegram:
        print(f"✅ Reel rendered: {REEL_PATH}")
        return 0
    deliver(story, url)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="MahaSpark prime-time reel pipeline")
    parser.add_argument("--text", help="Run once on this article text (first line = title); skips the Sheet.")
    parser.add_argument("--url", default="", help="Source URL for --text runs.")
    parser.add_argument("--skip-render", action="store_true", help="Stop after script, voiceover and timings.")
    parser.add_argument("--skip-telegram", action="store_true", help="Render but do not send.")
    args = parser.parse_args()

    if not args.skip_render and shutil.which("npx") is None:
        print("⚠️ npx not found; the Remotion render step will fail.")

    try:
        if args.text:
            return run_adhoc(args.text, args.url, args.skip_telegram, args.skip_render)
        return run_scheduled()
    except ContentRejected as exc:
        print(f"🚫 Story rejected: {exc}")
        return 2
    except LLMUnavailableError as exc:
        print(f"❌ AI unavailable: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
