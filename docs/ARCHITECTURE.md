# Architecture

## The big picture

```
                 Windows (kernel32, user32, ntdll, shell32)  -- system calls via ctypes
                   |  process snapshot      |  drives        |  clipboard
          +--------v-------+  +-------------v--+  +-----------v-------+
          | ProcessWatcher |  |   UsbWatcher   |  | ClipboardWatcher  |   PRODUCERS
          | 50/500 ms      |  |   500 ms       |  | 250 ms            |   (3 threads)
          +--------+-------+  +-------+--------+  +---------+---------+
                   +------------------+---------------------+
                                      | put(event)
                       +--------------v---------------+
                       | event buffer (64 slots)      |  bounded buffer:
                       | semaphores empty/full/mutex  |  empty, full, mutex
                       +--------------+---------------+
                                      | get()
                       +--------------v---------------+     reads (shared lock)
                       | Enforcer (CONSUMER thread)   |<--------------------- ExamRules
                       | freeze -> close, eject,      |  writer-priority     ^ writes
                       | empty clipboard              |  readers-writers     | (teacher)
                       +--------------+---------------+                      |
                                      | put(log entry)                    window
                       +--------------v---------------+
                       | log buffer (256 slots)       |  (the engine puts entries too)
                       +--------------+---------------+
                                      | get()
                       +--------------v---------------+
                       | Logger (2nd CONSUMER thread) |--> data/exam_log.db (SQLite)
                       | group commit (50 / 0.5 s)    |--> window (Qt signal) / console
                       +------------------------------+
```

## Threads

| Thread | File | Role |
|---|---|---|
| UI (main) thread | `main.py` / `run_exam.py` | Window or console; the teacher's actions; reads `report()` every 500 ms |
| process watcher | `core/watchers.py` | Snapshot diff: new PIDs -> events. Adaptive: 50 ms after activity, 500 ms after 5 calm s |
| usb watcher | `core/watchers.py` | New removable drive letters -> events (every 500 ms); a stick still there is sent again every 2 s, at most 5 tries (Windows may be busy with a new stick); the enforcer logs only the success or the last failed try |
| clipboard watcher | `core/watchers.py` | Clipboard sequence number changed and has data -> event (every 250 ms) |
| enforcer | `core/enforcer.py` | The ONLY thread that freezes/closes processes, ejects drives, empties the clipboard |
| logger | `core/logger.py` | The ONLY thread that writes SQLite; tells the window/console about each entry |

All watcher/enforcer/logger threads are `daemon=True`. Start order: logger, enforcer,
then watchers (consumers before producers). Stop order: watchers, then STOP into the
event buffer (enforcer ends), release frozen apps, STOP into the log buffer (logger ends).

## The two bounded buffers (`core/bounded_buffer.py`)

Ring of `size` slots, `put_index`, `get_index`, three OS semaphores:
`empty = Semaphore(size, size)`, `full = Semaphore(0, size)`, `mutex = Semaphore(1, 1)`.
`put(item, timeout)`: down(empty), mutex, store, up(full). `get(timeout)`: down(full),
mutex, take, up(empty). Stats: `count`, `high_water`, `total_put`, `full_timeouts`.
`STOP = "STOP"` ends a consumer. Watchers put with `timeout=0.2`; when the buffer stays
full they mark nothing as "known" and try again next check, so nothing is lost.

## Events (watchers -> enforcer)

```python
{"type": "process", "pid": 7412, "ppid": 5120, "name": "notepad.exe",
 "parent_name": "explorer.exe", "seen": 1765600000.12}
{"type": "usb", "name": "E:", "seen": ...}
{"type": "clipboard", "name": "", "seq": 1234, "seen": ...}
{"type": "error", "name": "clipboard watcher", "detail": "OSError: ...", "seen": ...}
```
A watcher whose check fails sends an "error" event (logged) and tries again next time;
if its `setup()` fails it reports the error and stops (it never runs without a baseline).

## Log entries (enforcer/engine -> logger)

`make_entry(kind, name, detail, reaction_ms=None, pid=None)` ->
`{"time", "kind", "name", "detail", "reaction_ms", "pid"}`.
Kinds: started, stopped, warning, allowed, blocked, failed, usb, clipboard, resumed,
error. `pid` is only used by the window (Allow / Close selected app).

## Database (`data/exam_log.db`)

```sql
CREATE TABLE IF NOT EXISTS log (id INTEGER PRIMARY KEY, session TEXT, time REAL,
  kind TEXT, name TEXT, detail TEXT, reaction_ms REAL)
```
`session` = start time of the exam ("YYYY-MM-DD HH:MM:SS"). One transaction per group
(50 entries or 0.5 s).

## Settings (`data/exam_config.json`, `config.py`)

`allowed` (list), `blocked` (list), `allow_children`, `block_unknown`, `close_blocked`,
`block_usb`, `block_clipboard` (bools), `scan_fast_ms` 50, `scan_slow_ms` 500, `calm_after_s` 5,
`password_salt`, `password_hash` (PBKDF2-SHA256, 200,000 rounds; default `exam123`).
Saved atomically: write `.new`, `fsync`, `os.replace`.

