# Chhutti

Chhutti helps Indian college students plan leave around their timetable and their college's attendance rules for sitting exams. Pick the dates you want to miss to see the projected attendance, how much room you have above the requirement, and when you could recover if you fall short.

## Try it

Live app `https://chhutti.streamlit.app/`

1. Select **Try with sample data** to load a made-up Stanley semester.
2. In **Leave planner**, choose a start date, an end date, and a leave type, then select **Plan leave**.
3. Read the verdict for the exam cutoff. Check the attendance breakdown and recovery date to see how the planner reached it.
4. Open **Setup** and find **Backup**. Select **Prepare my backup**, then **Download my backup** to keep a copy you can restore later.

## Supported rules

- **Stanley College (Autonomous, OU), 2023–24 draft** applies an attendance requirement across the semester. Confirm the draft assumptions with your college.
- **Per-subject example** checks theory and labs separately for each subject. It illustrates how per-subject rules work.
- **Custom rules** let you enter your college's confirmed attendance thresholds and choose whether they apply across the semester or per subject.

**Use your college's official attendance record and confirm exam eligibility with your college.** Chhutti is a planning tool.

## Privacy

Your data is processed temporarily in server memory during your session. Chhutti never saves, logs or shares it. You can download a backup to your own device.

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
