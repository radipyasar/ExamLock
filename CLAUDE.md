# Lab Exam Lockdown: CSE323 term project

Lab Exam Lockdown is a Windows desktop app (Python + ctypes + Qt). A teacher starts an
exam on a lab PC; from then on only allowed apps may run. Any other app that starts is
frozen at once (`NtSuspendProcess`) and closed (`TerminateProcess`), USB sticks are
ejected (`DeviceIoControl`), copy-paste is blocked (clipboard calls), and every action
is logged to SQLite and shown live in a teacher window with its reaction time.

It is the term project for **CSE323 Operating System Design** (North South University).
Student: **Ragib Yasar Tasin**. The faculty's two rules for the project:
1. **System calls must be used**, and the **core OS concepts** too.
2. The main objective is **optimization**: optimize existing things in a current OS.

The project is built in **3 days (strict)**, following the PDF guide
`Lab_Exam_Lockdown_Build_Guide.pdf`. The plan is in `docs/PLAN.md`. Where we are now is
in `docs/PROGRESS.md` (imported below). **Always check PROGRESS.md first.**

@docs/PROGRESS.md

## Other docs (read them when the task needs them)

| File | What is in it | Read it when |
|---|---|---|
| `docs/PLAN.md` | The 3-day plan: blocks, files per day, steps, "Done when" checks, commit messages, what to skip if late | Starting or finishing a day, or "what next?" |
| `docs/ARCHITECTURE.md` | Threads, the two bounded buffers, events, log entries, the database, settings, locks and their ranks, the policy rules, every module, every system call | Writing, changing or explaining code |
| `docs/TESTING.md` | Unit tests, live checks, the Windows checklists, expected results | Testing, or after any change |
| `docs/ERRORS.md` | Known errors and their fixes | Something breaks |
| `docs/REPORT.md` | Requirement and course-outcome mapping, experiments E1-E6, report outline, Windows vs Linux table, slides, demo script, viva questions | Day 3, report, slides, viva |

## The reference code (most important)

The PDF shows every file in full, and the same files are in `examlock_code.zip`,
unzipped at **`C:\Projects\examlock_reference`** (folders `day01`, `day02`, `day03`;
each folder is the complete project at the end of that day).

- When we start a day, **copy that day's NEW files from the reference exactly** (the
  file list per day is in `docs/PLAN.md`). Do not rewrite or "improve" them: the
  student must explain every line in the viva, and the PDF explains these exact lines.
- The code was tested on Linux (all 19 unit tests pass, the live check passes). The
  **Windows-only system calls could not be run before**; Day 2 tests them on this
  laptop. If one fails, fix it in the project, tell the student what and why, and
  write it under "Changes from the guide" in `docs/PROGRESS.md`.
- Every file comes with `# ^` comments (see Code style). Keep them.

## How to work with me

- I am a student and must **explain every line in my viva**. Keep code simple and
  readable at a student level. No clever tricks, no new libraries, no big refactors.
- Explain in **simple, plain words**: one direct sentence first, then short bullet
  points (easy to memorize).
- **Follow the plan.** Work only on the current day unless I ask. No extra features.
  **Feature freeze at the end of Day 2**: Day 3 adds only the window (`main.py`) and
  the experiment tool, then report, slides and demo.
- After a day's work: run the checks of that day (`docs/PLAN.md`), update
  `docs/PROGRESS.md`, and suggest the commit message. **Commit or push only when I ask.**
  I run Git myself in **Git Bash**; everything else runs in PowerShell.

## Project commands (skills in `.claude/skills/`)

| Type | What it does |
|---|---|
| `/start-day 1` (or 2, 3) | Copies that day's files from the reference, explains them, runs the checks |
| `/check-day` | Runs the unit tests and the day's "Done when" checks; reports pass/fail |
| `/finish-day` | Final checks, updates PROGRESS.md, gives me the Git commands and what to remember |
| `/explain core/sync.py` | Explains a file, function or idea for the viva (any topic works) |
| `/fix-error <message>` | Finds and fixes an error (ERRORS.md first, then the reference) |

## Safety rules (this app freezes and closes programs: never break these)

