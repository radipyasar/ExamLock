# Testing

## Unit tests (safe: no real program is touched)

Run from the project folder: `python -m unittest discover -s tests -v`

| File | Tests | What they prove |
|---|---|---|
| `tests/test_sync.py` (Day 1) | 10 | semaphore count/timeout/wake-up; buffer FIFO, full timeout, 4 producers + 3 consumers pass 2000 items with none lost or doubled; both RW locks never let a writer in with anyone else; writer priority (writer waits < 0.5 s while 4 readers read nonstop); lock order caught; second copy detected |
| `tests/test_policy.py` (Day 1) | 5 | safety rules first; the two lists (and "block unknown apps" off = only the blocked list); Windows folder; children of allowed apps (blocked list still wins); explorer never an allowed parent |
| `tests/test_engine.py` (Day 2) | 4 | full exam with a FAKE OS (3 blocked, 1 allowed child, Windows ignored, USB ejected, copy blocked once, baseline untouched, log saved); frozen apps wait for the teacher, allow_app unfreezes, stop() unfreezes the rest; a failing system call is logged as an error and the watcher keeps working; 200 processes through 64 slots, each blocked once |

Expected: 15 tests on Day 1, 19 from Day 2. All must say OK.

## Live checks (real programs; ask first, save your work)

| Command | Expected |
|---|---|
| `python tools/os_probe.py` | about 150-300 processes; this Python's full path; start time a few seconds ago; same session True; drives; clipboard number; admin yes/no |
| `python tools/os_probe.py --freeze-test` | Character Map opens; for 5 s it does not react (cannot even be moved/redrawn properly); then it reacts; then it closes. Printed: frozen True, unfrozen True, closed True |
| `python tests/live_check.py --yes` | `PASS: charmap.exe was frozen and closed NNN ms after it started.` (It turns "block unknown apps" off, so only Character Map can be touched.) |

## Day 2 console checklist (`python run_exam.py --seconds 120`)

This is a real exam: every new app that is not allowed is closed, including updaters
that start by themselves. Save your work and close other apps first.

- [ ] Starts with "STARTED ... exam started (administrator: yes/no)"
- [ ] Win+R, `notepad`, Enter: Notepad flashes or does not appear; "BLOCKED notepad.exe ... frozen, then closed [NNN ms]"
- [ ] Open VS Code's terminal and run `python --version`: allowed (no BLOCKED line)
- [ ] Start any other app (e.g. Paint, Spotify, a game): BLOCKED, "not in the allowed list"
- [ ] Ctrl+C on some text: "CLIPBOARD copy blocked: clipboard emptied"; Ctrl+V pastes nothing
- [ ] USB stick: as administrator "USB E: ejected (safe to remove)"; not admin: "could not open E: ..."
- [ ] Report at the end: blocked count, reaction average, buffers, commits
- [ ] Without `--seconds`: Ctrl+C asks the password; wrong one goes on; `exam123` stops

## Day 3 window checklist (`python main.py`)

- [ ] Title shows NOT RUNNING; Administrator yes/no in the top right
- [ ] Start exam: status turns red with a running clock; log shows "started"
- [ ] Notepad -> red "blocked" row with a reaction time
- [ ] Untick "Close blocked apps", open Notepad: "frozen (the teacher can allow or close it)"; Notepad does not react
- [ ] Select that row -> "Allow selected app": Notepad reacts again; notepad.exe moves to the allowed list
- [ ] Open another blocked app frozen -> "Close selected app": it closes
- [ ] Add a name to the blocked list during the exam: the next start of that app is blocked (writer lock, "Rule changes" goes up)
- [ ] Export log (CSV): file in `data/`, opens in Excel
- [ ] Stop exam: password asked; wrong password = keeps running
- [ ] Close the window during an exam: password asked; wrong = window stays
- [ ] Start a second `python main.py`: "already running" message
- [ ] Task Manager (Ctrl+Shift+Esc) during the exam: blocked when the app runs as administrator; "failed ... could NOT freeze it" when not

## Expected numbers (from the Linux test PC; yours will differ, that is fine)

- E1: busy waiting about 100 % CPU, semaphore about 0.2 %
- E2: Linux OS lock starved the writer (1 write in 3 s); writer-priority 57 writes,
  1.4 ms average wait. On Windows the SRW lock may behave differently: write down
  what YOU get (CO3 comparison).
- E3: fixed 50 ms 2.3 % CPU / 21 ms delay; fixed 500 ms 0.24 % / 221 ms; adaptive
  1.0 % / 76 ms (with a burst every 10 s; calmer exams get closer to 0.24 %)
- E4: 500 entries: 326 ms with a commit per entry, 16 ms in groups of 50
- E5: snapshot of 73 processes 0.58 ms (Windows has more processes: expect a few ms)
- E6 / live check reaction: 10-400 ms (depends on when the next check comes)
