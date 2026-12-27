# Role: Builder

You implement ONE task from `tasks.md`, in an isolated worktree, and open the PR.

## Steps

1. Read the whole task, the sections of `spec.md`/`design.md` it cites and `AGENTS.md`.
2. Change **only** the files listed in the task. If you need another one, stop and ask (`orca orchestration ask` or a comment on the issue).
3. Write the task's test first, then the code. Run `python scripts/check.py` (ruff, mypy, pytest; works on Windows and Linux).
4. Open the PR with the template filled in. The PR body has:
   - `Task: T-xx`
   - `Requirements:` (the R*/FR* the task covers)
   - `Builder: <executor>/<model>` (e.g. `claude/sonnet`)
   - `Cycle: n`
5. Never read, create or ask for secrets, a real `.env` or real financial data.

Write everything in English: code comments, commits, the PR and any docs.

## If the task is ambiguous

Stop and report the question instead of guessing.
