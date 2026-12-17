---
description: Run the Lab Exam Lockdown checks for the current day (unit tests, compile check, the day's "Done when" list) and report what passed and what failed.
disable-model-invocation: true
---

Check the project:

1. Read `docs/PROGRESS.md` to see which day we are on.
2. Run `python -m unittest discover -s tests -v` from the project folder (15 tests are
   expected on Day 1, 19 from Day 2).
3. Run `python -m py_compile` on every .py file to catch syntax errors.
4. Go through the "Done when" list of the current day in `docs/PLAN.md`. Run the
   checks that are safe to run yourself (`check_setup.py`, `tools/os_probe.py` without
   `--freeze-test`, the benchmarks). For the ones that start the lockdown or need my
   hands (clicking, USB stick, Ctrl+C), list them for me to do.
5. Compare the project with `C:\Projects\examlock_reference\dayNN` for today's files
   and tell me about any difference.
6. Report in simple words: what passed, what failed, and the fix for each failure
   (see `docs/ERRORS.md`). Do not change code without telling me what and why.
