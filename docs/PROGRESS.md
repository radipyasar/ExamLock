# Progress

**Current day:** Day 3 (Days 1 and 2 done on 2026-12-18; left for the student: the
Ctrl+C password check, the USB test (planned for Day 3 Block B), and the Git push)

## Day 1: setup and the synchronization tools
- [x] Block A: folder, venv, PySide6, reference unzipped, Claude Code set up
      (Git + GitHub: the student does it; repo https://github.com/radipyasar/ExamLock)
- [x] Block B: oscalls, sync, bounded_buffer copied; `check_setup.py` all OK (30 system calls)
- [x] Block C: policy, rules, tests copied; 15 tests OK; `results/bench_sync.txt`
- [ ] Block D: understood; pushed (summary PDF on the Desktop; push by the student)

## Day 2: the system layer and the engine
- [x] Block A: config, system, os_probe; os_probe OK (298 processes, snapshot 7.6 ms);
      freeze test OK (frozen True, unfrozen True, closed True)
- [x] Block B: watchers, enforcer, logger, engine copied (summary PDF on the Desktop)
- [x] Block C: 19 tests OK; live check PASS (charmap frozen and closed in 40 ms);
      console exam: Notepad blocked (56 ms), copy blocked, 20 new chrome.exe blocked
      (avg 114 ms), report printed. USB not tested yet (no stick, not admin): Day 3 B.
      Ctrl+C + password check: the student runs it in a real terminal (needs typing).
- [ ] Block D: understood; pushed (push by the student)

## Day 3: the teacher window, experiments, report
- [ ] Block A: main.py; window checklist passed
- [ ] Block B: `results/bench_engine.txt`; 10 reaction times; CSV exported
- [ ] Block C: report written
- [ ] Block D: slides, demo rehearsed, backup video, final push

## My results (fill in)
- E1 busy waiting CPU: 98.6 %   semaphore CPU: 0.0 %
  (busy waiting also slowed the producer: 3.33 s instead of 2.08 s;
  delay 0.06 ms busy vs 0.21 ms semaphore)
- E2 writer wait, OS lock: avg 46.3 ms, longest 1326.5 ms (31 writes in 3 s);
  writer-priority: avg 2.4 ms, longest 3.6 ms (55 writes)
- E3 CPU: fixed 50 ms ___ %, fixed 500 ms ___ %, adaptive ___ %;
  delay: ___ / ___ / ___ ms
- E4 500 entries: group size 1 ___ ms, group size 50 ___ ms
- E5 one check: snapshot ___ ms; details of all processes ___ ms
- E6 Notepad reaction (10 runs): average ___ ms, fastest ___ ms, slowest ___ ms

## Changes from the guide
(none yet; write here every change made to the reference code, and why)

## Notes
- The reference code is unzipped at `C:\Projects\ExamLock_code\day01..day03`
  (the docs say `C:\Projects\examlock_reference`). Files are copied from there.
- `py -3.14` is ambiguous on this laptop (Anaconda also has a 3.14), so the venv was
  made with `py -V:3.14-64 -m venv .venv` (home = pythoncore-3.14-64, Python 3.14.7).
- Day 1 code: all 13 files are byte-identical to the reference (no code changes).
- Day 2 code: all 23 files are byte-identical to the reference (no code changes); every
  Windows system call worked on this laptop the first time.
- Console exam 1 (90 s): Chrome was already open, so it was left alone, but its NEW
  helper processes (chrome.exe) were blocked: 20 times, average 114 ms, 9-446 ms.
  Process checks: 524 in 90 s, busy 7.1 s in total (about 13.6 ms per check on Windows).
- Console exam 2 (25 s): notepad.exe (started with Start-Process) blocked in 56 ms;
  Set-Clipboard copy emptied; powershell.exe / bash.exe allowed, sleep.exe allowed as a
  child of bash.exe. Log DB rows match the reports (25 and 12 entries).
