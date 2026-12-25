"""Upload a finished video to YouTube with the Data API (resumable upload, plain ``requests``).

Credentials come from the environment only: ``YOUTUBE_CLIENT_ID``, ``YOUTUBE_CLIENT_SECRET`` and
``YOUTUBE_REFRESH_TOKEN`` (an OAuth refresh token with the ``youtube`` scope; ``youtube.upload`` alone still uploads but cannot make playlists). ``YOUTUBE_PRIVACY`` is
``private`` (default), ``unlisted`` or ``public``. API projects that Google has not audited can only upload private
videos; the video is still uploaded and can be made public by hand in YouTube Studio.
"""

from __future__ import annotations

import time
from pathlib import Path

import requests

from config import get_env_value

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
PLAYLISTS_URL = "https://www.googleapis.com/youtube/v3/playlists"
PLAYLIST_ITEMS_URL = "https://www.googleapis.com/youtube/v3/playlistItems"
CHUNK_BYTES = 8 * 1024 * 1024
MAX_TITLE, MAX_DESCRIPTION, MAX_TAGS_CHARS = 100, 5000, 450
PRIVACY_VALUES = ("private", "unlisted", "public")
AI_NOTE = "ℹ️ बातमी विश्वसनीय स्रोतांच्या माहितीवर आधारित आहे; निवेदनाचा आवाज AI ने तयार केला आहे."
MIN_LONG_PER_DAY = 2  # uploads a day that only 16:9 videos may use
DAILY_REEL_UPLOADS = 6  # a default API project has 10,000 quota units a day and an upload costs 1,600, so 6 uploads fit (9,600)


def synthetic_flag() -> bool:
    """YOUTUBE_SYNTHETIC_FLAG=1 also ticks YouTube's "altered or synthetic content" box (off by default: the anchor
    voice is a generic AI voice, not a real person's). The AI voice is always disclosed in the description."""
    return (get_env_value("YOUTUBE_SYNTHETIC_FLAG", "") or "").strip().lower() in ("1", "true", "yes", "on")


def reel_uploads_enabled() -> bool:
    return (get_env_value("YOUTUBE_UPLOAD_REELS", "1") or "1").strip().lower() not in ("0", "false", "no", "off")


def _flag(name: str, default: str) -> bool:
    return (get_env_value(name, default) or default).strip().lower() not in ("0", "false", "no", "off")


def shorts_uploads_enabled() -> bool:
    """9:16 Shorts upload as FILLERS of the daily budget (see allowed_upload). YOUTUBE_UPLOAD_SHORTS=0 turns them off."""
    return _flag("YOUTUBE_UPLOAD_SHORTS", "1")


def bulletin_uploads_enabled() -> bool:
    """The long news bulletins are NOT uploaded to YouTube (generic roundups got ~25 impressions each; the daily
    uploads go to single-story videos). The video and its title/description still go to Telegram.
    YOUTUBE_UPLOAD_BULLETINS=1 turns the bulletin upload back on (it then uses 1,600 of the daily quota units)."""
    return _flag("YOUTUBE_UPLOAD_BULLETINS", "0")


def daily_upload_limit() -> int:
    """Single-story (16:9) uploads per day. YOUTUBE_DAILY_UPLOADS overrides (keep 6 or fewer on the default quota)."""
    try:
        return max(0, int(float(get_env_value("YOUTUBE_DAILY_UPLOADS", "") or DAILY_REEL_UPLOADS)))
    except ValueError:
        return DAILY_REEL_UPLOADS


def min_long_reserved() -> int:
    """Daily uploads kept free for 16:9 videos: Shorts can never use them. YOUTUBE_MIN_LONG overrides (default 2)."""
    try:
        return max(0, int(float(get_env_value("YOUTUBE_MIN_LONG", "") or MIN_LONG_PER_DAY)))
    except ValueError:
        return MIN_LONG_PER_DAY


def allowed_upload(long_done: int, short_done: int, short: bool, limit: int | None = None) -> bool:
    """The daily YouTube budget (6 uploads) is shared by 16:9 videos and Shorts. A 16:9 video may take any free upload.
    A Short may take one only while at least `min_long_reserved()` uploads stay free for 16:9 videos, so a day full of
    Shorts can never push the long videos out. 4 long + 2 Shorts = 6 fits; 6 Shorts never do."""
    limit = daily_upload_limit() if limit is None else limit
    total = long_done + short_done
    if total >= limit:
        return False
    if not short:
        return True
    owed_to_long = max(0, min_long_reserved() - long_done)  # long uploads still guaranteed to the 16:9 videos today
    return total + owed_to_long < limit


