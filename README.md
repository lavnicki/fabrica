# fabrica

A software factory run by AI agents. One agent builds, another one (a different tool or a different model, always in a new session) reviews, and automatic CI gates decide whether the PR can go in. The human writes and approves the specs, keeps the secrets and sets the autonomy level.

The first product is [`app-financas`](https://github.com/lavnicki/app-financas), live since 2026-12-23.

## How it works

```mermaid
flowchart LR
    S[spec, design and tasks<br/>approved by the owner] --> I[Issue]
    I --> B[Builder<br/>own worktree]
    B -- PR --> R[Reviewer<br/>different tool or model,<br/>new session]
    R -- requests changes<br/>up to 3 cycles --> B
    R -- report --> G{Gates<br/>G1 to G4}
    G -- with a delegated owner --> K[merge-check] --> M[Merge]
    G -- without delegation:<br/>owner or auto-merge --> M
    M --> D[Canary deploy<br/>G5]
    R --> L[LEARNINGS]
    L -. becomes a checklist item or a test .-> R
```

| Gate | What it guarantees |
|---|---|
| G1 | Tests, lint and types are green |
| G2 | Contract tests for the data connector, with fictitious data only. As a complement, `scan-sensitive` looks for real CPF, CNPJ (Brazilian personal and company tax IDs), card numbers and e-mails |
| G3 | An approved report on the current commit, by an executor or model different from the builder |
| G4 | PR of up to 400 lines |
| G5 | Deploy with a smoke test before it receives traffic |
| G6 | Up to 3 cycles per task, and a pause near the subscription limit |

If the 3rd cycle does not approve, the task stops and is specified again. No gate is loosened to unblock the queue.

### Autonomy levels

| Level | Who reviews | Who merges |
|---|---|---|
| 0 | Owner | Owner |
| 1 | Reviewer agent | Owner |
| 2 | Reviewer agent and gates | Automatic, if everything is green |
| 3 | Out of scope for now | — |

Moving up a level is a recorded decision of the owner, and each step has its own criterion (FR6):

- **0 → 1:** understand the flow and the typical failures, documented in `LEARNINGS.md`.
- **1 → 2:** 10 PRs in a row without the owner disagreeing with the reviewer.
- **2 → 3:** all gates active and stable, and the rollback tested.

The owner can also delegate day-to-day decisions to the main session (FR12). In that case the merge only happens after `fabrica merge-check`, and every decision is recorded on the PR.

## Results up to 2026-12-24

Measured on the `app-financas` PRs, from 2026-12-13 to 2026-12-23:

| Metric | Target | Result |
|---|---|---|
| FM4: build → review cycles per PR | up to 3, on average | 1.83 |
| FM2: cost beyond the subscriptions | zero | No paid API |

FM1 (the share of tasks in `tasks.md` that become a PR made by an agent) has not been measured yet: it counts tasks, not PRs. Separately, all 133 merged PRs of the app have an agent as the builder.

The app's reviews produced 618 findings: 122 `blocker`, 164 `major` and 332 `minor`. The summary by executor and the problems that escaped review are in [`LEARNINGS.md`](LEARNINGS.md).

## Structure

| Path | Contents |
|---|---|
| [`specs/fabrica/`](specs/fabrica/) | Requirements, design (with ADRs) and tasks of the factory itself |
| [`roles/`](roles/) | Prompts for the builder and the reviewer |
| [`checklists/review.md`](checklists/review.md) | What the reviewer checks on every PR |
| [`executors.md`](executors.md) | Which tool and model plays each role |
| [`runbook-orca.md`](runbook-orca.md) | Step by step to run a task in Orca |
| [`LEARNINGS.md`](LEARNINGS.md), [`learnings/`](learnings/) | Summary of what was learned and the full log of findings |
| [`templates/`](templates/) | Files a product copies when it adopts the factory |
| [`actions/`](actions/) | Composite actions for the gates: `pr-size`, `review-gate`, `scan-sensitive` |
| `src/fabrica_tools/` | The `fabrica` CLI |

## CLI

| Command | Use |
|---|---|
| `fabrica pr-size` | G4: fails if the PR is over the limit |
| `fabrica review-gate` | G3: requires an approved report on the current commit |
| `fabrica scan-sensitive` | G2: looks for sensitive data in tracked files |
| `fabrica task-to-issue` | Creates the issue from a task in `tasks.md` |
| `fabrica merge-check` | Checks the policy and the gates before a delegated merge |
| `fabrica collect-learnings` | Extracts the findings from the PR review reports |

## Adoption by a product

The product pins a factory tag in `.fabrica/version` and keeps only a thin layer:

1. Copy from `templates/`: `AGENTS.base.md` (into `AGENTS.md`), the Claude and Codex permissions, the PR and issue templates, `pr-gates.yml`, `review-gate.yml`, `levels.md` and `policy.toml`.
2. Replace `<OWNER>` and `<TAG>` in the workflows and fill in, in `policy.toml`, the exact names of the G1 and G2 checks.
3. Create the labels and register the repository in Orca ("Before anything else", in the runbook).
4. Start at level 0.

Current version: `v0.2.2`. `app-financas` itself is a complete example.

## Development

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pre-commit install
python scripts/check.py     # ruff, mypy and pytest
```
