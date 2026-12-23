"""Regression coverage for the optional demo renderer."""

from pathlib import Path

import imageio_ffmpeg
from PIL import Image
from record import SIZE, Shot, ffmpeg, render


def test_render_preserves_shot_times_and_order(tmp_path: Path) -> None:
    """The concat edit must retain each requested hold, including the closing card."""
    first = tmp_path / "first.png"
    second = tmp_path / "second.png"
    Image.new("RGB", SIZE, "red").save(first)
    Image.new("RGB", SIZE, "blue").save(second)
    output = tmp_path / "demo.mp4"
    review = render(tmp_path, [Shot(2, 2, first), Shot(3, 3, second)], output)
    assert review == [(1, 2), (2, 5), (3, 7.5), (8, 13)]
    with_metadata = imageio_ffmpeg.read_frames(str(output))
    try:
        info = next(with_metadata)
    finally:
        with_metadata.close()
    assert info["duration"] == 17
    assert info["size"] == SIZE
    for seconds, channel in [(5, 0), (7.5, 2)]:
        path = tmp_path / f"frame-{seconds}.png"
        ffmpeg("-ss", str(seconds), "-i", str(output), "-frames:v", "1", str(path))
        with Image.open(path) as frame:
            pixel = frame.convert("RGB").getpixel((20, 20))
        assert pixel[channel] > 240