1. **Ask me before running anything that starts the lockdown**: `run_exam.py`,
   `main.py`, `tests/live_check.py`, `tools/os_probe.py --freeze-test`. When you run
   `run_exam.py`, always pass `--seconds N` so it stops by itself. (`live_check.py`
   turns "block unknown apps" off, so it can only touch Character Map;
   `run_exam.py` and `main.py` are a real, strict exam.)
2. While the lockdown runs, every NEW program is judged, including the ones you start.
   `claude.exe`, `node.exe`, `git.exe` and `bash.exe` are in the default allowed list
   so your tools keep working (and apps started by an allowed app are allowed). **Do
   not remove them** during development.
3. **Never weaken the safety rules** in `core/policy.py` (SAFE_SYSTEM, same session,
   unreadable process, Windows folder, explorer is never an allowed parent), the
   baseline in `ProcessWatcher.setup()`, `release_all()` in the enforcer, or the
   `finally: engine.stop()` in `run_exam.py`.
4. **Never put Windows processes in the blocked list** (explorer.exe, svchost.exe,
   csrss.exe, dwm.exe ...) and never put `explorer.exe` in the allowed list.
5. **Never kill processes yourself** (`taskkill`, `Stop-Process`, `wmic`). The only
   exception: the test apps `notepad.exe` / `charmap.exe` if a test left them frozen.
6. Do not run as administrator unless I ask (only USB eject needs it).
7. Never commit `.venv/` or `data/` (both are in `.gitignore`). `results/` IS committed.

## Tech stack

- **Python 3.14.7**, Windows 11, 64-bit. venv made with `py -3.14 -m venv .venv`.
  Anaconda is also installed: if the prompt shows `(base)`, run `conda deactivate`.
- One library, pinned in `requirements.txt`: `PySide6-Essentials==6.12.0` (the window).
- Built-in modules: `ctypes` (system calls), `threading`, `sqlite3`, `unittest`,
  `hashlib`, `subprocess`, `json`.
- Editor: VS Code. Version control: Git + GitHub (repo `examlock`).

## Commands (PowerShell, in `C:\Projects\examlock`, venv active)

```powershell
.venv\Scripts\Activate.ps1                    # activate the venv (prompt shows (.venv))
python check_setup.py                         # Day 1: Python, PySide6, all system calls
python -m unittest discover -s tests -v       # all unit tests (15 on Day 1, 19 from Day 2)
python tools/bench_sync.py                    # Day 1 experiments E1, E2 (about 10 s)
python tools/os_probe.py                      # Day 2: try every OS call on this PC
python tools/os_probe.py --freeze-test        # Day 2: watch Character Map freeze (ASK)
python tests/live_check.py --yes              # Day 2: real lockdown for ~6 s (ASK)
python run_exam.py --seconds 60               # Day 2: console lockdown (ASK)
python main.py                                # Day 3: the teacher window (ASK)
python tools/bench_engine.py                  # Day 3 experiments E3-E5 (about 2 min)
```

Always run from the project folder (not from `tests/` or `tools/`).
If `python` is not the venv's Python inside your shell, use `.venv\Scripts\python.exe`
(PowerShell) or `.venv/Scripts/python.exe` (Git Bash).
The default teacher password is `exam123`.

## Code style

- Max line length 88. Plain functions and small classes. Every file starts with a
  one-line docstring.
- **Comment style (important):** after each part of the code there is a comment that
  starts with `# ^` and explains in simple words what the lines just above do; longer
  explanations continue on lines starting with `#   `. Keep this style in any new or
  changed code, and never remove these comments.
- Simple English in all text the user sees.
- System calls are declared ONCE, in `core/oscalls.py`, with `declare(...)` (argument
  and result types). Other files call them through `core/system.py` or `core/sync.py`.
- Locks are taken only in rank order: rules (1) -> frozen list (2) -> stats (3).
- Only the enforcer thread freezes or closes processes; only the logger thread writes
  to SQLite; widgets are changed only in the UI thread (Qt signal `Bridge.entry`).

## Windows-only parts (not run before Day 2)

`core/system.py` (Windows half): process snapshot, `OpenProcess`, path, start time,
session, `NtSuspendProcess` / `NtResumeProcess`, `TerminateProcess`, drives and eject,
clipboard, admin check. `core/sync.py` (Windows half): `CreateSemaphoreW`,
`WaitForSingleObject`, SRW locks, named mutex. Check a failing call against Microsoft's
documentation for that function (argument types in `core/oscalls.py`).
