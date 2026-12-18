# Known errors and fixes

| What you see | Why | Fix |
|---|---|---|
| `running scripts is disabled on this system` (Activate.ps1) | PowerShell's execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, answer Y, open a new terminal |
| Prompt shows `(base)` | Anaconda's base env is active | `conda deactivate`, then activate `.venv` |
| `py` is not recognized | Python launcher missing | Use the full path, e.g. `& "$env:LOCALAPPDATA\Programs\Python\Python314\python.exe" -m venv .venv` |
| `ModuleNotFoundError: No module named 'core'` | Started from `tests/` or `tools/`, or the file was moved | Run from the project folder: `python tests/test_sync.py` |
| `ModuleNotFoundError: No module named 'PySide6'` | venv not active, or not installed | Activate `.venv`; `pip install -r requirements.txt` |
| `check_setup.py`: "a system call is missing: function 'X' not found" | A name in `core/oscalls.py` is misspelled or not in that DLL | Compare the name with Microsoft's docs (exact spelling, W suffix) |
| `OSError: [WinError 6] The handle is invalid` | A HANDLE was cut to 32 bits (missing argtypes/restype) or used after CloseHandle | Check the `declare(...)` line of that function |
| `OSError: [WinError 298] Too many posts were made to a semaphore` | `signal()` called more often than `wait()` | A bug in buffer/RW-lock code: compare with the reference |
| os_probe: path empty, start time 1970 | `OpenProcess` failed for that PID | Normal for protected system processes; for our own PID it must work |
| Freeze test: "frozen: False" | `OpenProcess(PROCESS_SUSPEND_RESUME)` denied | The app runs as admin (elevated) and you don't: run PowerShell as administrator, or test with charmap |
| Live check FAIL, charmap never blocked | Policy decided ALLOW/IGNORE | Look at the printed log; make sure `charmap.exe` is in the blocked list (the check sets it) and not in the allowed list |
| Notepad is not blocked on Windows 11 | New Notepad is a Store app; its process is `Notepad.exe` in `C:\Program Files\WindowsApps\...` | Names are compared in lower case, so `notepad.exe` matches; check the log line for its real name and add that name to the blocked list |
| "failed ... could NOT freeze it" | The app runs as administrator (e.g. Task Manager) and the lockdown does not | Run the lockdown from an administrator PowerShell |
| USB: "could not open E: (error 5 ...)" | Access denied: opening a whole volume needs admin | Run as administrator |
| USB: "files on it are open, so it was NOT ejected" | `FSCTL_LOCK_VOLUME` failed 5 times in about 8 s: a file or Explorer window on the stick is open (the first seconds after plugging in, when Windows scans the stick, are covered by the retries) | Close files/Explorer on the stick, then unplug and plug it in again; by design we never force it |
| Clipboard not emptied | Another app held the clipboard 5 times in a row | Rare; copy again |
| Window: `This plugin does not support...` / no window | Remote desktop/offscreen environment | Run on the laptop's own screen |
| "already running" but nothing is running | A crashed copy still holds the named mutex | Close leftover `python.exe` in Task Manager (when no exam runs), then start again |
| SQLite `database is locked` | Something else (DB Browser) holds the file in a write transaction | Close the other program |
| Antivirus warns about python.exe | Behaviour scan sees process suspension | Allow the project folder in Windows Security (exclusions) |
| `git push` rejected | Remote has commits you don't have | `git pull --rebase` then `git push` (in Git Bash) |
| Claude Code: `claude` is not recognized | Install folder not in PATH | Add `%USERPROFILE%\.local\bin` to the User PATH, open a new terminal |
