"""Record the local Chhutti walkthrough and render its silent evidence video."""

import argparse
import re
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import imageio_ffmpeg
from fontTools.ttLib import TTFont
from openpyxl import load_workbook
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import Locator, Page, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "docs" / "evidence"
SIZE = (1280, 720)
FPS = 25
TEAL = "#005C55"
INK = "#142E2C"
WHITE = "#F7FAF8"
CAPTIONS = (
    "Built around each college's own rules",
    "One status card: where you stand, what you can miss, when you recover",
    "Every number shows its working",
    "Plan a leave: before, right after, and at the exam cutoff",
    "Students asked: don't make us type the timetable",
    "One student sets it up — the whole class imports it",
)
TITLE = (
    "Chhutti — can I take leave without falling short?",
    "An attendance leave planner for Indian college students",
)
CLOSING = (
    "Built with Codex: plan → build → test → two reviews per PR → deploy → nightly browser check",
    '411 tests · every PR reviewed twice · students: "having it private is super"',
    "chhutti.streamlit.app",
)


@dataclass(frozen=True)
class Shot:
    """A completed browser state, held for a fixed editorial duration."""

    scene: int
    seconds: int
    path: Path


@contextmanager
def local_app(work: Path) -> Iterator[str]:
    """Start an isolated local Streamlit server and always stop it afterwards."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with (work / "streamlit.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                "app.py",
                "--server.headless=true",
                "--server.address=127.0.0.1",
                f"--server.port={port}",
                "--browser.gatherUsageStats=false",
            ],
            cwd=ROOT,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError("Streamlit exited during startup")
                try:
                    with urlopen(f"{url}/_stcore/health", timeout=2) as response:
                        if response.status == 200:
                            break
                except (URLError, TimeoutError):
                    time.sleep(0.25)
            else:
                raise TimeoutError("Streamlit did not become healthy")
            yield url
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def settled(page: Page, target: Locator | None = None) -> None:
    """Require the target and an idle, font-ready app before capturing."""
    if target is not None:
        expect(target).to_be_visible(timeout=30_000)
    page.wait_for_timeout(250)
    expect(page.get_by_test_id("stApp")).to_have_attribute(
        "data-test-script-state", "notRunning", timeout=30_000
    )
    expect(page.get_by_test_id("stSpinner")).to_have_count(0)
    expect(page.get_by_test_id("stException")).to_have_count(0)
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(250)


def focus(target: Locator) -> None:
    """Bring the relevant UI to the top of the viewport for an unobstructed caption."""
    target.evaluate("el => el.scrollIntoView({block: 'start', behavior: 'instant'})")


def top(page: Page) -> None:
    """Return to the beginning of the Streamlit main pane."""
    focus(page.get_by_test_id("stMainBlockContainer"))


def record(page: Page, work: Path) -> list[Shot]:
    """Drive real widgets and record stable screen frames for each scene."""
    shots: list[Shot] = []

    def shot(scene: int, seconds: int, target: Locator | None = None) -> None:
        settled(page, target)
        path = work / f"raw-{len(shots):02d}.png"
        page.screenshot(path=path, animations="disabled", caret="hide")
        shots.append(Shot(scene, seconds, path))
        print(f"Recorded scene {scene}: {seconds}s", flush=True)

    welcome = page.get_by_role("heading", name="Can I take leave without falling short?")
    shot(2, 5, welcome)
    page.get_by_role("button", name="Try a sample", exact=True).click()
    math = page.get_by_text("Show the math for current attendance", exact=True)
    settled(page, math)
    top(page)
    shot(3, 7)
    focus(
        page.get_by_test_id("stVerticalBlock")
        .filter(has=page.get_by_text("Classes you can miss", exact=True))
        .last
    )
    shot(3, 5)

    math.click()
    settled(page, page.get_by_text("Exact margin", exact=False).first)
    focus(math)
    shot(4, 8)

    top(page)
    page.get_by_text("Plan leave", exact=True).click()
    start = page.get_by_test_id("stDateInput").filter(has_text="Leave start").locator("input")
    end = page.get_by_test_id("stDateInput").filter(has_text="Leave end").locator("input")
    settled(page, start)
    top(page)
    shot(5, 3)
    start_date = date.fromisoformat(start.input_value())
    end_date = (start_date + timedelta(days=2)).isoformat()
    end.fill(end_date)
    end.press("Enter")
    settled(page, end)
    expect(end).to_have_value(end_date)
    shot(5, 3)
    page.get_by_role("button", name="Plan leave", exact=True).click()
    result = page.get_by_role("heading", name="Projected result")
    settled(page, result)
    focus(result)
    shot(5, 4)
    journey = page.get_by_role("heading", name="Your attendance journey")
    focus(journey)
    shot(5, 5)

    top(page)
    page.get_by_text("Setup", exact=True).click()
    settled(page, page.get_by_text("Timetable", exact=True))
    page.get_by_text("Timetable", exact=True).click()
    upload_method = page.get_by_text("Upload Excel or CSV", exact=True)
    settled(page, upload_method)
    top(page)
    shot(6, 3)
    upload_method.click()
    download = page.get_by_role("button", name="Download template (.xlsx)")
    settled(page, download)
    focus(page.get_by_role("heading", name="Upload an Excel or CSV timetable"))
    shot(6, 4)
    with page.expect_download() as pending:
        download.click()
    template = work / "template.xlsx"
    pending.value.save_as(template)
    corrected, mistake = work / "synthetic-corrected.xlsx", work / "synthetic-mistake.xlsx"
    workbook = load_workbook(template)
    sheet = workbook["Timetable"]
    sheet["C2"] = "Monday"
    workbook.save(corrected)
    sheet["C2"] = "Mondey"
    workbook.save(mistake)
    workbook.close()
    uploader = page.locator('input[type="file"]')
    uploader.set_input_files(mistake)
    error = page.get_by_text(re.compile(r"Row 2: day .* isn't recognised"))
    settled(page, error)
    focus(page.get_by_role("heading", name="Upload an Excel or CSV timetable"))
    shot(6, 6)
    uploader.set_input_files(corrected)
    preview = page.get_by_role("heading", name="Timetable preview")
    settled(page, preview)
    focus(preview)
    shot(6, 6)
    page.get_by_text("Replace my existing timetable", exact=True).click()
    use = page.get_by_role("button", name="Use this timetable")
    expect(use).to_be_enabled()
    use.click()
    share = page.get_by_role("button", name="Download class timetable")
    settled(page, share)
    focus(page.get_by_role("heading", name="3. Timetable"))
    expect(share).to_be_enabled()
    shot(7, 3)
    with page.expect_download() as shared:
        share.click()
    assert shared.value.suggested_filename == "class.chhutti-timetable.json"
    shared_file = work / shared.value.suggested_filename
    shared.value.save_as(shared_file)
    page.get_by_text("Import a class timetable", exact=True).click()
    import_label = page.get_by_text("Import a .chhutti-timetable.json file", exact=True)
    settled(page, import_label)
    page.locator('input[type="file"]').set_input_files(shared_file)
    shared_preview = page.get_by_text("Timetable preview", exact=True)
    settled(page, shared_preview)
    focus(import_label)
    shot(7, 3)
    return shots


def font(work: Path, size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Decode the bundled WOFF2 for Pillow; use its variable weight axis."""
    ttf = work / "InstrumentSans.ttf"
    if not ttf.exists():
        with TTFont(ROOT / "src/chhutti/ui/fonts/InstrumentSans.woff2") as bundled:
            bundled.flavor = None
            bundled.save(ttf)
    face = ImageFont.truetype(str(ttf), size)
    face.set_variation_by_axes([100, 700 if bold else 500])
    return face


