import shutil
import subprocess

import pytest

import poster_frame

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def _frame_mean(path, n):
    out = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", str(path), "-vf", f"select=eq(n\\,{n}),scale=1:1", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True,
    )
    return out.stdout[0]


def test_first_frame_shows_the_picture_from_one_second_in(tmp_path):
    video = tmp_path / "v.mp4"
    # 1 s black (an empty animated-in frame), then 2 s of white picture, with audio
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=black:s=160x90:r=30:d=1", "-f", "lavfi", "-i", "color=white:s=160x90:r=30:d=2",
         "-f", "lavfi", "-i", "sine=d=3", "-filter_complex", "[0:v][1:v]concat=n=2:v=1[v]", "-map", "[v]", "-map", "2:a", "-shortest", str(video)],
        check=True,
    )
    assert _frame_mean(video, 0) < 20
    assert poster_frame.add_poster_frame(video, at=1.5)
    assert _frame_mean(video, 0) > 200 and _frame_mean(video, 1) > 200 and _frame_mean(video, 10) < 20  # blink, then the normal start
    assert "audio" in subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(video)], capture_output=True, text=True).stdout


def test_a_missing_or_broken_file_never_raises(tmp_path):
    assert poster_frame.add_poster_frame(tmp_path / "nope.mp4") is False
