# The 3-day plan (strict)

Each day has four blocks. Take a 10-minute break after each block. If a block runs
over, use "If you are late" at the end of the day; never skip a "Done when" check.

| Day | Goal | Time |
|---|---|---|
| 1 | Setup, the OS synchronization tools, the rules (readers-writers) | about 7 h |
| 2 | The system layer (system calls) and the engine: a working console lockdown | about 7.5 h |
| 3 | The teacher window, the experiments, the report, slides and demo | about 8 h |

The reference copy of every day is in `C:\Projects\examlock_reference\dayNN`.
"Copy" below means: copy that file from the reference into the project, exactly.

---

## Day 1: setup and the synchronization tools

**Goal:** the project runs, every system call is found, the semaphore, the bounded
buffer, both reader-writer locks and the lock-order check work and are tested, and the
first two experiments have numbers.

**Files made today (13):** `README.md`, `requirements.txt`, `.gitignore`,
`check_setup.py`, `core/__init__.py`, `core/oscalls.py`, `core/sync.py`,
`core/bounded_buffer.py`, `core/policy.py`, `core/rules.py`, `tests/test_sync.py`,
`tests/test_policy.py`, `tools/bench_sync.py`.

### Block A (1.5 h): setup
1. (Student) Folder `C:\Projects\examlock`, venv: `py -3.14 -m venv .venv`, activate.
   The reference is already unzipped at `C:\Projects\examlock_reference`.
2. (Student) Extract `examlock_claude_files.zip` (CLAUDE.md, docs/, .claude/) into the
   project, start Claude Code there (venv active), trust the folder, `/start-day 1`.
3. (Claude Code) Copy `requirements.txt`, `.gitignore`, `README.md`; run
   `pip install -r requirements.txt` (ask first).
4. (Student, Git Bash) `git init`, first commit, create the GitHub repo `examlock`,
   push. Wait until the student says the push is done.

### Block B (2 h): system calls, semaphore, bounded buffer
6. Copy `core/__init__.py`, `core/oscalls.py`, `core/sync.py`, `core/bounded_buffer.py`.
7. Copy `check_setup.py` and run it: every line must say OK (on Windows it finds
   30 system calls).
8. Read `sync.py` and `bounded_buffer.py` with the `# ^` comments; ask `/explain` for
   anything unclear.

### Block C (1.5 h): rules, tests, experiments
9. Copy `core/policy.py`, `core/rules.py`, `tests/test_sync.py`, `tests/test_policy.py`.
10. `python -m unittest discover -s tests -v`: 15 tests, all OK.
11. Copy `tools/bench_sync.py`, run it, keep `results/bench_sync.txt`.

### Block D (1 h): understand and save
12. Be able to explain: P/V, why the buffer needs 3 semaphores, why a semaphore (not a
    mutex) in the writer-priority lock, how lock ranks prevent deadlock.
13. `/finish-day`, then push.

**Done when:** `check_setup.py` all OK; 15 tests OK; `results/bench_sync.txt` exists
(busy waiting near 100 % CPU, semaphore near 0 %); pushed to GitHub.

**Commit:** `Day 1: OS sync tools, bounded buffer, rules with readers-writers lock`

**If you are late:** skip reading `bench_sync.py` in detail (just run it). Never skip
the tests.

---

## Day 2: the system layer and the engine

**Goal:** every Windows system call works on this laptop, and the console lockdown
freezes and closes Notepad, ejects a USB stick and blocks copy-paste.

**Files made today (10):** `config.py`, `core/system.py`, `tools/os_probe.py`,
`core/watchers.py`, `core/enforcer.py`, `core/logger.py`, `core/engine.py`,
`run_exam.py`, `tests/test_engine.py`, `tests/live_check.py`.

### Block A (2 h): the system calls on this PC
1. Copy `config.py`, `core/system.py`, `tools/os_probe.py`.
2. `python tools/os_probe.py`: processes found, this Python's path and start time,
   same session True, drives, clipboard number, admin.
3. `python tools/os_probe.py --freeze-test`: Character Map opens, does NOT react for
   5 s (frozen), reacts again, then closes. This proves NtSuspendProcess,
   NtResumeProcess and TerminateProcess work.
4. Fix anything that fails now (see `docs/ERRORS.md`), before going on.

### Block B (2 h): the engine
5. Copy `core/watchers.py`, `core/enforcer.py`, `core/logger.py`, `core/engine.py`.
6. Read them in this order: watchers (producers) -> enforcer (consumer) -> logger
   (second consumer) -> engine (wiring, start/stop order, allow_app lock order).

### Block C (2 h): run it
7. Copy `tests/test_engine.py`, `tests/live_check.py`, `run_exam.py`.
8. `python -m unittest discover -s tests -v`: 19 tests OK.
9. `python tests/live_check.py --yes`: PASS (Character Map frozen and closed, with a
   reaction time in ms).
10. Console exam: `python run_exam.py --seconds 120`. During it: press Win+R, type
    `notepad`, Enter (blocked); open an allowed app (VS Code: allowed); plug in a USB
    stick (ejected only if PowerShell runs as administrator, otherwise "could not
    open"); copy some text with Ctrl+C (clipboard emptied). Read the report at the end.
11. Ctrl+C test: start without `--seconds`, press Ctrl+C, type a wrong password (goes
    on), then `exam123` (stops).

### Block D (1.5 h): understand and save
12. Be able to explain: the snapshot diff, freeze-first, why consumers start first,
    the STOP item, why `allow_app` takes three locks in order, group commit.
13. `/finish-day`, then push.

**Done when:** os_probe OK and the freeze test works; 19 tests OK; live check PASS;
console exam blocked Notepad and printed the report.

**Commit:** `Day 2: system calls, watchers, enforcer, logger, console lockdown`

**If you are late:** test USB later (Day 3, Block B). Never skip the live check.

---

## Day 3: the teacher window, experiments, report

**Goal:** the finished app with its window, measured results, the report, the slides,
and a rehearsed demo.

**Files made today (2):** `main.py`, `tools/bench_engine.py`.

### Block A (2 h): the teacher window
1. Copy `main.py`, run `python main.py` (PowerShell as administrator for USB).
2. Window checklist (`docs/TESTING.md`, "Day 3"): start, block Notepad, allow a frozen
   app, close a frozen app, edit the lists during the exam, export CSV, stop with the
   password, close the window during an exam (password needed), second copy refused.

### Block B (1.5 h): experiments
3. Copy `tools/bench_engine.py`, run it (about 2 minutes): `results/bench_engine.txt`.
4. Reaction times (E6): start an exam in the window, open Notepad 10 times (Win+R,
   notepad, Enter; wait 3 s each time). Write down the 10 reaction times and the
   average from the report line. Export the CSV.

### Block C (2.5 h): the report
5. Follow the outline in `docs/REPORT.md`. Use YOUR numbers from `results/` and the
   CSV. Claude Code may draft sections; the student checks every sentence.

### Block D (2 h): slides, demo, submit
6. 10-12 slides (outline in `docs/REPORT.md`).
7. Rehearse the 5-minute demo twice; record a backup video of the demo.
8. Final push: code, `results/`, report, slides.

**Done when:** the window checklist passes; results saved; report and slides done;
demo rehearsed; final push.

**Commit:** `Day 3: teacher window, experiments, report and slides`

**If you are late:** shorten the report's background section; keep the experiments
and the Windows vs Linux table (they carry the marks).
