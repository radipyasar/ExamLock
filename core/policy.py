"""Decides what happens to each NEW process: allow, block or ignore.
The safety rules come first, so Windows itself is never touched."""
import os
from dataclasses import dataclass

ALLOW, BLOCK, IGNORE = "allow", "block", "ignore"

SAFE_SYSTEM = {
    "system", "registry", "smss.exe", "csrss.exe", "wininit.exe", "winlogon.exe",
    "services.exe", "lsass.exe", "svchost.exe", "fontdrvhost.exe", "dwm.exe",
    "explorer.exe", "sihost.exe", "taskhostw.exe", "ctfmon.exe", "conhost.exe",
    "runtimebroker.exe", "dllhost.exe", "searchhost.exe", "searchapp.exe",
    "searchindexer.exe", "searchprotocolhost.exe", "searchfilterhost.exe",
    "startmenuexperiencehost.exe", "shellexperiencehost.exe", "textinputhost.exe",
    "applicationframehost.exe", "lockapp.exe", "logonui.exe", "userinit.exe",
    "consent.exe", "audiodg.exe", "wmiprvse.exe", "backgroundtaskhost.exe",
    "smartscreen.exe", "securityhealthsystray.exe", "securityhealthservice.exe",
    "msedgewebview2.exe", "widgets.exe", "widgetservice.exe", "werfault.exe",
    "spoolsv.exe", "msmpeng.exe", "nissrv.exe", "systemsettings.exe",
}
# ^ Parts of Windows that must never be frozen or closed, whatever the lists
#   say. (msedgewebview2.exe is in here because the Start menu and Widgets
#   use it.) A teacher cannot block these by mistake.

WINDOWS_DIR = os.environ.get("SystemRoot", r"C:\Windows").lower().rstrip("\\") + "\\"
# ^ Usually "c:\windows\". Programs inside it are part of Windows.


@dataclass
class NewProcess:
    """What we know about one new process when we judge it."""
    pid: int
    name: str
    parent_name: str = ""
    parent_approved: bool = False
    path: str = ""
    same_session: bool = True
# ^ A dataclass is a small class that only holds values. parent_approved is
#   True when WE allowed the parent process earlier in this exam.


def in_windows_folder(path):
    return path.lower().startswith(WINDOWS_DIR)


def decide(proc, allowed, blocked, allow_children, block_unknown=True):
    """Return (verdict, reason) for one new process. The rules are checked
    from top to bottom, and the first rule that matches decides."""
    name = proc.name.lower()
    if proc.pid == os.getpid():
        return IGNORE, "this app itself"
    if name in SAFE_SYSTEM:
        return IGNORE, "Windows system process"
    if not proc.same_session:
        return IGNORE, "another user or a service"
    if not proc.path:
        return IGNORE, "its details could not be read"
    # ^ Safety first: never ourselves, never core Windows processes, never
    #   another user or a service, and never a process we cannot even read.
    if name in allowed:
        return ALLOW, "in the allowed list"
    if name in blocked:
        return BLOCK, "in the always-blocked list"
    # ^ The teacher's two lists. The allowed list wins if a name is in both.
    if in_windows_folder(proc.path):
        return IGNORE, "part of Windows"
    # ^ Other programs inside C:\Windows (cmd.exe, helpers) are left alone,
    #   unless the teacher put them in the blocked list above.
    parent_ok = proc.parent_approved or (proc.parent_name in allowed
                                         and proc.parent_name not in SAFE_SYSTEM)
    if allow_children and parent_ok:
        return ALLOW, f"started by {proc.parent_name or 'an allowed app'}"
    # ^ The process tree: an app started BY an allowed app (for example a
    #   helper of VS Code) is allowed too. explorer.exe never counts as an
    #   allowed parent, because everything you open from the Start menu or
    #   the desktop is started by explorer.
    if not block_unknown:
        return IGNORE, "in neither list (blocking unknown apps is off)"
    return BLOCK, "not in the allowed list"
    # ^ Normally every other app is blocked. With block_unknown off, only the
    #   blocked list is used (the live check uses this, so it can never touch
    #   anything but its test app).
