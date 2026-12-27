<!-- fabrica: v0.1.0 -->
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

---

# Specific to this repository (`fabrica`)

## Repository map

```
README.md                      # overview of the factory
AGENTS.md                      # rules for agents working ON the factory
CLAUDE.md                      # "@AGENTS.md"
specs/fabrica/                 # the factory's spec, design and tasks
roles/builder.md               # builder role prompt (tool-independent)
roles/reviewer.md              # reviewer role prompt
checklists/review.md           # checklist the reviewer applies (grows with LEARNINGS)
executors.md                   # role x tier -> executor/model (change here = change executor)
runbook-orca.md                # step by step for levels 0-2 in Orca, for any product
LEARNINGS.md                   # CENTRAL record: summary and what escaped the reviewer
learnings/YYYY-MM.md           # the month's findings (collect-learnings output)
templates/
  AGENTS.base.md               # common unbreakable rules; the product's AGENTS.md copies them
  claude-settings.json         # denied permissions (secrets, gcloud, remote psql)
  codex-config.toml            # the equivalent for Codex
  PULL_REQUEST_TEMPLATE.md     # product PR template
  ISSUE_TEMPLATE-task.md       # task issue template
  pr-gates.yml                 # G4 workflow the product copies
  review-gate.yml              # G3 workflow the product copies
  levels.md                    # record of the product's autonomy level
  policy.toml                  # policy read by merge-check (FR12)
src/fabrica_tools/             # Python package: pure functions + CLIs
  pr_size.py                   # G4: PR size
  review_gate.py               # G3: cross review
  scan_sensitive.py            # G2: real CPF/CNPJ/card/e-mail
  task_to_issue.py             # FR1: task -> issue
  collect_learnings.py         # FR9: proposes LEARNINGS rows from the REVIEW comments
  merge_check.py               # FR12: checks the delegated merge (policy + G1-G4)
actions/                       # composite actions the products call
  pr-size/action.yml
  review-gate/action.yml
  scan-sensitive/action.yml
tests/                         # the factory's tests
.github/workflows/ci.yml       # the factory's own CI + release by tag
```

## Checks

Before opening the PR, run `python scripts/check.py` (ruff, mypy and pytest).
