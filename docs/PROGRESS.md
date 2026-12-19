# Progress

**Current day:** Day 3 (Days 1 and 2 done on 2026-12-18 and pushed; the Ctrl+C
password check and the USB test are done too)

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
      (avg 114 ms), report printed. USB (2026-12-19, admin, 60 s exam): first plug-in
      "files on it are open, so it was NOT ejected" (Windows/Defender/Explorer still busy
      with the new stick: lock refused, by design no force); after re-plugging it:
      "E: ejected (safe to remove)". snippingtool.exe blocked twice (221 ms, 56 ms).
      Ctrl+C + password check: done by the student on 2026-12-18, worked (wrong
      password = exam goes on; exam123 = stops and prints the report).
- [ ] Block D: understood; pushed (push by the student)

## Day 3: the teacher window, experiments, report
- [x] Block A: main.py; window checklist passed (2026-12-19, admin): start/clock,
      10x Notepad blocked, frozen Notepad allowed + unfrozen, frozen apps closed,
      blocked-list change during the exam (mspaint, rule changes 6), Task Manager
      blocked (admin), copy blocked, second copy refused, stop + close-window
      passwords; at the end "2 frozen app(s) unfrozen". (Dark-mode fix: change 2.)
- [x] Block B: `results/bench_engine.txt`; 10 reaction times;
      `results/e6_exam_2026-12-19_04-38-06.csv` (written from the database, same
      format as the Export button; the button exports only the newest exam)
- [ ] Block C: report written
      (done so far: `docs/App_Test_Report.pdf`, a 9-page test report, also on the
      Desktop; the full project report from docs/REPORT.md is still to write.
      W14 "Export log (CSV)" confirmed on 2026-12-19 19:43:
      `data/exam_2026-12-19_04-48-31.csv`, header + 5 rows = the database; all test
      cases in the test report now PASS)
- [ ] Block D: slides, demo rehearsed, backup video, final push

## My results (fill in)
- E1 busy waiting CPU: 98.6 %   semaphore CPU: 0.0 %
  (busy waiting also slowed the producer: 3.33 s instead of 2.08 s;
  delay 0.06 ms busy vs 0.21 ms semaphore)
- E2 writer wait, OS lock: avg 46.3 ms, longest 1326.5 ms (31 writes in 3 s);
  writer-priority: avg 2.4 ms, longest 3.6 ms (55 writes)
- E3 CPU busy: fixed 50 ms 20.92 %, fixed 500 ms 2.67 %, adaptive 8.92 %;
  delay average: 37 / 270 / 107 ms; longest 55 / 492 / 490 ms (9 test processes each)
  (Windows: 50 ms checking costs ~21 % of a core vs 2.3 % on the Linux test PC,
  because one snapshot is ~9 ms; adaptive cuts it by more than half)
- E4 500 entries: group size 1 1373 ms (500 commits), group size 50 43 ms
  (10 commits): about 32 times faster
- E5 one check: snapshot of 279 processes 9.43 ms; details of all 279: 11.9 ms
- E6 Notepad reaction (10 runs): average 53.9 ms, fastest 7 ms, slowest 130 ms
  (66, 68, 32, 45, 55, 7, 130, 24, 56, 56; median 55 ms; window exam 2026-12-19
  04:38, admin, Win+R notepad about 3 s apart)
  Also seen: frozen Notepad 304 ms, charmap 499 ms, mspaint 342 ms, taskmgr 80/9 ms
  (these came after calm periods, so the 500 ms check was active)

## Changes from the guide
1. **USB eject is tried again** (2026-12-19; `core/watchers.py` UsbWatcher,
   `core/enforcer.py` on_usb + `usb_done`).
   - Found in the Windows USB test: right after a stick is plugged in, Windows
     (Defender scan, AutoPlay, indexer) keeps files on it open, so the first
     `FSCTL_LOCK_VOLUME` fails ("files on it are open, so it was NOT ejected"). The
     reference tried only once, so the stick stayed usable until it was unplugged.
   - Now: a stick that is still there is sent again every 2 s, at most 5 tries
     (about 8 s). Failed tries are silent; the teacher sees ONE line per stick
     (ejected, or the warning after the 5th try). `usb_done` stops a second line if
     the drive letter stays visible after a successful eject. Re-plugging = new round.
   - Checked: 19 unit tests OK; a fake-stick check (fails twice then ejects; always
     fails = 5 tries and one warning; letter stays = no second line; re-plug = one
     new warning) all PASS. Real USB test repeated by the student (admin, 60 s exam,
     plugged in once): one line "E: ejected (safe to remove)", no warning before it,
     report "USB drives: 1". PASS.
2. **Dark text in the log rows and the report box** (2026-12-19; `main.py` add_row
   `item.setForeground(...)` and the report style `color: #1F2328`).
   - Found on Windows 11 in dark mode: Qt follows the dark theme and draws text in
     white, but the rows and the report box have light colours, so the log could
     hardly be read. (The reference was only tested in light mode on Linux.)
   - Now these always get dark text (#1F2328): readable in light and dark mode.
   - Checked: the window rendered with a dark palette and test rows; all readable.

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
