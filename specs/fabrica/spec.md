# Software factory with agents — Spec

> SDD Phase 2 (Requirements). Tool-agnostic wherever possible: the **roles** are fixed, the **executors** (Claude Code, Codex etc.) can be swapped.
> Origin: brainstorm of 2026-12-13, decisions D3, D6, D7, D8.
> Its own repository (`fabrica`), separate from the products. First product served: the `app-financas` repository (`specs/app-financas/spec.md`).
> The owner's other projects (`linkedin-job-agent`, `roadmap-site`) only adopt the factory once it is stable at level 1.

## Problem

The finance app has to be built with little human time and no cost beyond the existing subscriptions (Claude, ChatGPT/Codex for 1 month). AI agents write code well, but on their own they fail in predictable ways (scope creep, weak tests, loops that burn credit). Without a process, either the human reviews everything and becomes the bottleneck, or the errors get into the code.

## Goal and success metric

**Goal**: a production line where agents carry out most of the development, with autonomy switched on **by levels** and with the human replaced by **automatic gates**, never simply removed (D6).

**Principle**: the app drives the factory. The factory only gains a piece (role, automation, gate) when the app needs it.

**Metrics**:
- **FM1**: ≥ **70%** of the tasks in the app's `tasks.md` become a PR made by an agent, with the human only reviewing or approving.
- **FM2**: **zero cost** beyond the subscriptions: no paid API and no paid service.
- **FM3**: **zero incidents** of an agent reading real financial data or a secret.
- **FM4**: at most 3 build→review cycles per task on average. Tasks that go over this point to a badly specified task.

**Partial result (2026-12-24, `app-financas`):** no paid API (FM2) and an average of 1.83 cycles per merged PR (FM4). FM1 has not been measured yet: it counts tasks in `tasks.md`, and the number available is of PRs (the 133 merged ones have an agent as the builder). Details in `LEARNINGS.md`.

## Out of scope (for now)

- Level 3 (cloud, triggered by events without the PC on). It only comes in if the app needs it.
- Tools that require a paid API or do not use the official subscription (OpenCode with Claude, OpenHands, OpenClaw).
- Plugins that bypass subscription restrictions (they violate the terms).
- A planning bot that writes specs on its own. Deciding what to build is always human.

## Roles

| Role | Responsibility | Current executor | Substitute executor |
|---|---|---|---|
| **Human (owner)** | Writes and approves specs, keeps the secrets, decides merges at levels 0–1, reads the summary at level 3 | Owner | — |
| **Builder** | Takes a task, implements it in an isolated worktree, writes tests and opens the PR | Claude Code | Codex (alternating) |
| **Reviewer** | Reads the diff against the done criterion, the ADRs and the review checklist. Approves or requests changes | Codex (free month) | Claude Code in a separate session, with clean context and a model different from the builder's. Optional: OpenCode with a free model |
| **Gates** | Automatic, deterministic checks that block the merge | CI | — |

## Functional requirements

**FR1 — Task queue**
As the owner, I want tasks to come from `tasks.md` and be tracked as issues, so I can follow them and, in the future, trigger them by event.
- **Given** a task in `tasks.md` that is ready to run, **when** it starts running, **then** there is a GitHub issue linked to it (task ID in the title) and `tasks.md` remains the source of truth.
- **Given** a PR, **when** it is opened, **then** it references the issue and the task ID.

**FR2 — Isolation per task**
As the owner, I want each task to run in its own worktree/branch so that parallel agents do not get in each other's way.
- **Given** two tasks marked as parallel, **when** they run at the same time, **then** each has its own worktree and branch, and neither changes the other's files.

**FR3 — Builder**
- **Given** a task, **when** the builder runs it, **then** it changes only the files listed in the task, follows the ADRs cited and runs the "done" test before opening the PR.
- **Given** an ambiguous task, **when** the builder notices it, **then** it stops and reports the question instead of guessing.

**FR4 — Independent reviewer**
- **Given** a PR, **when** it is reviewed, **then** the reviewer is an executor or model **different** from the builder and uses `factory/roles/reviewer.md` and the repository's checklist.
- **Given** the reviewer's report, **when** changes are requested, **then** the builder fixes them and the cycle repeats until approval and green gates.

**FR5 — Tool-independent roles**
- **Given** the roles, **when** an executor leaves (e.g. the end of the Codex month), **then** replacing it only requires changing which CLI opens in Orca. Prompts, checklists and criteria stay in `factory/` in the repository.

**FR6 — Autonomy levels**
As the owner, I want to switch on autonomy by levels, with an objective criterion for moving up.

