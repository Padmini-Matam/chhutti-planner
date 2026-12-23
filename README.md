# Chhutti

Chhutti helps Indian college students plan leave around their timetable and their college's attendance rules for sitting exams. Pick the dates you want to miss to see the projected attendance, how much room you have above the requirement, and when you could recover if you fall short.

Live app [chhutti.streamlit.app](https://chhutti.streamlit.app/)

## For judges

- [Evidence pack](docs/EVIDENCE.md)
- [Codex log](docs/CODEX_LOG.md) — every Codex session with model and effort
- [Project instructions](AGENTS.md)
- [Releases](https://github.com/Padmini-Matam/chhutti-planner/releases)
- [Student interviews and validation](docs/02_findings.md)
- Run the 411 tests with `pytest` after installing the development dependencies below.

![Chhutti Overview on desktop](docs/evidence/40-live-redesign-overview.png)

![Chhutti Overview on a phone](docs/evidence/41-live-phone-overview.jpeg)

[77-second captioned demo](docs/evidence/43-demo.mp4)

## Try it

1. Select **Try a sample** to load a made-up Stanley semester, or **Set up my semester** to enter your own rules and dates.
2. In **Setup → Timetable**, upload Excel/CSV using **Download template (.xlsx)** or **Download template (.csv)**, import from a classmate, or choose **Enter or edit classes**. Set up once per class, classmates import it.
3. Open **Overview** to check attendance. In **Plan leave**, choose **Leave start**, **Leave end** and **Leave type**, then select **Plan leave**.
4. Read the verdict for the exam cutoff. Check the attendance breakdown and recovery date to see how the planner reached it.
5. In **Setup → Backup**, select **Prepare my backup**, then **Download my backup** to keep a copy you can restore later.

## Supported rules

- **Stanley College (Autonomous, OU), 2023–24 draft** applies an attendance requirement across the semester. Confirm the draft assumptions with your college.
- **Osmania University B.E. (2018–19) draft** covers aggregate attendance and ordinary medical condonation. Confirm applicability with your college.
- **Per-subject example** checks theory and labs separately for each subject. It illustrates how per-subject rules work.
- **Custom rules** let you enter your college's confirmed attendance thresholds and choose whether they apply across the semester or per subject.

**Use your college's official attendance record and confirm exam eligibility with your college.** Chhutti is a planning tool.

## Privacy

Your data is processed temporarily in server memory during your session. Chhutti never saves, logs or shares it. You can download a backup to your own device. No name or account needed.

## Local setup for developers

From the repository root in Windows PowerShell with Python 3.12 or later, run the following commands.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
streamlit run app.py
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then retry activation.

Run the tests and lint checks from the same environment.

```powershell
pytest
ruff check .
ruff format --check .
```

## Built with Codex

The [Codex log](docs/CODEX_LOG.md) records development and review sessions. See the [project documentation](docs/) for the research, plan, and evidence.
