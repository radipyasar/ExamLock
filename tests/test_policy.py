"""Tests for the decisions of core/policy.py (no real processes are used)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.policy import ALLOW, BLOCK, IGNORE, NewProcess, decide  # noqa: E402

ALLOWED = {"code.exe", "python.exe"}
BLOCKED = {"notepad.exe", "chrome.exe"}
APPS = r"C:\Program Files\App"
# ^ Small lists used by every test below.


def verdict(name, path=None, parent="explorer.exe", approved=False, session=True,
            children=True, pid=12345, unknown=True):
    proc = NewProcess(pid=pid, name=name, parent_name=parent,
                      parent_approved=approved,
                      path=path if path is not None else APPS + "\\" + name,
                      same_session=session)
    return decide(proc, ALLOWED, BLOCKED, children, unknown)[0]
# ^ A helper: build one pretend process and return only the verdict.


class PolicyTests(unittest.TestCase):

    def test_safety_rules_come_first(self):
        self.assertEqual(verdict("svchost.exe"), IGNORE)
        self.assertEqual(verdict("explorer.exe"), IGNORE)
        self.assertEqual(verdict("game.exe", session=False), IGNORE)
        self.assertEqual(verdict("game.exe", path=""), IGNORE)
        self.assertEqual(verdict("game.exe", pid=os.getpid()), IGNORE)
    # ^ System processes, other sessions, unreadable processes and the app
    #   itself are always ignored.

    def test_the_two_lists(self):
        self.assertEqual(verdict("Code.exe"), ALLOW)
        self.assertEqual(verdict("notepad.exe"), BLOCK)
        self.assertEqual(verdict("game.exe"), BLOCK)
        self.assertEqual(verdict("game.exe", unknown=False), IGNORE)
        self.assertEqual(verdict("notepad.exe", unknown=False), BLOCK)
    # ^ Names are compared in lower case. Anything not allowed is blocked,
    #   unless "block unknown apps" is off: then only the blocked list counts.

    def test_windows_folder(self):
        self.assertEqual(verdict("cmd.exe", path=r"C:\Windows\System32\cmd.exe"),
                         IGNORE)
        self.assertEqual(verdict("notepad.exe",
                                 path=r"C:\Windows\System32\notepad.exe"), BLOCK)
    # ^ Programs in C:\Windows are left alone unless they are in the blocked list.

    def test_children_of_allowed_apps(self):
        self.assertEqual(verdict("helper.exe", parent="code.exe"), ALLOW)
        self.assertEqual(verdict("helper.exe", parent="other.exe", approved=True),
                         ALLOW)
        self.assertEqual(verdict("helper.exe", parent="code.exe", children=False),
                         BLOCK)
        self.assertEqual(verdict("chrome.exe", parent="code.exe"), BLOCK)
    # ^ A child of an allowed app is allowed (when the option is on), but the
    #   blocked list still wins: Chrome started from VS Code is blocked.

    def test_explorer_is_never_an_allowed_parent(self):
        allowed = ALLOWED | {"explorer.exe"}
        proc = NewProcess(pid=1, name="game.exe", parent_name="explorer.exe",
                          path=APPS + r"\game.exe")
        self.assertEqual(decide(proc, allowed, BLOCKED, True)[0], BLOCK)
    # ^ Even if someone adds explorer.exe to the allowed list, apps opened from
    #   the Start menu are not allowed through it.


if __name__ == "__main__":
    unittest.main(verbosity=2)
