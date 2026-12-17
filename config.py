"""Exam settings and the teacher password, saved in data/exam_config.json."""
import hashlib
import hmac
import json
import os
import secrets

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, "data")
CONFIG_PATH = os.path.join(DATA_DIR, "exam_config.json")
DB_PATH = os.path.join(DATA_DIR, "exam_log.db")
DEFAULT_PASSWORD = "exam123"
# ^ All paths are built from the project folder, so the app works from
#   anywhere. data/ is not uploaded to GitHub (see .gitignore).

if os.name == "nt":
    ALLOWED = ["code.exe", "python.exe", "pythonw.exe", "py.exe",
               "windowsterminal.exe", "openconsole.exe", "powershell.exe",
               "pwsh.exe",
               "claude.exe", "node.exe", "git.exe", "bash.exe"]
    # ^ Allowed apps: VS Code, Python and the terminals. The last four are
    #   for development with Claude Code; remove them for a real exam.
    BLOCKED = ["chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "brave.exe",
               "discord.exe", "telegram.exe", "whatsapp.exe", "notepad.exe",
               "charmap.exe", "mspaint.exe", "snippingtool.exe", "calc.exe",
               "calculatorapp.exe", "wordpad.exe", "write.exe", "taskmgr.exe"]
    # ^ Always blocked, even when an allowed app starts them: browsers, chat
    #   apps, small Windows tools, and Task Manager (a student could use it
    #   to close the lockdown). notepad.exe is our test app.
else:
    ALLOWED = ["bash", "sh", "python3", "python", "code"]
    BLOCKED = ["sleep", "firefox", "chrome", "gedit"]
    # ^ Linux lists, only for testing on Linux. 'sleep' is the Linux test app.

DEFAULTS = {
    "allowed": ALLOWED,
    "blocked": BLOCKED,
    "allow_children": True,
    "block_unknown": True,
    "close_blocked": True,
    "block_usb": True,
    "block_clipboard": True,
    "scan_fast_ms": 50,
    "scan_slow_ms": 500,
    "calm_after_s": 5,
}
# ^ allow_children: apps started by an allowed app are allowed too.
#   block_unknown: block every app that is not allowed (False = only the
#   blocked list is used). close_blocked: close blocked apps (False = keep
#   them frozen until the
#   teacher decides). scan_*: the process watcher checks every 50 ms when
#   things are happening and every 500 ms when it has been calm for 5 s.


def hash_password(password, salt):
    """A slow, salted hash (PBKDF2 with SHA-256), so the password is never stored."""
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000).hex()
# ^ 200,000 rounds make guessing slow. The salt (random bytes) makes the same
#   password give a different hash on every computer.


def set_password(settings, password):
    salt = secrets.token_bytes(16)
    settings["password_salt"] = salt.hex()
    settings["password_hash"] = hash_password(password, salt)


def check_password(settings, password):
    salt = bytes.fromhex(settings["password_salt"])
    return hmac.compare_digest(hash_password(password, salt), settings["password_hash"])
# ^ compare_digest compares in constant time, so the time taken does not
#   give away how much of the password was right.


def load():
    """Read the settings. Missing values get their defaults."""
    settings = {}
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                settings = json.load(f)
        except (OSError, ValueError):
            settings = {}
    # ^ A broken or missing file is not fatal: we start from the defaults.
    for key, value in DEFAULTS.items():
        settings.setdefault(key, list(value) if isinstance(value, list) else value)
    if "password_hash" not in settings:
        set_password(settings, DEFAULT_PASSWORD)
        save(settings)
    return settings
    # ^ The first time, the default password is set and the file is written.


def save(settings):
    """Write the settings safely: to a new file first, then swap it in."""
    os.makedirs(DATA_DIR, exist_ok=True)
    new_path = CONFIG_PATH + ".new"
    with open(new_path, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(new_path, CONFIG_PATH)
    # ^ fsync forces the data onto the disk. os.replace swaps the files in one
    #   step (atomic), so a crash can never leave a half-written settings file.