def build_reel_description(story: dict, short: bool = False, playlist_url: str = "") -> str:
    five = story.get("five_w_one_h") or {}
    import promo

    import captions

    lines = [captions.build(story, "youtube", hashtags=False), ""]  # headline, summary, question, share/follow, the book
    if playlist_url:
        lines += ["▶️ या आठवड्यातील सर्व बातम्या:", playlist_url, ""]  # keeps a viewer on the channel (the weekly playlist)
    if five.get("what"):
        lines += ["📰 मुख्य मुद्दा", f"• {five['what']}", ""]
    credits = story.get("media_credits") or []
    if credits:
        lines += ["🖼️ चित्रे: प्रातिनिधिक; घटनेचे थेट चित्र असेलच असे नाही.", *credits, ""]
    if promo.enabled():
        lines += [promo.DISCLAIMER, ""]  # the book is an ideas guide, not an income promise
    lines += [AI_NOTE, "▶️ @MahaSparkOfficial", "", str(story.get("hashtags", ""))]
    text = "\n".join(lines).strip()
    if short and "#shorts" not in text.lower():
        text += "\n#Shorts"  # a 9:16 video under 3 minutes is a Short; the tag makes it explicit
    return text


class YouTubeUnavailable(RuntimeError):
    """The credentials are not configured (upload is skipped, not a failure)."""