def centered(
    draw: ImageDraw.ImageDraw,
    text: str,
    y: int,
    face: ImageFont.FreeTypeFont,
    color: str = WHITE,
) -> None:
    """Wrap and center text within the video safe area."""
    lines: list[str] = []
    line = ""
    for paragraph in text.splitlines():
        for word in paragraph.split():
            candidate = f"{line} {word}".strip()
            if draw.textlength(candidate, font=face) > 1160 and line:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
        line = ""
    for index, line in enumerate(lines):
        draw.text((640, y + index * (face.size + 10)), line, font=face, fill=color, anchor="mt")


def card(work: Path, scene: int) -> Path:
    """Create the opening or closing card with locally bundled typography."""
    image = Image.new("RGB", SIZE, INK)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((570, 155, 710, 163), radius=4, fill="#80D5CB")
    if scene == 1:
        centered(draw, TITLE[0].replace(" without", "\nwithout"), 240, font(work, 56, bold=True))
        centered(draw, TITLE[1], 420, font(work, 31), "#B9E7DF")
    else:
        centered(draw, CLOSING[0].replace(" → two", "\n→ two"), 210, font(work, 43, bold=True))
        centered(draw, CLOSING[1], 365, font(work, 30))
        centered(draw, CLOSING[2], 520, font(work, 36, bold=True), "#80D5CB")
    path = work / f"card-{scene}.png"
    image.save(path)
    return path


