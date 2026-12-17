"""The OS layer: list processes, freeze or close them, find USB drives, watch the
clipboard. Each function is a thin wrapper around system calls (core/oscalls.py)."""
import ctypes
import os
import signal
import time

from core import oscalls as osc

if osc.IS_WINDOWS:
    from ctypes import wintypes

    # ----------------------------------------------------------------- processes
    def list_processes():
        """All running processes: {pid: (parent pid, program name in lower case)}."""
        snapshot = osc.CreateToolhelp32Snapshot(osc.TH32CS_SNAPPROCESS, 0)
        if snapshot == osc.INVALID_HANDLE_VALUE:
            raise ctypes.WinError(ctypes.get_last_error())
        # ^ Ask the kernel for a snapshot (a frozen copy) of the process list.
        processes = {}
        entry = osc.PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        try:
            more = osc.Process32FirstW(snapshot, ctypes.byref(entry))
            while more:
                processes[entry.th32ProcessID] = (entry.th32ParentProcessID,
                                                  entry.szExeFile.lower())
                more = osc.Process32NextW(snapshot, ctypes.byref(entry))
        finally:
            osc.CloseHandle(snapshot)
        return processes
        # ^ Read the snapshot row by row. dwSize must be set first (Windows
        #   checks it). The handle is always closed, even after an error.

    def process_details(pid):
        """Full path, start time and 'same session' of one process.
        Empty values if the process cannot be opened (or has ended)."""
        details = {"path": "", "start": 0.0, "same_session": False}
        handle = osc.OpenProcess(osc.PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return details
        # ^ Open the process with the smallest right ("limited information").
        try:
            buffer = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(len(buffer))
            if osc.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
                details["path"] = buffer.value
            # ^ The full path of the program, for example
            #   C:\Program Files\Google\Chrome\Application\chrome.exe
            created, ended, kernel, user = (wintypes.FILETIME() for _ in range(4))
            if osc.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(ended),
                                   ctypes.byref(kernel), ctypes.byref(user)):
                ticks = (created.dwHighDateTime << 32) | created.dwLowDateTime
                details["start"] = (ticks - osc.WINDOWS_EPOCH_OFFSET) / 10_000_000
            # ^ When the kernel created the process: 100-ns steps since 1601,
            #   changed into Unix seconds (like time.time()).
        finally:
            osc.CloseHandle(handle)
        theirs, ours = wintypes.DWORD(), wintypes.DWORD()
        if (osc.ProcessIdToSessionId(pid, ctypes.byref(theirs))
                and osc.ProcessIdToSessionId(os.getpid(), ctypes.byref(ours))):
            details["same_session"] = theirs.value == ours.value
        return details
        # ^ Only processes in OUR session are judged. Services (session 0)
        #   and other users' processes are never touched.

    def _with_process(pid, access, action):
        """Open a process with one access right, run action(handle), close it."""
        handle = osc.OpenProcess(access, False, pid)
        if not handle:
            return False
        try:
            return action(handle)
        finally:
            osc.CloseHandle(handle)
    # ^ OpenProcess fails if we are not allowed (for example, the program runs
    #   as administrator and we do not). Then the action is simply not done.

    def freeze(pid):
        """Suspend every thread of the process (it stops at once, but still exists)."""
        return _with_process(pid, osc.PROCESS_SUSPEND_RESUME,
                             lambda handle: osc.NtSuspendProcess(handle) == 0)

    def resume(pid):
        """Let a frozen process run again."""
        return _with_process(pid, osc.PROCESS_SUSPEND_RESUME,
                             lambda handle: osc.NtResumeProcess(handle) == 0)

    def kill(pid):
        """End the process for good (exit code 1)."""
        return _with_process(pid, osc.PROCESS_TERMINATE,
                             lambda handle: bool(osc.TerminateProcess(handle, 1)))
    # ^ lambda handle: ... is a tiny function that _with_process calls with the
    #   open handle. NtSuspendProcess / NtResumeProcess return 0 on success.

    # -------------------------------------------------------------------- drives
    def removable_drives():
        """Drive letters of removable drives (USB sticks, SD cards), e.g. {'E:'}."""
        mask = osc.GetLogicalDrives()
        drives = set()
        for i in range(26):
            if mask & (1 << i):
                letter = chr(ord("A") + i) + ":"
                if osc.GetDriveTypeW(letter + "\\") == osc.DRIVE_REMOVABLE:
                    drives.add(letter)
        return drives
        # ^ Bit 0 of the mask is A:, bit 1 is B:, bit 4 is E: and so on.
        #   USB hard disks report themselves as FIXED, so they are not seen.

    def eject_drive(drive):
        """Safely eject a removable drive. Returns (True/False, message)."""
        handle = osc.CreateFileW("\\\\.\\" + drive,
                                 osc.GENERIC_READ | osc.GENERIC_WRITE,
                                 osc.FILE_SHARE_READ | osc.FILE_SHARE_WRITE,
                                 None, osc.OPEN_EXISTING, 0, None)
        if handle == osc.INVALID_HANDLE_VALUE:
            return False, (f"could not open {drive} (error {ctypes.get_last_error()};"
                           " run as administrator to eject)")
        # ^ "\\.\E:" opens the whole drive (the volume), not a file on it.
        try:
            returned = wintypes.DWORD()

            def send(command, data=None, size=0):
                return osc.DeviceIoControl(handle, command, data, size, None, 0,
                                           ctypes.byref(returned), None)

            if not send(osc.FSCTL_LOCK_VOLUME):
                return False, ("files on it are open, so it was NOT ejected "
                               "(no data lost)")
            # ^ Lock first. If a file on the stick is open, the lock fails and
            #   we stop: we never pull a drive away from under an open file.
            send(osc.FSCTL_DISMOUNT_VOLUME)
            allow_removal = ctypes.c_ubyte(0)
            send(osc.IOCTL_STORAGE_MEDIA_REMOVAL, ctypes.byref(allow_removal), 1)
            if send(osc.IOCTL_STORAGE_EJECT_MEDIA):
                return True, "ejected (safe to remove)"
            return False, f"eject failed (error {ctypes.get_last_error()})"
            # ^ Dismount (the file system lets go), allow removal, then eject:
            #   the same steps as "Safely Remove Hardware".
        finally:
            osc.CloseHandle(handle)

    # ----------------------------------------------------------------- clipboard
    def clipboard_sequence():
        """A number that goes up by one every time the clipboard changes."""
        return osc.GetClipboardSequenceNumber()

    def clipboard_has_data():
        return osc.CountClipboardFormats() > 0

    def clear_clipboard():
        """Empty the clipboard. Tries a few times if another app has it open."""
        for _ in range(5):
            if osc.OpenClipboard(None):
                try:
                    return bool(osc.EmptyClipboard())
                finally:
                    osc.CloseClipboard()
            time.sleep(0.02)
        return False
    # ^ Only one program can open the clipboard at a time (mutual exclusion
    #   done by Windows), so if it is busy we wait 20 ms and try again.

    def is_admin():
        return bool(osc.IsUserAnAdmin())

