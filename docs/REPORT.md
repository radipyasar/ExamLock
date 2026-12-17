# Report, slides, demo and viva

## 1. How the project meets the faculty's rules

| Rule | Where it is in Lab Exam Lockdown |
|---|---|
| **System calls must be used** | 30 Windows system calls through `ctypes`, declared in `core/oscalls.py`: process snapshot, OpenProcess, NtSuspendProcess / NtResumeProcess, TerminateProcess, GetProcessTimes, ProcessIdToSessionId, GetLogicalDrives, GetDriveTypeW, CreateFileW + DeviceIoControl (eject), clipboard calls, CreateSemaphoreW, WaitForSingleObject, ReleaseSemaphore, SRW locks, CreateMutexW, IsUserAnAdmin |
| **Core OS concepts** | processes and threads, the process tree (parent PID), sessions, synchronization (semaphores, mutex, reader-writer locks), producer-consumer (two bounded buffers), readers-writers (writer priority), deadlock prevention (lock ranks), mutual exclusion between processes (named mutex), polling vs events, durable writes (fsync / group commit) |
| **Optimization of existing things in a current OS** | Windows 11's own lockdown tools (Assigned Access kiosk mode, AppLocker / Smart App Control, Group Policy for USB) are slow to set up, need a special account or edition, and give the teacher no live view. We make the same job instant (seconds to start, live rule changes) and light, and we measure each optimization: semaphores vs busy waiting (E1), writer priority vs the OS lock (E2), adaptive vs fixed checking (E3), group commit (E4), snapshot diff (E5), freeze-first reaction time (E6) |

## 2. Course outcomes

| CO | Where it is shown |
|---|---|
| **CO1** (judge which OS constructs to use in a resource-constrained system) | Blocking waits on semaphores instead of busy waiting (E1); writer-priority readers-writers lock for rules read on every event (E2); adaptive checking (E3); group commit (E4); cheap snapshot for all + details only for new PIDs (E5); freeze first (one call stops all threads) then close (E6); fixed lock order to prevent deadlock; bounded buffers limit memory |
| **CO2** (a system that uses the OS's system-level API to reach hardware, and analyzes the data) | Direct system calls with ctypes; DeviceIoControl talks to the USB storage driver; the clipboard service; process start times from the kernel; every action and reaction time logged to SQLite, exported to CSV and analyzed (E6) |
| **CO3** (compare OS designs on current platforms) | The same code has a Windows and a Linux half: kernel semaphore objects vs futex-based sem_t; SRW lock vs pthread rwlock (E2 behaves differently); Toolhelp snapshot vs /proc; NtSuspendProcess vs SIGSTOP; sessions vs user IDs; named mutex vs flock (table in section 5) |

## 3. Experiments

| # | What | How | Record |
|---|---|---|---|
| E1 | Waiting for work: busy waiting vs semaphore | `python tools/bench_sync.py` | CPU % of each consumer; average delay |
| E2 | Writer wait: OS reader-writer lock vs writer-priority lock (6 nonstop readers) | same run | writes done, average and longest wait |
| E3 | Checking for new processes: fixed 50 ms, fixed 500 ms, adaptive 50/500 | `python tools/bench_engine.py` | checks, CPU busy %, average and longest delay |
| E4 | Log writing: commit per entry vs groups of 50 (500 entries) | same run | total ms, commits, ms per entry |
| E5 | Cost of one check: snapshot of all processes vs details of all | same run | ms each |
| E6 | End-to-end reaction: Notepad opened 10 times during an exam | window (or `run_exam.py`) + Export CSV | 10 reaction times, average, fastest, slowest |

Results on the Linux test PC (for comparison; use YOUR Windows numbers in the report):

| | Result |
|---|---|
| E1 | busy waiting 99.7 % CPU (and it slowed the producer: 2.53 s instead of 2.02 s); semaphore 0.2 % |
| E2 | Linux OS lock: 1 write in 3 s (writer starved, 3001 ms wait); writer-priority: 57 writes, 1.4 ms average, 2.2 ms longest |
| E3 | fixed 50: 2.29 % CPU, 21 ms average delay; fixed 500: 0.24 %, 221 ms; adaptive: 1.00 %, 76 ms (burst every 10 s) |
| E4 | 326 ms (500 commits) vs 16 ms (10 commits): about 20 times faster |
| E5 | snapshot of 73 processes 0.58 ms; details of all 73: 0.4 ms (Windows: OpenProcess per process is much dearer) |

Discussion points: E1 shows why every waiting thread in the app sleeps in the kernel.
E2 shows why the teacher's changes need writer priority (an exam reads the rules for
every event). E3 is a trade-off: adaptive gets most of the speed of fast checking at a
fraction of its CPU, and the calmer the exam, the closer its CPU gets to the slow line.
E4: each commit forces data to the disk (fsync / FlushFileBuffers), so batching wins.
E6: reaction = time until the next check + handling; the first app after a calm period
waits for the slow check, later ones are caught fast.

