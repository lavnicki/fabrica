# Software factory with agents — Design

> SDD Phase 3: **how** to meet `specs/fabrica/spec.md`.
> Principle: the app drives the factory. This design covers levels 0 to 2; `app-financas` has been at level 2, with a delegated owner, since 2026-12-16. Level 3 is out.
> Reuses conventions the owner already has in `linkedin-job-agent` (CLAUDE.md with unbreakable rules, ADRs, CI gates) and `roadmap-site` (specs per feature, plan summarized on the PR).

## Overview

```mermaid
flowchart LR
    SPEC[spec/design/tasks.md<br/>approved by the owner] --> ISS[GitHub Issue<br/>T-xx]
    ISS --> WT[Orca: worktree<br/>branch t-xx]
    subgraph Orca["Orca (owner's PC)"]
        WT --> B[Builder<br/>Claude Code<br/>roles/builder.md]
        B -- PR --> R[Reviewer<br/>Codex → later a substitute<br/>roles/reviewer.md]
        R -- requests changes<br/>cycle ≤ 3 --> B
    end
    B -- push --> PR[Pull Request]
    R -- REVIEW comment --> PR
    PR --> CI{CI gates<br/>G1 G2 G3 G4}
    CI -- green --> M{Merge}
    M -- level 0–1 --> H[Owner approves]
    M -- level 2 --> AUTO[Auto-merge]
    H & AUTO --> DEP[deploy.yml<br/>G5 canary + rollback]
    R & H --> L[LEARNINGS.md]
    L --> CK[new checklist item / lint / test]
```

## Two repositories: factory and product (F-ADR-07)

The factory lives in the **`fabrica`** repository (public since 2026-12-18). Each product (the first: **`app-financas`**) keeps only what the tools require inside it and consumes the factory by **pinned version** (tag `vX.Y.Z`).

### `fabrica` repository
```
README.md
AGENTS.md                      # rules for agents working ON the factory
CLAUDE.md                      # "@AGENTS.md"
specs/fabrica/                 # spec, design, tasks
roles/builder.md               # builder role prompt (tool-independent)
roles/reviewer.md              # reviewer role prompt
checklists/review.md           # checklist the reviewer applies (grows with LEARNINGS)
executors.md                   # role × tier → executor/model (change here = change executor)
runbook-orca.md                # step by step for levels 0–2 in Orca, for any product
LEARNINGS.md                   # CENTRAL record: summary, recurring types and what escaped the reviewer
learnings/YYYY-MM.md           # the month's findings, collect-learnings output
templates/
  AGENTS.base.md               # common unbreakable rules; the product's AGENTS.md includes/copies them
  claude-settings.json         # denied permissions (secrets, gcloud, remote psql)
  codex-config.toml
  PULL_REQUEST_TEMPLATE.md
  ISSUE_TEMPLATE-task.md
  pr-gates.yml                 # example workflow the product copies
  review-gate.yml              # G3, in its own workflow
  levels.md
  policy.toml                  # policy read by merge-check (FR12)
src/fabrica_tools/             # Python package: pure functions + CLIs
  pr_size.py                   # G4
  review_gate.py               # G3
  scan_sensitive.py            # G2 (real CPF/CNPJ/card/e-mail)
  task_to_issue.py             # FR1
  collect_learnings.py         # FR9: reads REVIEW comments on the products' PRs and proposes rows for learnings/YYYY-MM.md
  merge_check.py               # FR12: checks policy and gates before the delegated merge
actions/
  pr-size/action.yml           # composite actions the products call
  review-gate/action.yml
  scan-sensitive/action.yml
tests/
.github/workflows/ci.yml       # the factory's own CI + release by tag
```

### Product repository (`app-financas`): thin layer
```
AGENTS.md                      # product rules + a copy of the templates/AGENTS.base.md rules (version noted)
CLAUDE.md                      # "@AGENTS.md"
.claude/settings.json          # copy of templates/claude-settings.json (+ product adjustments)
.codex/config.toml             # copy of templates/codex-config.toml
.github/PULL_REQUEST_TEMPLATE.md
.github/ISSUE_TEMPLATE/task.md
.github/workflows/ci.yml       # the product's G1 (tests, RLS, Terraform) + uses: <owner>/fabrica/actions/scan-sensitive@vX
.github/workflows/pr-gates.yml # G4: uses <owner>/fabrica/actions/pr-size@vX
.github/workflows/review-gate.yml # G3: uses <owner>/fabrica/actions/review-gate@vX, only on the report
.github/workflows/deploy.yml   # G5
.fabrica/levels.md             # autonomy level of THIS product
.fabrica/version               # factory tag in use (e.g. v0.2.2)
.fabrica/policy.toml           # level, delegated owner and the G1–G4 checks (read by the machine)
```

