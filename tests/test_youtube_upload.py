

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