## Locks and their ranks (deadlock prevention)

| Rank | Lock | Type | Protects |
|---|---|---|---|
| 1 | `rules.lock` | `WriterPriorityRWLock` (4 semaphores) | allowed/blocked lists, options |
| 2 | `enforcer.frozen_lock` | `RankedLock` | `enforcer.frozen` {pid: name} |
| 3 | `stats.lock` | `RankedLock` | counters and reaction times |

`_order_take` (thread-local list) raises `RuntimeError` if a thread takes a lock whose
rank is not higher than every lock it holds. Nested uses: `engine.allow_app`
(1 -> 2 -> 3) and `engine.report` (1 -> 3). Inside each bounded buffer the three
semaphores are a separate, fixed protocol (empty/full before mutex).

## The policy (`core/policy.py`, first match wins)

1. our own PID -> IGNORE
2. name in `SAFE_SYSTEM` -> IGNORE
3. not in our session -> IGNORE
4. path could not be read -> IGNORE
5. name in allowed -> ALLOW
6. name in blocked -> BLOCK
7. path inside `C:\Windows` -> IGNORE
8. `allow_children` and parent approved (or parent's name allowed, never a SAFE_SYSTEM
   parent) -> ALLOW
9. `block_unknown` is off -> IGNORE (only the blocked list is used; the live check
   uses this so it can only touch its test app)
10. otherwise -> BLOCK

Plus: processes running before the start (baseline) are never judged; removable drives
already plugged in at the start ARE handled.

## Modules

| File | Day | Contents |
|---|---|---|
| `core/oscalls.py` | 1 | `declare()`, every Windows/Linux system call and constant |
| `core/sync.py` | 1 | `Semaphore`, `OsRWLock`, `WriterPriorityRWLock`, `RankedLock`, `SingleInstance`, lock order |
| `core/bounded_buffer.py` | 1 | `BoundedBuffer`, `STOP` |
| `core/policy.py` | 1 | `ALLOW/BLOCK/IGNORE`, `SAFE_SYSTEM`, `NewProcess`, `decide()` |
| `core/rules.py` | 1 | `ExamRules`: `load` (writer), `decide`, `option`, `snapshot` (readers) |
| `config.py` | 2 | paths, defaults, password hash, `load`, `save` |
| `core/system.py` | 2 | `list_processes`, `process_details`, `freeze`, `resume`, `kill`, `removable_drives`, `eject_drive`, clipboard, `is_admin` |
| `core/watchers.py` | 2 | `Watcher`, `ProcessWatcher`, `UsbWatcher`, `ClipboardWatcher` |
| `core/enforcer.py` | 2 | `make_entry`, `Stats`, `Enforcer` |
| `core/logger.py` | 2 | `Logger` (group commit) |
| `core/engine.py` | 2 | `ExamEngine`: start, stop, allow_app, close_app, report |
| `run_exam.py` | 2 | console version |
| `main.py` | 3 | teacher window (PySide6) |
| `tools/bench_sync.py` | 1 | E1, E2 |
| `tools/os_probe.py` | 2 | tries every OS call; `--freeze-test` |
| `tools/bench_engine.py` | 3 | E3, E4, E5 |

## System calls used

| Purpose | Windows (DLL) | Linux equivalent |
|---|---|---|
| Counting semaphore | `CreateSemaphoreW`, `WaitForSingleObject`, `ReleaseSemaphore`, `CloseHandle` (kernel32) | `sem_init`, `sem_wait`, `sem_timedwait`, `sem_post` |
| Reader-writer lock | `InitializeSRWLock`, `Acquire/ReleaseSRWLockShared`, `Acquire/ReleaseSRWLockExclusive` | `pthread_rwlock_init/rdlock/wrlock/unlock` |
| One copy only | `CreateMutexW` + `ERROR_ALREADY_EXISTS` | `flock(LOCK_EX or LOCK_NB)` |
| List processes | `CreateToolhelp32Snapshot`, `Process32FirstW`, `Process32NextW` | read `/proc/<pid>/stat` |
| Process details | `OpenProcess`, `QueryFullProcessImageNameW`, `GetProcessTimes`, `ProcessIdToSessionId` | `readlink /proc/<pid>/exe`, stat uid, starttime + uptime |
| Freeze / unfreeze | `NtSuspendProcess`, `NtResumeProcess` (ntdll) | `kill(pid, SIGSTOP / SIGCONT)` |
| Close | `TerminateProcess` | `kill(pid, SIGKILL)` |
| Drives | `GetLogicalDrives`, `GetDriveTypeW`, `CreateFileW`, `DeviceIoControl` (lock, dismount, allow removal, eject) | `/proc/mounts` (no eject) |
| Clipboard | `GetClipboardSequenceNumber`, `CountClipboardFormats`, `OpenClipboard`, `EmptyClipboard`, `CloseClipboard` (user32) | none (depends on X11/Wayland) |
| Admin | `IsUserAnAdmin` (shell32) | `geteuid() == 0` |
| Durable writes | `FlushFileBuffers` (inside SQLite commit, `os.fsync`) | `fsync` |
