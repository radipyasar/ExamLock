# Lab Exam Lockdown

Turning any Windows PC into a locked exam PC with system calls, implementing the
classical synchronization problems.

Term project for **CSE323 Operating System Design** (North South University).

A teacher starts an exam on a lab PC. From then on only the allowed apps can run.
Any other app that starts is **frozen at once** (one system call stops all its
threads) and then **closed**. USB sticks are **ejected**, copy and paste is
**blocked**, and every action is saved in SQLite and shown live in the teacher's
window, together with the reaction time (from "the app started" to "the app was
frozen").

## Youtube Link

<a href="https://youtu.be/xaEI1ehhjyE"><img src="https://img.youtube.com/vi/xaEI1ehhjyE/maxresdefault.jpg" width="400" alt="Watch the demo video"></a>

## Operating system concepts

- **System calls** with `ctypes`, straight into `kernel32.dll`, `user32.dll`,
  `ntdll.dll` and `shell32.dll`: process snapshot (`CreateToolhelp32Snapshot`),
  `OpenProcess`, `NtSuspendProcess`, `TerminateProcess`, `GetProcessTimes`,
  `GetLogicalDrives`, `DeviceIoControl` (eject), the clipboard, kernel semaphores
  (`CreateSemaphoreW`, `WaitForSingleObject`), SRW locks and a named mutex.
- **Producer-consumer**: three watcher threads produce events into a bounded
  buffer (three semaphores: empty, full, mutex); the enforcer consumes them and
  produces log entries into a second buffer; the logger consumes those.
- **Readers-writers**: the exam rules are read for every event and changed by the
  teacher. A writer-priority lock built from semaphores is compared with the
  OS's own reader-writer lock.
- **Deadlock prevention**: every lock has a rank (rules 1, frozen list 2,
  stats 3) and locks are only taken in rising order; a wrong order is caught.
- **Optimization**: adaptive checking (fast after activity, slow when calm),
  snapshot diff (expensive details only for new processes), freeze first,
  group commit of the log. Each one is measured (`tools/bench_*.py`).

## Run (Windows, PowerShell, in the project folder)

```powershell
.venv\Scripts\Activate.ps1
python check_setup.py                      # Day 1: is everything installed?
python -m unittest discover -s tests -v    # all unit tests (no real apps touched)
python tools/bench_sync.py                 # Day 1 experiments (E1, E2)
python run_exam.py --seconds 60            # Day 2: console lockdown for 60 s
python tests/live_check.py --yes           # Day 2: live check with a real app
python main.py                             # Day 3: the teacher window
python tools/bench_engine.py               # Day 3 experiments (E3, E4, E5)
```

The default teacher password is `exam123` (change it in the window).
Run PowerShell **as administrator** to eject USB drives and to stop apps that
run as administrator (such as Task Manager).

## Challenges faced in the project

- **Testing an app that freezes and closes programs, safely.** One mistake could
  freeze part of Windows or my own editor. Fix: safety rules checked before the
  teacher's lists (Windows, services, other users and apps open before the start
  are never touched), every frozen app unfrozen at the end, the engine tested first
  with a fake OS, and every console exam given a time limit (`--seconds`).
- **Catching new apps fast without wasting CPU.** Windows has no simple event for
  "a new process started" without admin rights, and one process snapshot takes
  about 9 ms here. Fix: a snapshot diff (details only for new processes) and
  adaptive checking (50 ms after activity, 500 ms when calm).
- **The teacher's rule change could be kept waiting.** The rules are read for every
  event, so readers can starve the writer. Fix: a writer-priority readers-writers
  lock built from four semaphores.
- **Three shared locks and the risk of deadlock.** Fix: every lock has a rank and is
  only taken in rising order; a wrong order raises an error at once.
- **The USB stick was not ejected on the first try.** Right after plugging in,
  Windows (Defender, AutoPlay, the indexer) keeps files on it open, so the volume
  lock is refused. Fix: try again every 2 s (at most 5 tries) quietly, and show the
  teacher only one line per stick.
- **The live log could not be read in Windows dark mode.** Qt drew white text on
  the light row colours. Fix: the rows and the report box always use dark text.
- **Chrome kept appearing in the log.** Chrome and Edge keep running in the
  background and start new helper processes, which are blocked (correctly). Fix:
  close the browsers fully before an exam.

## Optimizations of the project

All measured on a Windows 11 laptop (about 280 processes running).

| # | Optimization | Compared with | Result |
|---|---|---|---|
| E1 | Threads sleep on kernel semaphores | Busy waiting | 0.0 % CPU instead of 98.6 % |
| E2 | Writer-priority reader-writer lock | Windows SRW lock | Teacher waits at most 3.6 ms instead of 1326 ms |
| E3 | Adaptive checking (50 / 500 ms) | Fixed 50 ms checking | 8.9 % CPU instead of 20.9 % (57 % less) |
| E4 | Group commit (50 log entries per commit) | One commit per entry | 500 entries in 43 ms instead of 1373 ms (32x faster) |
| E5 | Snapshot diff (details only for new processes) | Details for all processes | 9.4 ms per check instead of 21.3 ms |
| E6 | Freeze first, then close | - | Blocked app frozen in 54 ms on average (fastest 7 ms) |

Full numbers: `results/bench_sync.txt`, `results/bench_engine.txt` and
`results/e6_exam_2026-12-19_04-38-06.csv`.

## Safety

Apps that were already open when the exam started are never touched. Windows
system processes, services, other users' processes and programs inside
`C:\Windows` (unless blocked by name) are never touched either. Frozen apps are
always unfrozen when the exam stops.