**Why composite actions and not a reusable workflow:** a reusable workflow runs in the product's context and cannot see the factory's files without a token. A composite action is downloaded whole at the requested version, and the scripts are at `${{ github.action_path }}`. With `fabrica` public, no access setting is needed; if it becomes private again, turn on *Settings → Actions → Access → "Accessible from repositories owned by the user"* (F-T9).

**Copies versus references:** files a tool only reads from inside the repository (AGENTS.md, CLAUDE.md, permissions, GitHub templates) are **copied** and annotated with the factory version they came from. Everything else is **referenced** by tag.

**Role prompts in Orca:** the runbook launches the builder and the reviewer passing the contents of `roles/*.md` (from the local `fabrica` folder, at the version in `.fabrica/version`) together with the task in the initial prompt. The agent does not need to read outside the product's worktree.

**Central LEARNINGS:** agents in the products **do not write** to the factory repository. The reviewer leaves the findings in the PR's `REVIEW:` comment. Once a week, the owner (or the main session) runs `fabrica collect-learnings` in the factory, saves the output in `learnings/<YYYY-MM>.md`, updates the summary in `LEARNINGS.md` and opens a PR in the factory.

## Roles and executors (FR3, FR4, FR5, FR11)

`executors.md` (`fabrica` repository) is the **only** table to change when an executor leaves:

| Role | Executor | `light` | `standard` | `strong` |
|---|---|---|---|---|
| Builder | Claude Code | Haiku 5.5 | Sonnet 5.5 | Opus 5.5 |
| Reviewer (Codex month) | Codex CLI | Codex default model | same | same, high effort |
| Reviewer (afterwards) | Claude Code, **new session**, model ≠ builder | Sonnet 5.5 | Opus 5.5 | Opus 5.5 (the builder stays on Sonnet) |
| Alternative evaluated | GitHub Copilot CLI (installed in Orca) | — | — | — |

Rules: the reviewer **never** uses the builder's session and never inherits its context. A `strong` task is built by the main session (the owner follows along). A task that fails twice moves up one tier (FR11).

### `roles/builder.md` (minimum contents)
1. Read the whole task, plus the sections of `spec.md`/`design.md` it cites and `AGENTS.md`.
2. Change **only** the files listed in the task. If another one is needed, stop and ask (`orca orchestration ask` or a comment on the issue).
3. Write the task's test first and then the code. Run `python scripts/check.py` (ruff, mypy, pytest; works on Windows and Linux).
4. Open the PR with the template filled in: `Task: T-xx`, requirements, `Builder: claude/<model>`, `Cycle: n`.
5. Never read, create or ask for secrets, a real `.env` or real financial data.

### `roles/reviewer.md` (minimum contents)
1. Read the task, the diff (`git diff main...HEAD`), the ADRs cited and `checklists/review.md`.
2. Check: scope (only the allowed files), done criterion, tests that would really fail without the code, the `AGENTS.md` rules, security (RLS, logs without data, secrets).
3. Answer in a fixed format in the file `.review/pr-<n>.md` (outside git). The reviewer runs without network access; whoever launched it publishes it as a **PR review** (`gh pr review <n> --comment --body-file .review/pr-<n>.md`):
   ```
   REVIEW: APPROVED | CHANGES_REQUESTED
   Reviewer: <executor>/<model>
   Cycle: <n>
   Findings:
   - [blocker|major|minor] file:line — problem — how to fix it
   ```
4. Do not edit the code. Only point things out.

## Flow by level (FR6)