## 4. Report outline (10-12 pages)

1. **Introduction** (0.5 p): cheating in computer-lab exams; what the teacher needs.
2. **Existing Windows features and their limits** (1 p): Assigned Access, AppLocker /
   Smart App Control, Group Policy USB rules; setup time, editions, no live view.
3. **Objectives** (0.5 p): the faculty's rules (system calls, core concepts, optimization).
4. **Background** (1.5 p): system calls and ctypes; processes, threads, sessions;
   semaphores; producer-consumer; readers-writers; deadlock and its four conditions.
5. **Design** (2 p): architecture diagram; threads; the two buffers; locks and ranks;
   the policy rules; safety rules.
6. **Implementation** (2 p): system call table; short code excerpts (Semaphore.wait,
   BoundedBuffer.put/get, WriterPriorityRWLock, Enforcer.block, allow_app).
7. **Optimization and experiments** (2 p): E1-E6 tables and discussion.
8. **Windows vs Linux** (1 p): the table below, plus your E2 result on Windows.
9. **Testing** (0.5 p): 19 unit tests, live checks, checklists.
10. **Limitations and future work** (0.5 p): see section 7.
11. **Conclusion** (0.5 p). References.

## 5. Windows vs Linux (CO3)

| Topic | Windows | Linux |
|---|---|---|
| Semaphore | Kernel object (`CreateSemaphoreW`), used through a HANDLE; every wait is a system call | `sem_t` lives in the process's memory; the kernel (futex) is called only when a thread must sleep or wake |
| Reader-writer lock | SRW lock: one pointer in size, no promise about order (fairness) | `pthread_rwlock`: default prefers readers, so writers can starve (E2) |
| Process list | Toolhelp snapshot API (a frozen copy) | The `/proc` file system: each process is a folder of text files |
| Freeze / continue | `NtSuspendProcess` / `NtResumeProcess` (native API, suspends every thread) | `SIGSTOP` / `SIGCONT` signals (SIGSTOP cannot be caught or ignored) |
| Close | `TerminateProcess` | `SIGKILL` |
| Who owns a process | Sessions (services in session 0; each logged-in user one session) | User IDs (uid) |
| Start time | `GetProcessTimes`: 100 ns units since 1601 | `starttime` in clock ticks since boot (10 ms steps) |
| One copy only | Named mutex in the object namespace (`Local\...`) | `flock` on a lock file |
| USB | Drive letters; `DeviceIoControl` eject | Mount points under `/media`; `umount` / udisks |
| Clipboard | An OS service in user32 with a sequence number | No OS-wide API (X11 or Wayland decides) |

## 6. Slides (10-12)

1. Title (project, course, name)
2. The problem: cheating in lab exams, and why Windows' own tools are slow to use
3. What Lab Exam Lockdown does (freeze, close, eject, block copy, live log)
4. Architecture (the diagram: watchers -> buffer -> enforcer -> buffer -> logger)
5. System calls used (table)
6. Producer-consumer: the bounded buffer and its three semaphores
7. Readers-writers with writer priority, and deadlock prevention with lock ranks
8. Safety rules (never touch Windows, services, other users, apps open before start)
9. Optimization results (E1-E6, one chart or table)
10. Windows vs Linux
11. Demo
12. Limitations, future work, conclusion

## 7. Limitations and future work

- Checking is polling (every 50/500 ms). Event-driven process notifications (WMI
  `Win32_ProcessStartTrace` or ETW) need administrator rights and COM; future work.
- An app runs for a few milliseconds before it is frozen; AppLocker/WDAC can stop it
  before it starts (but needs Enterprise/Education and Group Policy).
