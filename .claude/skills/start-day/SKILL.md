---
description: Start one day of the Lab Exam Lockdown 3-day plan - copy that day's files from the reference, explain them, run the checks. Use when the student types /start-day.
argument-hint: "[day number: 1, 2 or 3]"
disable-model-invocation: true
---

We are starting **Day $ARGUMENTS** of the Lab Exam Lockdown plan.

1. Read `docs/PROGRESS.md`. If an earlier day is not finished, tell me and ask whether
   to finish it first.
2. Read the Day $ARGUMENTS section of `docs/PLAN.md` (its blocks, file list, steps and
   "Done when" checks) and the parts of `docs/ARCHITECTURE.md` it touches.
3. Tell me in simple words, in 3-5 short bullet points: today's goal, the files, and
   what "done" looks like. Remind me of the time budget of each block.
4. Work block by block, in the plan's order. At the end of each block, stop, list
   what the student must do by hand (Git, clicking, USB stick, reading), and wait
   until the student says "next". For each file of today, copy it EXACTLY
   from `C:\Projects\examlock_reference\day0$ARGUMENTS\` into the project (same
   relative path). Never rewrite it from memory; never copy files of a later day.
   If the reference folder is missing, stop and tell me how to unzip
   `examlock_code.zip` there. Copying through a shell command (`cp` in Git Bash,
   `Copy-Item` in PowerShell) is fine and keeps the file exactly the same.
5. After each file (or small group of files), explain its most important lines in a
   few plain bullet points (I must explain them in my viva), then run the checks that
   the plan lists for that point.
6. Safety: ask me before running anything that starts the lockdown (`run_exam.py`,
   `main.py`, `tests/live_check.py`, `tools/os_probe.py --freeze-test`), and always use
   `--seconds` with `run_exam.py`. Never kill processes yourself.
7. Do not commit or push. At the end, tell me to run `/finish-day`.
