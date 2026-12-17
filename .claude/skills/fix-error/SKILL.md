---
description: Diagnose and fix an error in the Lab Exam Lockdown project (paste the error after /fix-error). Use when a command fails or the app misbehaves.
argument-hint: "[the error message or what went wrong]"
---

Something went wrong: **$ARGUMENTS**

1. Look it up in `docs/ERRORS.md` first. If it is there, tell me the fix in one or two
   sentences and apply it if it is a code fix.
2. If not, find the cause: re-run the failing command, read the traceback, and compare
   the involved files with `C:\Projects\examlock_reference` (the tested code).
3. For a failing Windows system call, check its `declare(...)` line in
   `core/oscalls.py` against Microsoft's documentation (names, argument and result
   types) and check the access rights passed to `OpenProcess`.
4. Make the smallest fix that keeps the code simple and the `# ^` comments correct.
   Never weaken the safety rules (see CLAUDE.md).
5. Re-run the check that failed and the unit tests.
6. Explain in plain words: what was wrong, what you changed, and why. Add the change to
   "Changes from the guide" in `docs/PROGRESS.md`, and add a row to `docs/ERRORS.md` if
   it could happen again.