else:
    # ------------------------------------------------- Linux versions (testing)
    _boot_time = None

    def _read_stat(pid):
        """Fields of /proc/<pid>/stat after the program name (which may hold spaces)."""
        with open(f"/proc/{pid}/stat", "rb") as f:
            data = f.read().decode(errors="replace")
        name = data[data.find("(") + 1:data.rfind(")")]
        return name, data[data.rfind(")") + 2:].split()
    # ^ Linux shows every process as a folder in /proc. The stat file holds
    #   "pid (name) state ppid ...". The name may contain spaces or brackets,
    #   so we cut at the LAST ")".

    def list_processes():
        processes = {}
        for entry in os.scandir("/proc"):
            if entry.name.isdigit():
                try:
                    name, fields = _read_stat(entry.name)
                    processes[int(entry.name)] = (int(fields[1]), name.lower())
                except (OSError, ValueError, IndexError):
                    continue
        return processes
        # ^ Folders with a number as name are processes. A process can end
        #   while we read it; then we simply skip it.

    def process_details(pid):
        global _boot_time
        details = {"path": "", "start": 0.0, "same_session": False}
        try:
            details["path"] = os.readlink(f"/proc/{pid}/exe")
            details["same_session"] = os.stat(f"/proc/{pid}").st_uid == os.getuid()
            if _boot_time is None:
                with open("/proc/uptime") as f:
                    _boot_time = time.time() - float(f.read().split()[0])
            ticks = int(_read_stat(pid)[1][19])
            details["start"] = _boot_time + ticks / os.sysconf("SC_CLK_TCK")
        except (OSError, ValueError, IndexError):
            pass
        return details
        # ^ The program path, "same user" instead of "same session", and the
        #   start time: boot time + clock ticks since boot (field 22 of stat).
        #   Boot time = now - uptime (seconds since boot, from /proc/uptime).

    def _send_signal(pid, sig):
        try:
            os.kill(pid, sig)
            return True
        except OSError:
            return False

    def freeze(pid):
        return _send_signal(pid, signal.SIGSTOP)

    def resume(pid):
        return _send_signal(pid, signal.SIGCONT)

    def kill(pid):
        return _send_signal(pid, signal.SIGKILL)
    # ^ On Linux, a signal does the job: SIGSTOP freezes, SIGCONT continues,
    #   SIGKILL ends the process. os.kill sends any signal (not only "kill").

    def removable_drives():
        drives = set()
        try:
            with open("/proc/mounts") as f:
                for line in f:
                    mount_point = line.split()[1]
                    if mount_point.startswith(("/media/", "/run/media/")):
                        drives.add(mount_point)
        except OSError:
            pass
        return drives
        # ^ USB sticks are mounted under /media or /run/media on Linux.

    def eject_drive(drive):
        return False, "ejecting is only built for Windows"

    def clipboard_sequence():
        return 0

    def clipboard_has_data():
        return False

    def clear_clipboard():
        return False
    # ^ Linux has no single clipboard API (it depends on X11 or Wayland), so
    #   the clipboard part only works on Windows.

    def is_admin():
        return os.geteuid() == 0
