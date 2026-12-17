"""Every system call the project uses, declared once with ctypes (Windows and Linux)."""
import ctypes
import os

IS_WINDOWS = os.name == "nt"
# ^ True on Windows. Windows is the main platform. The Linux part lets the
#   same project run (and be tested) on Linux too.


def declare(library, name, result_type, *argument_types):
    """Find one function in a system library and tell ctypes its C types."""
    function = getattr(library, name)
    function.restype = result_type
    function.argtypes = argument_types
    return function
# ^ ctypes calls C functions inside system libraries (DLLs) directly.
#   It must know the C type of every argument and of the result; without
#   this, 64-bit handles and pointers could be cut down to 32 bits.


if IS_WINDOWS:
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    ntdll = ctypes.WinDLL("ntdll")
    shell32 = ctypes.WinDLL("shell32")
    # ^ The Windows system libraries: kernel32 (processes, waiting, drives),
    #   user32 (clipboard), ntdll (the native layer just above the kernel)
    #   and shell32 (the admin check). use_last_error=True saves the Windows
    #   error code of each call, so ctypes.get_last_error() can read it.

    HANDLE, DWORD, BOOL, LONG = (wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL,
                                 wintypes.LONG)
    INFINITE = 0xFFFFFFFF
    WAIT_OBJECT_0 = 0x0
    WAIT_TIMEOUT = 0x102
    ERROR_ALREADY_EXISTS = 183
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
    # ^ Short names for the C types, and constants from the Windows headers.
    #   A HANDLE is a number that points to an object inside the kernel.

    # ---------------------------------------------------- synchronization (Day 1)
    CreateSemaphoreW = declare(kernel32, "CreateSemaphoreW", HANDLE,
                               ctypes.c_void_p, LONG, LONG, wintypes.LPCWSTR)
    ReleaseSemaphore = declare(kernel32, "ReleaseSemaphore", BOOL,
                               HANDLE, LONG, ctypes.POINTER(LONG))
    WaitForSingleObject = declare(kernel32, "WaitForSingleObject", DWORD,
                                  HANDLE, DWORD)
    CreateMutexW = declare(kernel32, "CreateMutexW", HANDLE,
                           ctypes.c_void_p, BOOL, wintypes.LPCWSTR)
    CloseHandle = declare(kernel32, "CloseHandle", BOOL, HANDLE)
    # ^ Kernel semaphores and mutexes. WaitForSingleObject blocks the thread
    #   inside the kernel until the object is free (no CPU is used meanwhile).

    InitializeSRWLock = declare(kernel32, "InitializeSRWLock", None, ctypes.c_void_p)
    AcquireSRWLockShared = declare(kernel32, "AcquireSRWLockShared", None,
                                   ctypes.c_void_p)
    ReleaseSRWLockShared = declare(kernel32, "ReleaseSRWLockShared", None,
                                   ctypes.c_void_p)
    AcquireSRWLockExclusive = declare(kernel32, "AcquireSRWLockExclusive", None,
                                      ctypes.c_void_p)
    ReleaseSRWLockExclusive = declare(kernel32, "ReleaseSRWLockExclusive", None,
                                      ctypes.c_void_p)
    # ^ The Slim Reader/Writer lock of Windows: many readers OR one writer.

    # ---------------------------------------------------------- processes (Day 2)
    TH32CS_SNAPPROCESS = 0x2
    PROCESS_TERMINATE = 0x0001
    PROCESS_SUSPEND_RESUME = 0x0800
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    WINDOWS_EPOCH_OFFSET = 116444736000000000
    # ^ Access rights we ask for when we open a process, and the number of
    #   100-nanosecond steps between 1601 (Windows time) and 1970 (Unix time).

    class PROCESSENTRY32W(ctypes.Structure):
        """One row of the process list, exactly as Windows fills it."""
        _fields_ = [("dwSize", DWORD), ("cntUsage", DWORD),
                    ("th32ProcessID", DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", DWORD), ("cntThreads", DWORD),
                    ("th32ParentProcessID", DWORD), ("pcPriClassBase", LONG),
                    ("dwFlags", DWORD), ("szExeFile", wintypes.WCHAR * 260)]
    # ^ The C structure PROCESSENTRY32W rebuilt in Python, field by field and
    #   in the same order. We use th32ProcessID (PID), th32ParentProcessID
    #   (the parent's PID) and szExeFile (the program's file name).

    CreateToolhelp32Snapshot = declare(kernel32, "CreateToolhelp32Snapshot", HANDLE,
                                       DWORD, DWORD)
    Process32FirstW = declare(kernel32, "Process32FirstW", BOOL,
                              HANDLE, ctypes.POINTER(PROCESSENTRY32W))
    Process32NextW = declare(kernel32, "Process32NextW", BOOL,
                             HANDLE, ctypes.POINTER(PROCESSENTRY32W))
    # ^ Take a snapshot of all running processes, then read it row by row.

    OpenProcess = declare(kernel32, "OpenProcess", HANDLE, DWORD, BOOL, DWORD)
    TerminateProcess = declare(kernel32, "TerminateProcess", BOOL,
                               HANDLE, wintypes.UINT)
    QueryFullProcessImageNameW = declare(kernel32, "QueryFullProcessImageNameW",
                                         BOOL, HANDLE, DWORD, wintypes.LPWSTR,
                                         ctypes.POINTER(DWORD))
    GetProcessTimes = declare(kernel32, "GetProcessTimes", BOOL, HANDLE,
                              ctypes.POINTER(wintypes.FILETIME),
                              ctypes.POINTER(wintypes.FILETIME),
                              ctypes.POINTER(wintypes.FILETIME),
                              ctypes.POINTER(wintypes.FILETIME))
    ProcessIdToSessionId = declare(kernel32, "ProcessIdToSessionId", BOOL,
                                   DWORD, ctypes.POINTER(DWORD))
    # ^ Open one process by its PID; read its full path, its start time and
    #   its session (each logged-in user has a session; services use 0);
    #   close it for good with TerminateProcess.

    NtSuspendProcess = declare(ntdll, "NtSuspendProcess", LONG, HANDLE)
    NtResumeProcess = declare(ntdll, "NtResumeProcess", LONG, HANDLE)
    # ^ Freeze or unfreeze ALL threads of a process in one call. These live in
    #   ntdll (the native API). They return 0 (STATUS_SUCCESS) when they work.

    # ------------------------------------------------------------- drives (Day 2)
    DRIVE_REMOVABLE = 2
    GENERIC_READ = 0x80000000
    GENERIC_WRITE = 0x40000000
    FILE_SHARE_READ = 0x1
    FILE_SHARE_WRITE = 0x2
    OPEN_EXISTING = 3
    FSCTL_LOCK_VOLUME = 0x00090018
    FSCTL_DISMOUNT_VOLUME = 0x00090020
    IOCTL_STORAGE_MEDIA_REMOVAL = 0x002D4804
    IOCTL_STORAGE_EJECT_MEDIA = 0x002D4808
    # ^ Constants for drives. The FSCTL / IOCTL numbers are commands that
    #   DeviceIoControl sends to the file system or to the storage driver.

    GetLogicalDrives = declare(kernel32, "GetLogicalDrives", DWORD)
    GetDriveTypeW = declare(kernel32, "GetDriveTypeW", wintypes.UINT,
                            wintypes.LPCWSTR)
    CreateFileW = declare(kernel32, "CreateFileW", HANDLE, wintypes.LPCWSTR, DWORD,
                          DWORD, ctypes.c_void_p, DWORD, DWORD, HANDLE)
    DeviceIoControl = declare(kernel32, "DeviceIoControl", BOOL, HANDLE, DWORD,
                              ctypes.c_void_p, DWORD, ctypes.c_void_p, DWORD,
                              ctypes.POINTER(DWORD), ctypes.c_void_p)
    # ^ GetLogicalDrives gives one bit per drive letter (bit 0 = A:).
    #   GetDriveTypeW says what a drive is (removable, fixed, network...).
    #   CreateFileW opens a whole drive (\\.\E:), and DeviceIoControl sends
    #   it commands: lock, dismount, allow removal, eject.

    # ---------------------------------------------------------- clipboard (Day 2)
    GetClipboardSequenceNumber = declare(user32, "GetClipboardSequenceNumber", DWORD)
    CountClipboardFormats = declare(user32, "CountClipboardFormats", ctypes.c_int)
    OpenClipboard = declare(user32, "OpenClipboard", BOOL, wintypes.HWND)
    EmptyClipboard = declare(user32, "EmptyClipboard", BOOL)
    CloseClipboard = declare(user32, "CloseClipboard", BOOL)
    # ^ The sequence number goes up by one every time something is copied.
    #   CountClipboardFormats is 0 when the clipboard is empty.

    IsUserAnAdmin = declare(shell32, "IsUserAnAdmin", BOOL)
    # ^ True when the app runs as administrator (needed to eject USB drives
    #   and to stop programs that run as administrator).

else:
    libc = ctypes.CDLL(None, use_errno=True)
    # ^ On Linux the C library (glibc) is already loaded into Python.
    #   use_errno=True saves errno, so ctypes.get_errno() can read it.

    class sem_t(ctypes.Structure):
        """Memory for one POSIX semaphore (32 bytes on 64-bit Linux)."""
        _fields_ = [("opaque", ctypes.c_long * 4)]

    class pthread_rwlock_t(ctypes.Structure):
        """Memory for one POSIX reader-writer lock (56 bytes on 64-bit Linux)."""
        _fields_ = [("opaque", ctypes.c_long * 7)]

    class timespec(ctypes.Structure):
        """A point in time: whole seconds plus nanoseconds."""
        _fields_ = [("tv_sec", ctypes.c_long), ("tv_nsec", ctypes.c_long)]
    # ^ On Linux these objects live in OUR memory; the kernel is only asked
    #   for help (with a futex call) when a thread really has to sleep.

    sem_p = ctypes.POINTER(sem_t)
    rw_p = ctypes.POINTER(pthread_rwlock_t)
    sem_init = declare(libc, "sem_init", ctypes.c_int, sem_p, ctypes.c_int,
                       ctypes.c_uint)
    sem_wait = declare(libc, "sem_wait", ctypes.c_int, sem_p)
    sem_timedwait = declare(libc, "sem_timedwait", ctypes.c_int, sem_p,
                            ctypes.POINTER(timespec))
    sem_post = declare(libc, "sem_post", ctypes.c_int, sem_p)
    sem_destroy = declare(libc, "sem_destroy", ctypes.c_int, sem_p)
    pthread_rwlock_init = declare(libc, "pthread_rwlock_init", ctypes.c_int, rw_p,
                                  ctypes.c_void_p)
    pthread_rwlock_rdlock = declare(libc, "pthread_rwlock_rdlock", ctypes.c_int, rw_p)
    pthread_rwlock_wrlock = declare(libc, "pthread_rwlock_wrlock", ctypes.c_int, rw_p)
    pthread_rwlock_unlock = declare(libc, "pthread_rwlock_unlock", ctypes.c_int, rw_p)
    # ^ The POSIX versions of the same tools: semaphores (sem_*) and the
    #   reader-writer lock (pthread_rwlock_*). They return 0 when they work.