def ffmpeg(*args: str, cwd: Path | None = None) -> None:
    """Run the bundled FFmpeg executable with errors promoted to exceptions."""
    subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", *args],
        check=True,
        cwd=cwd,
    )


def render(work: Path, shots: list[Shot], output: Path) -> list[tuple[int, float]]:
    """Composite captions after capture, then encode the timed frames to H.264."""
    timeline = [Shot(1, 4, card(work, 1)), *shots, Shot(8, 8, card(work, 8))]
    segments: list[str] = []
    review: list[tuple[int, float]] = []
    elapsed = 0
    for index, shot in enumerate(timeline):
        with Image.open(shot.path) as raw:
            image = raw.convert("RGB")
        if 2 <= shot.scene <= 7:
            draw = ImageDraw.Draw(image)
            draw.rectangle((0, 636, 1280, 720), fill=INK)
            draw.rectangle((0, 636, 1280, 640), fill=TEAL)
            centered(draw, CAPTIONS[shot.scene - 2], 659, font(work, 32, bold=True))
        frame = work / f"captioned-{index:02d}.png"
        image.save(frame)
        segments.extend([f"file '{frame.name}'", f"duration {shot.seconds}"])
        review.append((shot.scene, elapsed + shot.seconds / 2))
        elapsed += shot.seconds
    segments.append(f"file '{frame.name}'")  # concat demuxer needs the last frame repeated.
    concat = work / "timeline.txt"
    concat.write_text("\n".join(segments) + "\n", encoding="utf-8")
    ffmpeg(
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        concat.name,
        "-t",
        str(elapsed),
        "-vf",
        f"fps={FPS}",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-an",
        str(output.resolve()),
        cwd=work,
    )
    return review


def verify(work: Path, output: Path, review: list[tuple[int, float]]) -> None:
    """Decode every shot midpoint and export three representative video stills."""
    metadata = imageio_ffmpeg.read_frames(str(output))
    try:
        info = next(metadata)
    finally:
        metadata.close()
    assert info["size"] == SIZE, info
    assert 75 <= info["duration"] <= 100, info
    assert abs(info["duration"] - (review[-1][1] + 4)) < 1 / FPS, info
    assert output.stat().st_size < 15_000_000
    probe = subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-i", str(output)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert not re.search(r"Stream #.*Audio:", probe.stderr), probe.stderr
    images: list[Image.Image] = []
    stills = {
        next(i for i, (scene, _) in enumerate(review) if scene == 3): 1,
        max(i for i, (scene, _) in enumerate(review) if scene == 5): 2,
        max(i for i, (scene, _) in enumerate(review) if scene == 6): 3,
    }
    for i, (_, seconds) in enumerate(review):
        path = work / f"review-{i:02d}.png"
        ffmpeg("-ss", str(seconds), "-i", str(output), "-frames:v", "1", str(path))
        with Image.open(path) as frame:
            images.append(frame.resize((640, 360)))
            if i in stills:
                frame.save(EVIDENCE / f"43-demo-still-{stills[i]}.png")
    sheet = Image.new("RGB", (1280, 360 * ((len(images) + 1) // 2)), INK)
    for i, image in enumerate(images):
        sheet.paste(image, (640 * (i % 2), 360 * (i // 2)))
    sheet.save(work / "review-contact-sheet.png")
    print(f"Verified {info['duration']:.2f}s, {output.stat().st_size:,} bytes, {SIZE}, silent")


def main() -> None:
    """Capture in a fresh browser session and produce the requested MP4 and stills."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", help="Installed browser channel, e.g. chrome")
    parser.add_argument(
        "--work-dir", type=Path, help="Keep raw frames and review contact sheet here"
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="chhutti-demo-") as temp:
        work = args.work_dir.resolve() if args.work_dir else Path(temp)
        work.mkdir(parents=True, exist_ok=True)
        with local_app(work) as url, sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel=args.channel, headless=True)
            try:
                context = browser.new_context(
                    viewport={"width": SIZE[0], "height": SIZE[1]},
                    device_scale_factor=1,
                    accept_downloads=True,
                )
                context.route(
                    "**/*",
                    lambda route: (
                        route.continue_()
                        if route.request.url.startswith(url + "/")
                        else route.abort()
                    ),
                )
                page = context.new_page()
                page.goto(url)
                shots = record(page, work)
            finally:
                browser.close()
        output = EVIDENCE / "43-demo.mp4"
        review = render(work, shots, output)
        verify(work, output, review)


if __name__ == "__main__":
    main()