def credentials() -> tuple[str, str, str]:
    # a pasted secret often carries a trailing newline, spaces or quotes; any of them makes Google answer invalid_grant
    values = [get_env_value(k).strip().strip("\"'").strip() for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")]
    if not all(values):
        raise YouTubeUnavailable("YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET / YOUTUBE_REFRESH_TOKEN are not all set.")
    return values[0], values[1], values[2]


def privacy_status() -> str:
    value = (get_env_value("YOUTUBE_PRIVACY", "private") or "private").strip().lower()
    return value if value in PRIVACY_VALUES else "private"


def clean_tags(tags: list[str], limit: int = MAX_TAGS_CHARS) -> list[str]:
    """Unique tags whose combined length stays under YouTube's 500 character cap."""
    out, seen, total = [], set(), 0
    for tag in tags:
        tag = " ".join(str(tag).replace("#", "").replace('"', "").split())
        if not tag or tag.lower() in seen:
            continue
        cost = len(tag) + (2 if " " in tag else 0) + 1
        if total + cost > limit:
            break
        seen.add(tag.lower())
        out.append(tag)
        total += cost
    return out


def build_metadata(title: str, description: str, tags: list[str], privacy: str | None = None) -> dict:
    return {
        "snippet": {
            "title": " ".join(title.split())[:MAX_TITLE],
            "description": description[:MAX_DESCRIPTION].replace("<", "‹").replace(">", "›"),
            "tags": clean_tags(tags),
            "categoryId": "25",  # News & Politics
            "defaultLanguage": "mr",
            "defaultAudioLanguage": "mr",
        },
        "status": {
            "privacyStatus": privacy or privacy_status(),
            "selfDeclaredMadeForKids": False,
            "embeddable": True,
            **({"containsSyntheticMedia": True} if synthetic_flag() else {}),
        },
    }


def access_token(client_id: str, client_secret: str, refresh_token: str) -> str:
    resp = requests.post(
        TOKEN_URL,
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    try:
        body = resp.json()
    except ValueError:
        body = {}
    if resp.status_code != 200 or "access_token" not in body:
        raise RuntimeError(refresh_error_message(resp.status_code, body, resp.text))
    return body["access_token"]


def refresh_error_message(status: int, body: dict, raw: str = "") -> str:
    """The Google error plus, for the usual causes, what to do about it."""
    code = str(body.get("error", ""))
    text = f"YouTube token refresh failed: HTTP {status} {code} {body.get('error_description', raw[:120])}".strip()
    hints = {
        "invalid_grant": " Causes: (1) the Google Auth consent screen is still in 'Testing' (refresh tokens then die after 7 days): "
                         "set it to 'In production' and create a NEW refresh token; (2) the refresh token was created with a "
                         "different client ID/secret than the ones saved in the secrets; (3) the token was revoked or has stray "
                         "spaces/quotes; (4) the Google account changed its password.",
        "invalid_client": " The YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET secrets do not match any OAuth client (copy them again).",
        "unauthorized_client": " The OAuth client may not be allowed to use this scope; create a 'Desktop app' client.",
    }
    return text + hints.get(code, "")


def upload_video(video_path: Path, title: str, description: str, tags: list[str], max_retries: int = 4) -> str:
    """Upload ``video_path`` and return the watch URL. Raises YouTubeUnavailable without credentials."""
    client_id, client_secret, refresh = credentials()
    video_path = Path(video_path)
    size = video_path.stat().st_size
    token = access_token(client_id, client_secret, refresh)
    headers = {"Authorization": f"Bearer {token}"}

    init = requests.post(
        UPLOAD_URL,
        params={"uploadType": "resumable", "part": "snippet,status"},
        headers={**headers, "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
        json=build_metadata(title, description, tags),
        timeout=60,
    )
    if init.status_code != 200 or not init.headers.get("Location"):
        raise RuntimeError(f"YouTube upload could not start: HTTP {init.status_code} {init.text[:300]}")
    session_url = init.headers["Location"]

    offset, failures = 0, 0
    with open(video_path, "rb") as handle:
        while True:
            handle.seek(offset)
            chunk = handle.read(CHUNK_BYTES)
            end = offset + len(chunk) - 1
            try:
                resp = requests.put(
                    session_url,
                    data=chunk,
                    headers={**headers, "Content-Length": str(len(chunk)), "Content-Range": f"bytes {offset}-{end}/{size}"},
                    timeout=300,
                )
            except requests.RequestException as exc:
                failures += 1
                if failures > max_retries:
                    raise RuntimeError(f"YouTube upload failed: {exc}") from exc
                time.sleep(2 * failures)
                continue
            if resp.status_code in (200, 201):
                video_id = resp.json().get("id")
                if not video_id:
                    raise RuntimeError("YouTube accepted the upload but returned no video id.")
                return f"https://www.youtube.com/watch?v={video_id}"
            if resp.status_code == 308:  # chunk stored, send the next one
                failures = 0
                sent = resp.headers.get("Range", "")
                offset = int(sent.split("-")[-1]) + 1 if "-" in sent else offset + len(chunk)
                continue
            failures += 1
            if resp.status_code < 500 or failures > max_retries:
                raise RuntimeError(f"YouTube upload failed: HTTP {resp.status_code} {resp.text[:300]}")
            time.sleep(2 * failures)


def set_thumbnail(video_url: str, image_path: Path) -> bool:
    """Best effort: attach a custom thumbnail (needs a verified channel). Returns True when YouTube accepted it."""
    image_path = Path(image_path)
    video_id = video_url.rsplit("v=", 1)[-1]
    if not image_path.exists() or image_path.stat().st_size > 2 * 1024 * 1024 or not video_id:
        return False
    client_id, client_secret, refresh = credentials()
    token = access_token(client_id, client_secret, refresh)
    resp = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/thumbnails/set",
        params={"videoId": video_id, "uploadType": "media"},
        headers={"Authorization": f"Bearer {token}", "Content-Type": "image/jpeg"},
        data=image_path.read_bytes(),
        timeout=60,
    )
    if resp.status_code != 200:
        print(f"⚠️ Thumbnail not set: HTTP {resp.status_code} {resp.text[:160]}")
    return resp.status_code == 200


# ----- weekly playlists (keep viewers on the channel) ---------------------------------------------------------------

PLAYLIST_SCOPE_HINT = (
    "The YouTube token has no playlist permission. Run scripts/get_youtube_token.py again (it now asks for "
    "'Manage your YouTube account') and save the new YOUTUBE_REFRESH_TOKEN secret."
)
MARATHI_MONTHS = ["जानेवारी", "फेब्रुवारी", "मार्च", "एप्रिल", "मे", "जून", "जुलै", "ऑगस्ट", "सप्टेंबर", "ऑक्टोबर", "नोव्हेंबर", "डिसेंबर"]
_PLAYLIST_CACHE: dict[str, str] = {}


def playlists_enabled() -> bool:
    """Every 16:9 video joins the playlist of its week (Monday to Sunday). YOUTUBE_PLAYLISTS=0 turns it off."""
    return _flag("YOUTUBE_PLAYLISTS", "1")


def week_title(day) -> str:
    """Playlist title of the week (Monday-Sunday) that contains ``day``, Devanagari digits: आठवड्याच्या बातम्या · २२ ते २८ डिसेंबर."""
    import datetime

    monday = day - datetime.timedelta(days=day.weekday())
    sunday = monday + datetime.timedelta(days=6)
    digits = str.maketrans("0123456789", "०१२३४५६७८९")
    first, last = str(monday.day).translate(digits), str(sunday.day).translate(digits)
    if monday.month == sunday.month:
        span = f"{first} ते {last} {MARATHI_MONTHS[sunday.month - 1]}"
    else:
        span = f"{first} {MARATHI_MONTHS[monday.month - 1]} ते {last} {MARATHI_MONTHS[sunday.month - 1]}"
    return f"आठवड्याच्या बातम्या · {span}"


def playlist_url(playlist_id: str) -> str:
    return f"https://www.youtube.com/playlist?list={playlist_id}"


def _api_error(resp) -> str:
    text = resp.text[:200]
    if resp.status_code == 403 and ("insufficientPermissions" in resp.text or "ACCESS_TOKEN_SCOPE_INSUFFICIENT" in resp.text):
        return PLAYLIST_SCOPE_HINT
    return f"HTTP {resp.status_code} {text}"


def ensure_week_playlist(day) -> str | None:
    """Id of the playlist for ``day``'s week: found by its title, else created (public unless videos are private).
    Best effort: returns None (never raises) when the token lacks the permission or YouTube refuses."""
    title = week_title(day)
    if title in _PLAYLIST_CACHE:
        return _PLAYLIST_CACHE[title]
    try:
        client_id, client_secret, refresh = credentials()
        headers = {"Authorization": f"Bearer {access_token(client_id, client_secret, refresh)}"}
        page = None
        for _ in range(5):  # 50 playlists a page, 1 quota unit each
            params = {"part": "snippet", "mine": "true", "maxResults": 50, **({"pageToken": page} if page else {})}
            resp = requests.get(PLAYLISTS_URL, params=params, headers=headers, timeout=30)
            if resp.status_code != 200:
                print(f"⚠️ YouTube playlists could not be read: {_api_error(resp)}")
                return None
            body = resp.json()
            for item in body.get("items", []):
                if item.get("snippet", {}).get("title") == title:
                    _PLAYLIST_CACHE[title] = item["id"]
                    return item["id"]
            page = body.get("nextPageToken")
            if not page:
                break
        privacy = "private" if privacy_status() == "private" else "public"
        made = requests.post(
            PLAYLISTS_URL, params={"part": "snippet,status"}, headers=headers, timeout=30,
            json={"snippet": {"title": title, "description": "MahaSpark: या आठवड्यातील मराठी बातम्या एका जागी. @MahaSparkOfficial", "defaultLanguage": "mr"},
                  "status": {"privacyStatus": privacy}},
        )
        if made.status_code != 200 or not made.json().get("id"):
            print(f"⚠️ YouTube playlist not created: {_api_error(made)}")
            return None
        _PLAYLIST_CACHE[title] = made.json()["id"]
        print(f"📚 Created the weekly playlist: {title}")
        return _PLAYLIST_CACHE[title]
    except Exception as exc:  # noqa: BLE001 - a playlist is a nicety, never a reason to lose the video
        print(f"⚠️ Weekly playlist skipped: {type(exc).__name__}: {str(exc)[:160]}")
        return None


def add_to_playlist(playlist_id: str, video_url: str) -> bool:
    """Best effort: put the video into the playlist. True when YouTube accepted it."""
    video_id = video_url.rsplit("v=", 1)[-1]
    try:
        client_id, client_secret, refresh = credentials()
        token = access_token(client_id, client_secret, refresh)
        resp = requests.post(
            PLAYLIST_ITEMS_URL, params={"part": "snippet"}, headers={"Authorization": f"Bearer {token}"}, timeout=30,
            json={"snippet": {"playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": video_id}}},
        )
    except Exception as exc:  # noqa: BLE001
        print(f"⚠️ Playlist add failed: {type(exc).__name__}: {str(exc)[:160]}")
        return False
    if resp.status_code != 200:
        print(f"⚠️ Video not added to the playlist: {_api_error(resp)}")
    return resp.status_code == 200
