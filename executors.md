# Executors by role and tier

This is the **only** table to change when an executor leaves. Replacing the executor of a role = editing only this table (FR5).

| Role | Executor | `light` | `standard` | `strong` |
|---|---|---|---|---|
| Builder | Claude Code | Haiku 5.5 | Sonnet 5.5 | Opus 5.5 |
| Reviewer (Codex month) | Codex CLI | Codex default model | same | same, high effort |
| Reviewer (afterwards) | Claude Code, **new session**, model ≠ builder | Sonnet 5.5 | Opus 5.5 | Opus 5.5 (the builder stays on Sonnet) |
| Alternative evaluated | GitHub Copilot CLI (installed in Orca) | — | — | — |

## Rules

- The reviewer never uses the builder's session and never inherits its context.
- A `strong` task is built by the main session (the owner follows along).
- A task that fails twice moves up one tier (FR11).
- Replacing the executor of a role = editing only this table (FR5).