| Step | Level 0 | Level 1 | Level 2 |
|---|---|---|---|
| Create the issue from the task | Owner (`task_to_issue.py`) | Owner | Orca coordinator (main session) |
| Create the worktree and launch the builder | Owner, in Orca | Owner, in Orca | `orca orchestration task-create` + `dispatch` |
| Launch the reviewer | Owner reviews | Owner launches Codex in the worktree with `reviewer.md` | Coordinator dispatches the reviewer when the builder signals `worker_done` |
| Fix cycles | Owner decides | Up to 3, owner follows along | Up to 3, automatic; on the 4th → `needs-human` |
| Merge | Owner | Owner (notes whether they agreed with the reviewer) | GitHub auto-merge if G1–G4 are green and the `level-2` label is present |
| Record in LEARNINGS | Owner | Reviewer + owner | Reviewer; owner reviews weekly |

With a **delegated owner** (FR12), the "Owner" cells above go to the coordinator (main session), which records each decision as `Delegated decision:` on the PR (or on the issue, before the PR), with three limits: the level 0 review becomes an independent reviewer launched by the coordinator (never the coordinator itself); the merge, at any level (at level 2, instead of auto-merge), only happens after `fabrica merge-check` approves the commit (G1–G4 in CI and `REVIEW: APPROVED`); and the 4th cycle only comes through respecification, in a new task. Secrets, moving up a level and spending stay with the owner.

The **exact flags** of the Orca CLI go in `runbook-orca.md` (task F-T7), verified with `orca agent-context` and `orca <cmd> --help`, with no guessing.

## Gates (FR7)

| Gate | Implementation | Where |
|---|---|---|
| **G1** tests/lint/types | `ruff check`, `ruff format --check`, `mypy --strict`, `pytest` (coverage ≥ 95% in `rules/`, ≥ 80% total), RLS isolation tests with Postgres in the container | `ci.yml` |
| **G2** connector contract | `tests/contract/` with fictitious fixtures; `ci.yml` fails if there is a fixture outside `tests/fixtures/` or if the scanner finds a real CPF/CNPJ/card number/e-mail (regex + allowlist of fictitious data) | `ci.yml` |
| **G3** cross review | `review_gate.py`: requires a PR review with `REVIEW: APPROVED` made on the current commit, `Reviewer` ≠ `Builder` (different executor **or** model) and no open `blocker` | `review-gate.yml` |
| **G4** size | `pr_size.py`: sums `git diff --numstat` against the base, excluding `*.lock`, `uv.lock`, `**/migrations/*_snapshot*`, `tests/fixtures/**`, `*.svg` and the product's extra globs (the action's `exclude` input, only for unmodified third-party code; each glob starts with a literal directory, otherwise it exits 2). Above 400 → fails with the message "quebre a tarefa" ("split the task") | `pr-gates.yml` |
| **G5** deploy + rollback | `deploy.yml`: migration (compatible with the previous version, *expand/contract*) → new Cloud Run revision `--no-traffic` → smoke test on a health route and a readiness route (in `app-financas`, `/health` and `/ready`: Cloud Run reserves paths ending in `z`) (with an ID token, as in job-agent) → 100% of the traffic; if it fails, the new revision gets no traffic and the sync job is reverted to the previous digest | `deploy.yml` |
| **G6** usage cap | `cycle:n` label on the issue (the builder/coordinator increments it); `cycle:4` → `needs-human` label and stop. Pause at ~80% of the window: at levels 0–1 the owner looks at Orca's meter; at level 2 the coordinator checks before each dispatch (how to read it: FQ2) | issue labels + runbook |

**Branch protection on `main`** (wanted; not turned on yet: today `merge-check` does the checking): mandatory PR, no direct push, and as required checks the jobs that prove each gate: the G1 and G2 ones from the product's CI (the same names as `[checks]` in `policy.toml`), `size` (G4, `pr-gates.yml`) and `review` (G3, `review-gate.yml`). GitHub requires the job name, not the workflow name. The `prod` environment (deploy/apply) requires owner approval until level 2 is stable.

