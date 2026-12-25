

def test_short_description_is_tagged_and_shorts_can_be_switched_off(monkeypatch):
    import youtube_upload as yt

    story = {"social_caption": "बातमी.", "hashtags": "#MahaSpark"}
    assert "#Shorts" not in yt.build_reel_description(story)
    assert yt.build_reel_description(story, short=True).endswith("#Shorts")
    monkeypatch.delenv("YOUTUBE_UPLOAD_SHORTS", raising=False)
    assert yt.shorts_uploads_enabled()  # Shorts fill the daily budget by default
    monkeypatch.setenv("YOUTUBE_UPLOAD_SHORTS", "0")
    assert not yt.shorts_uploads_enabled()


def test_short_uploads_skip_the_thumbnail_and_can_be_switched_off(monkeypatch, tmp_path):
    import pipeline
    import youtube_upload as yt

    calls = {}
    monkeypatch.setattr(yt, "credentials", lambda: ("a", "b", "c"))
    monkeypatch.setattr(yt, "upload_video", lambda path, title, desc, tags: calls.update(desc=desc, tags=tags) or "https://youtu.be/x")
    monkeypatch.setattr(pipeline, "render_reel_thumbnail", lambda story: (_ for _ in ()).throw(AssertionError("no thumbnail for a Short")))

    class Q:
        def youtube_uploads_today(self, day):
            return (0, 0)

    class Hour:
        hour = 13

        def strftime(self, fmt):
            return "2026-11-25"

    class DT:
        @staticmethod
        def now(tz):
            return Hour()

    monkeypatch.setattr(pipeline, "datetime", DT)
    short = {"format": "portrait", "social_title": "शीर्षक", "social_caption": "x", "hashtags": "#MahaSpark", "scenes": [{"headline": "h"}]}
    note = pipeline.upload_reel_to_youtube(Q(), short)
    assert "YouTube: OK 2026-11-25" in note and note.endswith("[Short]") and "#Shorts" in calls["desc"] and "Shorts" in calls["tags"]
    monkeypatch.setenv("YOUTUBE_UPLOAD_SHORTS", "0")
    assert "skipped (Shorts are switched off" in pipeline.upload_reel_to_youtube(Q(), short)


def test_daily_budget_is_shared_and_long_videos_are_guaranteed(monkeypatch):
    import youtube_upload as yt

    for name in ("YOUTUBE_DAILY_UPLOADS", "YOUTUBE_MIN_LONG", "YOUTUBE_UPLOAD_BULLETINS"):
        monkeypatch.delenv(name, raising=False)
    assert yt.daily_upload_limit() == 6 and 6 * 1600 <= 10000 and yt.min_long_reserved() == 2
    # 4 long videos are up, so the 2 remaining uploads may be Shorts
    assert yt.allowed_upload(4, 0, True) and yt.allowed_upload(4, 1, True) and not yt.allowed_upload(4, 2, True)
    # a day of only Shorts: 4 fit, the last 2 stay free for 16:9 videos
    assert [yt.allowed_upload(0, n, True) for n in range(6)] == [True, True, True, True, False, False]
    assert yt.allowed_upload(0, 4, False) and yt.allowed_upload(1, 4, False) and not yt.allowed_upload(2, 4, False)
    # a long video may take any free upload; nothing passes the limit
    assert yt.allowed_upload(5, 0, False) and not yt.allowed_upload(6, 0, False)
    monkeypatch.setenv("YOUTUBE_DAILY_UPLOADS", "3")
    assert yt.allowed_upload(2, 0, False) and not yt.allowed_upload(3, 0, False)
    assert not yt.bulletin_uploads_enabled()
    monkeypatch.setenv("YOUTUBE_UPLOAD_BULLETINS", "1")
    assert yt.bulletin_uploads_enabled()


def test_sheet_counts_long_videos_and_shorts_separately():
    import sheet_queue

    q = object.__new__(sheet_queue.SheetQueue)
    rows = [["h"] * 13] + [[""] * 12 + [n] for n in ("x - YouTube: OK 2026-12-25 https://y/1", "YouTube: OK 2026-12-25 https://y/2 [Short]", "YouTube: OK 2026-12-24 https://y/3")]
    q._rows = lambda: rows
    assert q.youtube_uploads_today("2026-12-25") == (1, 1) and q.youtube_reel_uploads_today("2026-12-25") == 2


# ----- weekly playlists ------------------------------------------------------------------------------------------

def test_week_title_covers_monday_to_sunday_in_marathi_digits():
    import datetime

    import youtube_upload as yt

    assert yt.week_title(datetime.date(2026, 12, 25)) == "आठवड्याच्या बातम्या · २१ ते २७ डिसेंबर"  # Friday: Mon 21 - Sun 27
    assert yt.week_title(datetime.date(2026, 12, 21)) == yt.week_title(datetime.date(2026, 12, 27))
    assert yt.week_title(datetime.date(2026, 12, 29)) == "आठवड्याच्या बातम्या · २८ डिसेंबर ते ३ जानेवारी"


