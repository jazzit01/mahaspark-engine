"""A cover frame that is never blank.

The framed reels and Shorts animate their headline in, so frame 0 is an empty frame and every platform that takes its automatic
cover from the start (YouTube, Telegram, Facebook, Instagram's feed) shows a blank tile. ``add_poster_frame`` copies the picture
at ``at`` seconds (default 1.0 s, the headline and first context line are in) over the first ``frames`` frames of the finished
video. Audio is copied untouched and nothing changes in length; the viewer sees the headline for one blink (about 60 ms)
before the animation starts. Best effort: any failure keeps the original file."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

POSTER_SECONDS = float(os.environ.get("POSTER_FRAME_SECONDS", "1.0") or 1.0)
POSTER_FRAMES = 2


def _duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True, timeout=60
    )
    return float(out.stdout.strip() or 0)


def add_poster_frame(path: Path, at: float = POSTER_SECONDS, frames: int = POSTER_FRAMES, crf: int = 20) -> bool:
    """Returns True when the file was rewritten. Never raises."""
    path = Path(path)
    if os.environ.get("POSTER_FRAME", "1").strip().lower() in ("0", "false", "no", "off") or not shutil.which("ffmpeg"):
        return False
    try:
        total = _duration(path)
        if total <= 0:
            return False
        at = min(at, max(0.0, total / 2))  # a very short clip: its middle
        with tempfile.TemporaryDirectory() as tmp:
            png, out = Path(tmp) / "poster.png", Path(tmp) / "out.mp4"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{at:.3f}", "-i", str(path), "-frames:v", "1", str(png)], check=True, timeout=120)
            subprocess.run(
                [
                    "ffmpeg", "-loglevel", "error", "-y", "-i", str(path), "-i", str(png),
                    "-filter_complex", f"[0:v][1:v]overlay=0:0:enable='lt(n,{frames})'[v]",
                    "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-crf", str(crf), "-preset", "veryfast", "-pix_fmt", "yuv420p",
                    "-c:a", "copy", "-movflags", "+faststart", str(out),
                ],
                check=True, timeout=600,
            )
            if not out.exists() or out.stat().st_size < 1000:
                return False
            shutil.move(str(out), str(path))
        print(f"🖼️ Cover frame: the picture at {at:.1f} s now also opens the video, so no platform shows a blank thumbnail.")
        return True
    except Exception as exc:  # noqa: BLE001 - the cover is a nicety, never a reason to lose the video
        print(f"⚠️ Cover frame skipped: {exc}")
        return False