## Secrets and real data out of the agents' reach (FNF1, FNF2)
- The repository has no real `.env`. `.env.example` has names only. Development mode uses `FakeProvider` + local Postgres (docker compose) with a fictitious seed.
- `templates/claude-settings.json` (copied to each repository's `.claude/settings.json`) denies reading/editing `.env`/`.env.*` (except `.env.example`, through a `!` negation inside `deny`), keys and certificates, credential files, `*.tfstate*`, `dump-shape/`, the gcloud config and the Codex/Claude credentials; it denies `gcloud secrets *`, `gcloud auth print-*`, `supabase db dump *`, `psql *`, `pg_dump *`, `printenv`/`env`. It does **not** turn on `blockReadsOutsideWorkingDirectories` (owner's decision, 2026-12-14, v0.1.4): the option makes Claude ask for approval on every command whose path it cannot analyze, even in `bypass permissions`, and leaves the builder stuck waiting for the owner. Secret protection comes from the `deny` rules, which block without asking. `templates/codex-config.toml` uses `sandbox_mode = "workspace-write"`, `approval_policy = "on-request"` and no network; it only applies in a project marked as trusted, and Orca has no way to pass those options with `-c` (runbook, section C), so the trust is checked before each launch.
- `detect-secrets` pre-commit hook (baseline as in `btc-zero-prd`). CI repeats the check.
- The command `finapp dev --provider pluggy --dump-shape` (the app's RK2) only runs with the owner's credentials, **outside** the factory. The output (keys and types only) is reviewed by the owner before it becomes a fixture.

## Learning (FR9, FR10)

`learnings/<YYYY-MM>.md`, one line per finding (`LEARNINGS.md` uses the same columns, only for what escaped the reviewer or changed the process):

| Date | Project | Task | Tier | Builder | Reviewer | Finding | Severity | Caught by | Action |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-20 | example-app | T-05 | standard | claude/sonnet | codex | test does not fail without the code | major | reviewer | checklist #2 |

- "Caught by" is `reviewer`, `gate`, `owner` or `production`. An error only the owner or production caught counts as a **reviewer failure** (it feeds FQ3 and the rule for moving down a level).
- Recurring type (≥ 3) → an item in `checklists/review.md` or, preferably, an automatic rule (custom ruff, architecture test).
- Role swap (FR10): on every 5th task during the Codex month, swap builder and reviewer and record it with `Builder: codex/...`.
- At the end of the Codex month: a summary at the top of LEARNINGS with the success rate by executor and type of task, and the FQ3 decision recorded in an ADR.

## Level record (FR6)
`.fabrica/levels.md` (in the product) keeps the current level, the date of each change, the reason and a counter of "PRs in a row where the owner agreed with the reviewer" (it resets on every disagreement; it unlocks level 2 at 10). A production regression from an auto-approved PR → moves down one level, with a line in the record. The part the machine reads is in `.fabrica/policy.toml` (strict TOML, changed together with `levels.md` and only by the owner): `level`, `delegated_owner` and, in `[checks]`, the exact names of the check runs that prove G1–G4 (FR12). Markdown does not work as a policy: indentation, code blocks and links create ambiguity (F-T14, F-T15 and F-T18 were respecified because of it). A PR merged by delegation counts as an agreement when the coordinator followed the reviewer.

## Cost
Everything within the subscriptions (Claude, ChatGPT) and GitHub Actions, which uses no quota on public repositories (both have been public since 2026-12-18; if they become private again, 2,000 min/month applies). No paid API.

## ADRs

### F-ADR-01: `AGENTS.md` is the single source of rules; `CLAUDE.md` only imports it
- **Context:** Codex reads `AGENTS.md` and Claude Code reads `CLAUDE.md`. Two copies diverge.
- **Decision:** the unbreakable rules and the code map live in `AGENTS.md`. `CLAUDE.md` contains `@AGENTS.md` plus whatever is specific to Claude.
- **Consequences:** changing the executor does not require rewriting rules (FR5).

### F-ADR-02: Review recorded as a PR review, in a fixed format, and verified by a gate
- **Context:** level 2 has to prove there was an independent review, without depending on the tool.
- **Decision:** the `REVIEW:` + `Reviewer:` marker on the PR, checked by `review_gate.py` (G3). The report is published as a **PR review** and the workflow listens to `pull_request_review`: a check triggered by `issue_comment` runs in the context of the default branch and does not appear on the PR (revised on 2026-12-13, F-T7). The review only counts if it was made on the PR's current commit (the review's `commit_id` == `head.sha`), not by comparing dates: the commit date comes from the local clock of whoever committed (revised on 2026-12-13, v0.1.2).
- **Consequences:** the marker is self-declared. That is acceptable in a one-owner factory, and the history stays auditable on the PR.