class _Resp:
    def __init__(self, status, body=None, text=""):
        self.status_code, self._body, self.text = status, body or {}, text or str(body)

    def json(self):
        return self._body


def _fake_api(monkeypatch, existing_title=None, perm_error=False):
    import youtube_upload as yt

    calls = []
    monkeypatch.setattr(yt, "_PLAYLIST_CACHE", {})
    monkeypatch.setattr(yt, "credentials", lambda: ("a", "b", "c"))
    monkeypatch.setattr(yt, "access_token", lambda *a: "tok")

    def get(url, params=None, headers=None, timeout=0):
        calls.append(("GET", url))
        if perm_error:
            return _Resp(403, text='{"error": {"errors": [{"reason": "insufficientPermissions"}]}}')
        items = [{"id": "PL1", "snippet": {"title": existing_title}}] if existing_title else []
        return _Resp(200, {"items": items})

    def post(url, params=None, headers=None, json=None, timeout=0):
        calls.append(("POST", url, json))
        if perm_error:
            return _Resp(403, text="insufficientPermissions")
        return _Resp(200, {"id": "PLnew" if "playlists" in url and "Items" not in url else "item1"})

    monkeypatch.setattr(yt.requests, "get", get)
    monkeypatch.setattr(yt.requests, "post", post)
    return calls


def test_ensure_week_playlist_finds_or_creates_and_never_raises(monkeypatch):
    import datetime

    import youtube_upload as yt

    day = datetime.date(2026, 12, 25)
    calls = _fake_api(monkeypatch, existing_title=yt.week_title(day))
    assert yt.ensure_week_playlist(day) == "PL1" and not any(c[0] == "POST" for c in calls)
    calls = _fake_api(monkeypatch)
    assert yt.ensure_week_playlist(day) == "PLnew"
    created = [c for c in calls if c[0] == "POST"][0][2]
    assert created["snippet"]["title"] == yt.week_title(day) and created["status"]["privacyStatus"] in ("public", "private")
    calls = _fake_api(monkeypatch, perm_error=True)
    assert yt.ensure_week_playlist(day) is None  # the token has only the upload permission: skipped, not an error


def test_add_to_playlist_posts_the_video_id(monkeypatch):
    import youtube_upload as yt

    calls = _fake_api(monkeypatch)
    assert yt.add_to_playlist("PL1", "https://www.youtube.com/watch?v=abc123")
    assert calls[-1][2]["snippet"] == {"playlistId": "PL1", "resourceId": {"kind": "youtube#video", "videoId": "abc123"}}
    _fake_api(monkeypatch, perm_error=True)
    assert yt.add_to_playlist("PL1", "https://www.youtube.com/watch?v=abc123") is False


def test_long_video_description_links_the_playlist_and_a_short_does_not_join_one(monkeypatch):
    import pipeline
    import youtube_upload as yt

    story = {"social_caption": "बातमी.", "hashtags": "#MahaSpark", "social_title": "शीर्षक", "scenes": [{"headline": "h"}]}
    assert "या आठवड्यातील सर्व बातम्या" in yt.build_reel_description(story, playlist_url="https://www.youtube.com/playlist?list=PL1")
    assert "या आठवड्यातील" not in yt.build_reel_description(story)

    seen = {}
    monkeypatch.setattr(yt, "credentials", lambda: ("a", "b", "c"))
    monkeypatch.setattr(yt, "upload_video", lambda path, title, desc, tags: seen.update(desc=desc) or "https://www.youtube.com/watch?v=vid1")
    monkeypatch.setattr(yt, "ensure_week_playlist", lambda day: "PL1")
    monkeypatch.setattr(yt, "add_to_playlist", lambda pid, url: seen.update(added=(pid, url)) or True)
    monkeypatch.setattr(pipeline, "render_reel_thumbnail", lambda s: None)

    class Q:
        def youtube_uploads_today(self, day):
            return (0, 0)

    note = pipeline.upload_reel_to_youtube(Q(), story)
    assert "YouTube: OK" in note and seen["added"] == ("PL1", "https://www.youtube.com/watch?v=vid1") and "list=PL1" in seen["desc"]
    seen.clear()
    pipeline.upload_reel_to_youtube(Q(), {**story, "format": "portrait"})
    assert "added" not in seen and "list=PL1" not in seen["desc"]
    monkeypatch.setenv("YOUTUBE_PLAYLISTS", "0")
    seen.clear()
    pipeline.upload_reel_to_youtube(Q(), story)
    assert "added" not in seen