| Level | Who triggers | Who reviews | Who merges | Criterion to move up |
|---|---|---|---|---|
| 0 — Study | Owner, in Orca | Owner | Owner | Understand the flow and the typical failures (documented in LEARNINGS) |
| 1 — Bot reviews bot | Owner | Reviewer | Owner | **10 PRs in a row** without the owner disagreeing with the reviewer |
| 2 — Auto-merge | Queue/event | Reviewer + gates | Automatic if everything is green | All FR7 gates active and stable + rollback tested |
| 3 — Autonomous | Tasks generated from the approved spec | Reviewer + gates | Automatic | Owner only reads a periodic summary |

- **Given** a level, **when** the criterion to move up is met, **then** moving up is a recorded decision of the owner (not automatic).
- **Given** a regression (a production bug from an auto-approved PR), **when** it is detected, **then** the factory moves down one level until the cause becomes a gate or a checklist item.

**FR12 — Delegated owner**
As the owner, I want to be able to delegate my day-to-day decisions to the main session, so the factory moves without me approving each step, **without loosening gates or limits**.
- **Given** a product with `delegated_owner = true` in `.fabrica/policy.toml` on the default branch (a recorded decision of the owner, dated in `levels.md`), **when** the flow asks for an owner decision, **then** the main session (coordinator) decides on their behalf and records **every** decision with the prefix `Delegated decision:` on the PR (or on the issue, if the PR does not exist yet), before carrying it out; if the record fails, it does not carry it out. Records made before 2026-12-27 use the Portuguese prefix, `Decisão delegada:`.
- **Given** the delegation, **when** a PR has `REVIEW: APPROVED` on the current commit, **then** the coordinator only merges (merge commit, tied to the checked commit with `--match-head-commit`) after `fabrica merge-check` approves that commit: policy read from the default branch (never from the PR), in strict TOML; every check listed in `[checks]` for G1–G4 passing in all runs on the commit (G1 and G2 run in the product's CI; without them, it blocks); PR head and body unchanged during the check; at level 2, the `level-2` label. Without these conditions there is no merge, not even by delegation.
- **Given** the delegation, **when** the flow asks the owner to review (level 0), **then** the coordinator launches an independent reviewer (new session, executor or model different from the builder, FR4) and publishes the report; it never reviews what it built.
- **Given** the delegation, **when** the 2nd cycle ends without approval and the builder got wrong something the spec already says, **then** the coordinator may move up the tier (FR11) for the 3rd cycle, without resetting the count. **When** the 3rd review requests changes (FR8), the task goes to `needs-human`; the only delegated decision is to **respecify** (FRK4): a new task in `tasks.md`, with the findings as requirements and its own count. The old PR is closed with a reference to the new task. `[minor]` findings from an approved review become a follow-up issue.
- **Given** the delegation, **then** the usage cap stays at ~80% (FR8): before each launch **and before the main session starts a build**, the coordinator reads the usage of the account of the executor that will run (Codex: `rate_limits.used_percent` in that account's session log) and does not launch at 80% or above; without a valid reading for that account (including Claude, FQ2), it asks the owner, and the confirmation is valid until the window renewal the owner states. On hitting the limit, it resumes on its own in the same worktree, task and cycle after that window renews, checking the usage again.
- **Given** the delegation, **then** these remain **only** with the owner: secrets and real data (FNF1, FNF2, FF2-7), moving up a level (FF2-4), new spending (e.g. FQ7) and changing the delegation or `policy.toml`. The owner audits 1 in 5 PRs merged by delegation (FRK1); a disagreement resets the agreements and turns off the delegation until the owner turns it back on.

**FR7 — Automatic gates** (mandatory before level 2)
- **G1**: unit and integration tests, lint and type check in CI. The merge is blocked if it fails.
- **G2**: contract tests for the data connector with **fictitious data**, never with real data.
- **G3**: cross review approved by an executor/model different from the builder (FR4).
- **G4**: PR with **≤ 400 changed lines**, not counting lockfiles, generated code and unmodified third-party code in directories the product declares in `pr-gates.yml` (each glob starts with a literal directory). Above that the PR is rejected and the task is split.
- **G5**: deploy with a health check and automatic rollback if it fails.
- **G6**: usage cap (FR8).

**FR8 — Usage cap**
As the owner, I want the factory not to burn the subscription credit in a loop.
- **Given** a task, **when** it reaches **3 build→review cycles** without approval, **then** it stops and escalates to the owner (and the task is marked for respecification or a tier increase).
- **Given** the usage of the subscription window, **when** it reaches **~80%** of the limit, **then** the factory starts no new tasks until the window renews. Tasks in progress may finish the current cycle.

**FR9 — Factory learning**
As the owner, I want the knowledge to stay in the repository, not in the tool.
- **Given** a review, **when** the reviewer points out a problem (or misses one that shows up later), **then** it is recorded (task, executor, model, type of error): the finding, in `learnings/<YYYY-MM>.md`; what escaped the reviewer or changed the process, in `LEARNINGS.md`.
- **Given** a recurring type of error (≥ 3 occurrences), **when** it is identified, **then** it becomes a review checklist item or, if possible, a lint/test rule.
- **Given** the end of the free Codex month, **when** it leaves, **then** LEARNINGS already has the comparison of "which model does best on each type of task" and the checklist that feeds the substitute reviewer.

**FR10 — Role swap**
- **Given** the Codex month, **when** ~1 in every 5 tasks comes up, **then** the roles are swapped (Codex builds, Claude reviews) and the result is recorded in LEARNINGS.

**FR11 — Routing by tier**
- **Given** a task with a `tier` (`light`/`standard`/`strong`), **when** it runs, **then** it uses the matching model (cheap/medium/strong). A task that fails moves up one tier.

## Non-functional requirements

- **FNF1 (secrets)**: agents never read, write or rotate secrets (Pluggy token, deploy credentials, encryption keys). Secrets stay outside the repository and out of reach of the agents' worktrees.
- **FNF2 (real data)**: agents never access real financial data. Development and test environments use fictitious fixtures. MCP with real data (e.g. `pluggy-mcp-server`) is used only by the owner, outside the factory.
- **FNF3 (terms)**: every executor uses an official CLI and its own subscription. No subscription authentication in third-party tools.
- **FNF4 (cost)**: R$ 0 beyond the subscriptions (D3). The limit is the credit, not the calendar.
- **FNF5 (traceability)**: every PR points to task → requirement (R*/FR*) → spec.
- **FNF6 (environment)**: levels 0–2 run in Orca, on the owner's PC. Level 3 requires another environment (out of scope).

## Assumptions

- FP1: Orca can open Claude Code and Codex side by side in the same worktree and show the subscriptions' usage/limit.
- FP2: the repository lives on GitHub. Both have been public since 2026-12-18 (case study), and CI on a public repository uses no quota.
- FP3: the free CI quota is enough for the pilot's PR volume.

## Open questions

| # | Question | Owner / next step |
|---|---|---|
| FQ1 | ~~Automate the builder → reviewer handoff?~~ **Answered**: at level 2, the coordinator dispatches both through Orca's orchestration (runbook, "Level 2") | Closed |
| FQ2 | How to measure "% of the window limit" automatically? **Partial**: Codex writes the usage to the session log, and the runbook reads it from there; Claude still has no CLI reading | Open for Claude |
| FQ3 | Which substitute reviewer to adopt after Codex (Claude with another model vs. OpenCode with a free model) | Decide with LEARNINGS data, end of the Codex month |
| FQ4 | Start and end dates of the free Codex month | Owner |
| FQ5 | ~~Is GitHub's free CI quota enough? (FP3)~~ **Answered**: no longer applies with public repositories (2026-12-18) | Closed |
| FQ6 | Level 3 in the cloud: how does the reviewer run there (Codex via paid API breaks FNF4) | Only if the app needs it |
| FQ7 | GitHub Free has no branch protection, *auto-merge* or environment reviewer on private repositories. For level 2 (automatic merge with mandatory gates): subscribe to GitHub Pro (US$ 4/month), make the repository public or merge through a workflow that checks the checks | **Answered**: the repositories have been public since 2026-12-18, which unlocks branch protection and *auto-merge* at no cost (protection has not been turned on yet). With a delegated owner (FR12), the coordinator merges, after `fabrica merge-check`. Without delegation, GitHub's *auto-merge* or a merge by the owner applies (runbook, step 9) |

## Decisions made in Phase 2 (factory)

| # | Decision |
|---|---|
| FF2-1 | Task queue = `tasks.md` (source of truth) + a GitHub Issue per running task |
| FF2-2 | PR limit = 400 changed lines (excluding lockfiles and generated code) |
| FF2-3 | Usage cap = max. 3 build→review cycles per task + pause at ~80% of the window limit |
| FF2-4 | Moving up a level is a recorded decision of the owner. A regression moves down one level |
| FF2-5 | A recurring error (≥ 3x) in LEARNINGS becomes a checklist item or lint/test |
| FF2-6 | The factory lives in its own repository (`fabrica`). Each product keeps only a thin layer (AGENTS.md, permissions, product CI, calls to the factory's gates by pinned version) |
| FF2-9 | Delegated owner (FR12): optional per product, in `.fabrica/policy.toml` (read by the machine, strict TOML) with a record in `levels.md`. It does not change the level, gates or limits; it only changes who makes the owner's decisions in the flow (2026-12-15, requested by the owner in `app-financas`) |
| FF2-7 | Exception to FNF1: the infrastructure bootstrap (accounts, GCP project, OAuth, Supabase, Pluggy, Resend) is done by the **main session** with the owner approving each command. Secret values are typed by the owner in their own terminal, never seen by the agent. Factory workers still have no access |
