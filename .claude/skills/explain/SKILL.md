---
description: Explain a Lab Exam Lockdown file, function or OS idea for the CSE323 viva in simple words (e.g. /explain core/sync.py, /explain writer priority). Use when the student asks to explain part of the project.
argument-hint: "[file, function or topic]"
---

Explain **$ARGUMENTS** for my CSE323 viva.

- Start with ONE plain sentence: what it is and why Lab Exam Lockdown needs it.
- Then short bullet points in simple words: how it works, which system calls it uses,
  which OS idea it shows (system calls, processes/threads, semaphores, producer-
  consumer, readers-writers, deadlock prevention, polling vs events, durable writes,
  Windows vs Linux), and which course outcome (CO1, CO2, CO3) and which experiment
  (E1-E6) it belongs to.
- If it is a file or function, walk through its most important lines with line
  numbers. Use the `# ^` comments in the code.
- End with 2-3 questions an examiner could ask about it, each with a short answer.
- Use `docs/ARCHITECTURE.md` and `docs/REPORT.md`. Do not change any code.
