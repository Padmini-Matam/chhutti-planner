# Reproduce the Chhutti demo

The recorder starts a fresh local Streamlit process, opens a clean 1280 × 720
Chromium session, and drives the actual app with Playwright. It uses the built-in
made-up sample and two temporary Excel files based on the app's downloaded
template. The first has `Mondey` in row 2. The second corrects it to `Monday`.
All browser requests are restricted to the local server.

From the repository root in an activated development virtual environment:

```powershell
python -m pip install -e ".[dev]"
python -m pip install -r tools/demo/requirements.txt
python -m playwright install chromium
python tools/demo/record.py
```

You can use an existing installation of Chrome instead of downloading Chromium:

```powershell
python tools/demo/record.py --channel chrome --work-dir .p12-capture/demo
```

The optional `--work-dir` retains the uncaptioned captures, synthetic spreadsheets,
Streamlit log, captioned frames and a contact sheet for reviewing every shot.
By default these are temporary and cleaned up automatically. No app source is
changed, and the extra dependencies are confined to this tool.

The recording uses stable-screen cuts with holds so that rerun/loading states
never enter the final video. Playwright waits for the expected UI and Streamlit's
idle state before taking each full-viewport frame. After recording, Pillow
composites the bottom captions and cards using the bundled Instrument Sans font
(decoded from WOFF2 in the temporary directory). The FFmpeg binary supplied by
imageio-ffmpeg encodes the frames as a silent H.264 MP4 at 25 fps.

| Scene | Seconds |
| --- | ---: |
| Title | 4 |
| Welcome | 5 |
| Sample overview | 12 |
| Show the math | 8 |
| Three-day leave | 15 |
| Timetable template, error and corrected preview | 19 |
| Sharing | 6 |
| Closing | 8 |
| Total | 77 |

The timetable scene includes four additional seconds for the row-numbered error
and preview, bringing the complete video within the 75–100 second limit.

The script checks the encoded resolution, duration, size and absence of audio,
then decodes the midpoint of each shot. It writes these deliverables:

- `docs/evidence/43-demo.mp4`
- `docs/evidence/43-demo-still-1.png` (overview)
- `docs/evidence/43-demo-still-2.png` (attendance journey)
- `docs/evidence/43-demo-still-3.png` (corrected timetable preview)

Open `review-contact-sheet.png` in the retained work directory to spot-check the
finished frames. The only network setup needed is installing the optional tooling
and browser once. The capture and rendering run entirely on the local machine.

With the optional tooling installed, run the renderer's timing and frame-order
regression test using `python -m pytest tools/demo/test_record.py`.