- Admin rights are needed to eject USB drives and to stop admin apps (Task Manager).
- USB hard disks report themselves as fixed drives, so they are not ejected.
- Windows clipboard history (Win+V) and Ctrl+Alt+Del are outside a normal app's reach.
- A determined student with admin rights could stop the lockdown; a real lab would run
  students as standard users.

## 8. Demo script (5 minutes)

1. (0:00) One sentence: what it does. PowerShell as administrator, `python main.py`.
2. (0:30) Show the lists and options. Start exam: red status, clock.
3. (1:00) Win+R `notepad`: blocked row with its reaction time.
4. (1:30) VS Code (allowed). In its terminal: `start chrome` -> blocked (the blocked
   list beats "started by an allowed app"). `python --version` -> allowed.
5. (2:30) Untick "Close blocked apps", open Notepad: frozen. "Allow selected app" ->
   it runs again (a writer on the rules; three locks in rank order).
6. (3:15) Plug in the USB stick: ejected. Copy text: clipboard emptied.
7. (3:45) Ctrl+Shift+Esc: Task Manager blocked. Point at the report line.
8. (4:15) Stop exam (password). Export CSV. Show `results/` (E1-E5) for 10 seconds.
9. (4:45) Wrap up: system calls, concepts, optimization.

## 9. Viva questions (short answers)

1. **What is a system call, and how does Python make one here?** A request from a
   program to the kernel. ctypes calls the C function in the DLL (e.g. NtSuspendProcess
   in ntdll), which switches into kernel mode.
2. **Why freeze before closing?** One call stops every thread at once, so the app cannot
   even draw its window; closing can then happen (or the teacher decides).
3. **The three semaphores of the buffer?** empty = free slots (producers wait on it),
   full = filled slots (consumers wait on it), mutex = one thread in the slots at a time.
4. **Buffer full?** The producer sleeps up to 0.2 s, then gives up for now and tries
   again at its next check; the PID is not marked known, so nothing is lost.
5. **Why not busy waiting?** It burns a whole CPU core (E1: 99.7 % vs 0.2 %) and even
   slowed the producer down.
6. **Readers and writers here?** Readers: the enforcer (every event) and the window.
   Writer: the teacher changing lists/options.
7. **Why writer priority?** Readers come all the time; without it the teacher's change
   could wait (E2: the Linux OS lock starved the writer for 3 s).
8. **Why semaphores, not mutexes, in that lock?** The last reader releases `resource`,
   which the first reader took: a different thread. A mutex must be released by its
   owner; a semaphore need not.
9. **What is deadlock?** Threads waiting for each other forever. Four conditions:
   mutual exclusion, hold and wait, no preemption, circular wait.
10. **How do you prevent it?** Ranks: rules 1, frozen list 2, stats 3; always taken in
    rising order, so no circular wait. A wrong order raises an error at once.
11. **Where are several locks held together?** `allow_app` (1 -> 2 -> 3) and
    `report` (1 -> 3).
12. **Why leave apps open before the start alone?** They may hold unsaved work; the
    teacher gets a warning for blocked ones instead.
13. **How do you never break Windows?** SAFE_SYSTEM names, same session only, unreadable
    processes ignored, C:\Windows ignored unless blocked by name, explorer never an
    allowed parent, frozen apps always unfrozen at the end.
14. **Adaptive checking?** 50 ms after a new process, 500 ms after 5 calm seconds: most
    of the speed for much less CPU (E3).
15. **Why not events instead of polling?** WMI/ETW process events need admin rights and
    COM; polling a cheap snapshot is simple and, with adaptive timing, light.
16. **Snapshot diff?** One snapshot of all PIDs; compare with the known set; expensive
    details only for new PIDs (E5).
17. **Group commit?** Each commit forces the data to disk; 50 entries per commit is
    about 20 times faster (E4).
18. **Reaction time?** Kernel creation time (GetProcessTimes) to the moment after
    NtSuspendProcess returned.
19. **What is a HANDLE? Why close it?** A number pointing to a kernel object; open
    handles keep kernel memory in use, so we always close them (finally).
20. **How does the window get entries from the logger thread?** A Qt signal; Qt queues
    it to the UI thread, the only thread allowed to change widgets.
