# Lab Exam Lockdown

Term project for **CSE323 Operating System Design** (North South University).

A teacher starts an exam on a lab PC. From then on only the allowed apps can run.
Any other app that starts is **frozen at once** (one system call stops all its
threads) and then **closed**. USB sticks are **ejected**, copy and paste is
**blocked**, and every action is saved in SQLite and shown live in the teacher's
window, together with the reaction time (from "the app started" to "the app was
frozen").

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

## Safety

Apps that were already open when the exam started are never touched. Windows
system processes, services, other users' processes and programs inside
`C:\Windows` (unless blocked by name) are never touched either. Frozen apps are
always unfrozen when the exam stops.
