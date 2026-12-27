<!-- fabrica: vX.Y.Z -->
# Rules common to every product of the factory

## Rules you NEVER break

1. Never read, create, print or ask for secrets, a real `.env`, credentials or real user data.
2. Do not turn off or loosen gates, security/isolation tests or permissions.
3. Do not change acceptance tests to make them pass: change the spec first.
4. Logs never contain personal or financial data.
5. Change only the files listed in the task. If you need another one, stop and ask.
6. One task per PR, with `Task:`, `Builder:` and `Cycle:` filled in.

## SDD flow

- Specs live in `specs/<feature>/` (`spec.md`, `design.md`, `tasks.md`).
- Commits and the PR reference `T-xx` (task) and `R*` (requirement).
- Everything is written in English: docs, code comments, commits, PRs and issues.