### F-ADR-03: Orchestration in Orca, triggered by the owner up to level 1
- **Context:** Orca runs on the PC and does not react to GitHub events. It has orchestration (tasks, dispatch, ask/reply) and automations by cron and event.
- **Decision:** levels 0–1 with manual triggering. Level 2 uses a coordinating session in Orca with `orchestration task-create/dispatch`. Orca automations only once they are stable.
- **Consequences:** the factory only moves with the PC on (accepted, FNF6).

### F-ADR-04: PR limit measured by our own script with explicit exclusions
- **Decision:** `pr_size.py` with a versioned exclusion list. Cap of 400 lines.
- **Consequences:** a large migration or a large fixture needs its own task, with a justified exclusion. Vendored third-party code (e.g. a widget's official script) goes in through an extra product glob, restricted to a literal directory; the product proves the file was not modified (for example, with the SHA-256 checked in a test).

### F-ADR-05: Canary deploy with rollback by Cloud Run revision
- **Decision:** new revision without traffic, smoke test and then the traffic switch. Migrations only in the *expand/contract* pattern.
- **Consequences:** rollback is instant (the previous revision is still there). A destructive migration requires two tasks in separate deploys.

### F-ADR-06: Substitute reviewer chosen by data
- **Decision:** when the Codex month ends, choose between Claude in a new session with another model and Copilot CLI (if covered by an existing subscription), by the "caught by the reviewer" rate in LEARNINGS. Without data, use Claude with another model.
- **Consequences:** the decision is recorded and reversible. OpenCode with a free model stays as an optional second opinion.

### F-ADR-07: Factory in its own repository, consumed by pinned version
- **Context:** the factory serves more than one product (`app-financas` now; `linkedin-job-agent` and `roadmap-site` later). Process and product have different life cycles, and LEARNINGS is only worth it if it is central.
- **Options:** everything in the product repository; its own repository with reusable workflows; its own repository with composite actions + copied templates.
- **Decision:** a separate `fabrica` repository (private at first, public since 2026-12-18) with composite actions, a `fabrica_tools` package and templates. Products pin a tag and copy only what has to be in the repository.
- **Consequences:** updating the factory in a product = a PR changing the tag (and copying the templates again, if they changed). Products may be on different versions.

### F-ADR-08: Infrastructure bootstrap by the main session (controlled exception)
- **Context:** creating accounts, the GCP project, the OAuth client, Supabase, Pluggy and Resend is one-off work, full of manual steps, and the owner asked to do it with the main session (FF2-7).
- **Decision:** only the main session, with the owner approving each command. Secret values are typed by the owner in their own terminal (`gcloud secrets versions add ... --data-file=-`) and never go through the agent. Factory workers do not take part.
- **Consequences:** it is faster than a manual runbook. The record of what was done is in the product's `docs/bootstrap.md`, so it can be redone later.

## Risks

| # | Risk | Mitigation | Owner |
|---|---|---|---|
| FRK1 | The reviewer rubber-stamps without reading (false agreement) | The owner audits 1 in 5 approved PRs even at level 2. An error caught by the owner counts as a reviewer failure | Owner |
| FRK2 | The agent reads a secret by mistake | There are no secrets on the repository's disk, there are denied permissions and the values only exist in Secret Manager | Owner |
| FRK3 | The loop burns the subscription window | G6 (max. 3 cycles) + pause at 80% | Coordinator |
| FRK4 | Vague tasks cause rework | FM4 above 3 cycles on average → respecify the tasks on main | Owner |
| FRK6 | Product and factory drift apart in version (copied templates get old) | `.fabrica/version` + a version header in the copied files; `fabrica_tools` gains a `check-templates` when there is a 2nd product | Owner |
| FRK7 | With a delegated owner, the coordinator pushes PRs through to unblock the queue | No merge without `REVIEW: APPROVED` and `merge-check`; 4th cycle only through respecification; every decision recorded before it is carried out; audit of 1 in 5 by the owner; a disagreement turns off the delegation | Owner |
| FRK5 | The CI quota runs out | pip/uv cache, isolation tests only when `db/` or `migrations/` change (paths filter), and monitoring | Factory |
