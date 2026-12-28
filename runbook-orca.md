<!-- fabrica: vX.Y.Z -->
# Orca runbook: levels 0, 1 and 2

Step by step to run a task in the factory, for any product. The Orca commands were checked on 2026-12-13 with `orca agent-context` and `orca <command> --help` (the result of each one is in "Quick reference", at the end). What the CLI does not offer is marked **not supported**; nothing here is made up.

Conventions (Git Bash; `orca` and `gh` on the PATH):

```bash
BASE=~/projects                          # where the repositories live on this machine
FAB=$BASE/fabrica                        # the factory, at the product's tag
PROD=$BASE/<product>                     # local product folder
FABRICA="$FAB/.venv/Scripts/fabrica"     # factory CLI
export PYTHONUTF8=1                      # correct accents in Python pipes
```

`<BASE>` in the Orca commands is the same path in Windows format (e.g. `C:/Users/<you>/projects`).

Follow the levels in the order of "Flow by level" in the design. The owner is the one who changes levels (`<product>/.fabrica/levels.md`).

## Before anything else (once per product)

### A. Create the labels on GitHub

Run once per product repository (`--force` updates it if it already exists):

```bash
R=<owner>/<product>
for t in light standard strong; do gh label create "tier:$t" --repo "$R" --color 1D76DB --description "Task tier" --force; done
for n in 0 1 2 3; do gh label create "cycle:$n" --repo "$R" --color FBCA04 --description "Fix cycle $n" --force; done
gh label create needs-human --repo "$R" --color D93F0B --description "Stopped: needs the owner" --force
gh label create level-2 --repo "$R" --color 0E8A16 --description "PR eligible for auto-merge (level 2)" --force
```

There is no `cycle:4` label: the 4th cycle becomes `needs-human` (step "Fix cycles").

### B. Register the product in Orca

Orca only creates worktrees in registered repositories. Check and, if it is missing, register it:

```bash
orca repo list
orca repo add --path "<BASE>/<product>"      # only if it is not in the list
```

Note the repository selector (`path:<BASE>/<product>` or `id:<id>` from `orca repo list`).

### C. Mark the product as trusted in Codex

The project's `.codex/config.toml` (copied from `templates/codex-config.toml`) **only applies in a trusted project**. Edit the user's `~/.codex/config.toml`:

```toml
[projects."<BASE>/<product>"]
trust_level = "trusted"
```

The reviewer's worktree is at another path. After creating it (step "Create the worktree"), get the real path and repeat the block above for it:

```bash
orca worktree show --worktree branch:t-xx --json
```

I did not check whether Codex inherits the main repository's trust for worktrees; treat each worktree as untrusted until you mark it.

**Command-line options (`-c sandbox_mode=... -c approval_policy=...`): not supported.** `orca agent launch --help` and `orca worktree create --help` have no flag for extra agent arguments (only `--agent`, `--model`, `--effort`, `--prompt`, `--surface`, `--focus`). So the only protection for Codex through Orca is (C) above: if the worktree is not marked as trusted, Codex ignores `sandbox_mode = "workspace-write"` and `approval_policy = "on-request"` and uses its own default. **Confirm the trust before each reviewer launch.**

**Codex network (decided on 2026-12-13):** the template sets `network_access = false` and it stays that way. Codex does not run `gh`: the diff goes in the prompt, the reviewer writes the report to `.review/pr-<n>.md` (the `.review/` folder is in the product's `.gitignore`) and **whoever launched the reviewer publishes it**. Reason: the reviewer reads code and the diff, and without network access it has no way to send anything out.

### C2. Agent permission in Orca (BLOCKING)

Found on 2026-12-13, in the first real review (lavnicki/app-financas#2): Orca launches Codex in **`permissions: YOLO mode`** (no sandbox and no approval), overriding the project's `.codex/config.toml`. The source is the Orca setting `agentPermissionDefault = "full-access"` (with `agentPermissionOverrides` empty; the native chat is also on `nativeChatPermissionMode = "full-access"`).

Before any task with data or code that is not yours: in **Orca Settings → agent permission**, change the default (or create an override for `codex` and `claude`) to a mode with sandbox/approval. Then launch Codex and check the `permissions:` line at the top of the terminal (`orca terminal read --terminal <handle>`): **it must not say `YOLO mode`**. There is no CLI command for this setting (not supported).

Note: the Codex account is managed by Orca, which uses its own `CODEX_HOME` (`%APPDATA%\orca\codex-accounts\<id>\home`). The trust from step C has to be in the `config.toml` of **that** folder, not (only) in `~/.codex/config.toml`.

### D. Pin the factory version

`<product>/.fabrica/version` holds the factory tag in use (e.g. `v0.2.3`). Before **each** task, confirm the factory folder is at that tag:

```bash
cat "$PROD/.fabrica/version"
git -C "$FAB" describe --tags
```

The two values must be equal. If they are not: `git -C "$FAB" checkout <product-tag>` and only then continue.

### E. Models (Orca's real ids)

Checked with `orca agent models --agent claude` and `orca agent models --agent codex`. The table comes from `executors.md`; if `executors.md` changes, change only the ids here.

| Role | Tier | Agent | `--model` |
|---|---|---|---|
| Builder | light | `claude` | `claude-haiku-5-5` |
| Builder | standard | `claude` | `claude-sonnet-5-5` |
| Builder | strong | `claude` | `claude-opus-5-5` (the main session builds; the owner follows along) |
| Reviewer, Codex month | all | `codex` | omit `--model` (Orca's default: `gpt-6.3-astra`); for `strong`, `--model gpt-6.3-astra --effort high` (`--effort` requires `--model`) |
| Reviewer, afterwards | light | `claude` | `claude-sonnet-5-5` |
| Reviewer, afterwards | standard and strong | `claude` | `claude-opus-5-5` (for `strong` the builder stays on `claude-sonnet-5-5`) |

Check the list at the time: `orca agent installed` (agent ids: `claude`, `codex`, `copilot`) and `orca agent models --agent <id>`.

### F. How to build the prompt

`orca agent launch` takes the initial prompt **only as text** in `--prompt <text>`. There is no flag to read from a file (not supported). Build the text in the shell with `$(cat ...)`.

The task block comes out of `fabrica task-to-issue ... --dry-run`, which prints the `gh issue create` arguments as JSON; the value after `--body` is the block:

```bash
TASKS="$PROD/specs/<feature>/tasks.md"
ID=T-05                                   # task id
N=<issue-number>                          # number returned by task-to-issue
BRANCH=t-05                               # id in lower case

TASK_BLOCK="$("$FABRICA" task-to-issue "$TASKS" "$ID" --dry-run \
  | python -c "import json,sys; a=json.load(sys.stdin); print(a[a.index('--body')+1])")"

TIER=$("$FABRICA" task-to-issue "$TASKS" "$ID" --dry-run \
  | python -c "import json,sys; a=json.load(sys.stdin); print([a[i+1] for i,x in enumerate(a) if x=='--label' and a[i+1].startswith('tier:')][0])")
```

**How it is done in practice (2026-12-13):** passing long text with line breaks and backticks through `orca.cmd` is fragile. Save the full prompt in `<worktree>/.review/prompt-<id>.md` (a folder outside git) and pass a short `--prompt`: `"Read the file .review/prompt-<id>.md in this folder and follow its instructions exactly."`. The diff goes in `.review/pr-<n>.diff` (`gh pr diff <n> > ...`). That is how it worked in the first Codex review.

## Level 0: the owner reviews and merges

Flow from the table: the owner creates the issue, creates the worktree and launches the builder, reviews, and merges.

1. **Version.** Step D above.
2. **Create the issue.** The labels `tier:<tier>` and `cycle:0` come from the command itself:
   ```bash
   "$FABRICA" task-to-issue "$TASKS" "$ID" --repo <owner>/<product> --dry-run   # check
   "$FABRICA" task-to-issue "$TASKS" "$ID" --repo <owner>/<product>             # creates; prints the URL (N = number)
   ```
3. **Create the worktree** for the `t-xx` branch, linked to the issue:
   ```bash
   orca worktree create --repo path:<BASE>/<product> --name t-05 --branch t-05 \
     --base-branch main --issue "$N" --no-parent --json
   ```
4. **Usage meter (G6).** Before launching, look at the usage meter in Orca's interface; pause at ~80% of the window. **There is no CLI command for subscription usage** (not supported): `orca status`, `orca agent-context` and `orca account list` do not expose usage or limits.
5. **Launch the builder** (Claude Code, the tier's model) with `roles/builder.md` + the task:
   ```bash
   MODEL=claude-sonnet-5-5                  # standard; see the table in step E
   PROMPT="$(cat "$FAB/roles/builder.md"; printf '\n\n---\n# Task (issue #%s, Cycle: 1)\n\n%s\n' "$N" "$TASK_BLOCK")"
   orca agent launch --agent claude --worktree branch:t-05 --model "$MODEL" \
     --surface terminal --focus --prompt "$PROMPT" --json
   ```
   Equivalent shortcut, creating the worktree and the agent at once: `orca worktree create ... --agent claude --model "$MODEL" --prompt "$PROMPT"`.
6. **Follow along.** `orca agent list --worktree branch:t-05` shows the state (`working`, `blocked`, `waiting`, `done`) and the session id; `orca agent read <id>` reads what the agent said; `orca terminal wait --terminal <handle> --for tui-idle` waits for the agent to stop (the handle comes from `orca terminal list --worktree branch:t-05`). The builder opens the PR with `Task:`, `Requirements:`, `Builder:` and `Cycle:`.
7. **Review and merge** (the owner): `gh pr diff <n>`, look at CI (G1 to G4) and merge in GitHub's interface. At level 0 the automatic reviewer does not run; gate G3 (`review-gate`) requires a `REVIEW: APPROVED`, so the owner can publish their own review in the `roles/reviewer.md` format or launch Codex as in level 1.
8. **Fix cycle.** If changes are requested, the owner decides: see "Fix cycles" in level 1; the same label rules apply.
9. **After the merge:** record it in LEARNINGS (owner) and update `<product>/.fabrica/levels.md` (step "After the merge" in level 1).

## Level 1: the owner launches Codex as reviewer

Steps 1 to 6 of level 0, plus:

### Launch the reviewer (Codex) in the same worktree

A **new** session (never the builder's). The prompt is `roles/reviewer.md` + `checklists/review.md` + the task block + the PR diff:

```bash
PR=<pr-number>
CYCLE=1                                   # current cycle (the issue's cycle:n label)

# G6: check Orca's meter (there is no command) and Codex's trust in the worktree (step C)
PROMPT="$(cat "$FAB/roles/reviewer.md"; printf '\n\n---\n'; cat "$FAB/checklists/review.md"; \
  printf '\n\n---\n# Task (issue #%s, PR #%s, Cycle: %s)\n\n%s\n\n---\n# PR diff\n\n```diff\n' "$N" "$PR" "$CYCLE" "$TASK_BLOCK"; \
  gh pr diff "$PR" --repo <owner>/<product>; printf '```\n')"

WT=$(orca worktree show --worktree branch:t-05 --json | python -c "import json,sys; print(json.load(sys.stdin)['result']['worktree']['path'])")
mkdir -p "$WT/.review" && printf '%s' "$PROMPT" > "$WT/.review/prompt-pr$PR.md"

orca agent launch --agent codex --worktree branch:t-05 \
  --surface terminal --focus --json \
  --prompt "Read the file .review/prompt-pr$PR.md in this folder and follow its instructions exactly."
# strong: add  --model gpt-6.3-astra --effort high   (--effort on its own is refused)
```

The prompt goes in a file because the diff exceeds the Windows command-line limit (~32 thousand characters). In the `path:` selector, use the absolute Windows path (`path:C:/Users/...`); the Git Bash form (`/c/Users/...`, as `$PWD` gives it) returns `selector_not_found`.

We do not pass `-c sandbox_mode=...`: the Orca CLI does not forward arguments to Codex (see section C at the start). When the reviewer finishes, **the owner publishes** the report it wrote:

```bash
gh pr review "$PR" --repo <owner>/<product> --comment --body-file "$WT/.review/pr-$PR.md"
```

The file has the fixed format `REVIEW: APPROVED | CHANGES_REQUESTED`, `Reviewer: codex/<model>`, `Cycle: <n>` and the `Findings`. It has to be a PR **review** (not a loose comment): gate G3 listens to `pull_request_review`.

Read the report: `orca agent list --worktree branch:t-05` (state `done`) and `orca agent read <id>`; or directly on the PR: `gh pr view <n> --comments`.

### Fix cycles (G6)

Each return to the builder moves the issue label from `cycle:n-1` to `cycle:n`:

```bash
gh issue edit "$N" --repo <owner>/<product> --add-label cycle:1 --remove-label cycle:0
gh issue edit "$N" --repo <owner>/<product> --add-label cycle:2 --remove-label cycle:1
gh issue edit "$N" --repo <owner>/<product> --add-label cycle:3 --remove-label cycle:2
```

After each `CHANGES_REQUESTED`: (1) move the label up, (2) check the meter, (3) relaunch the builder with the same prompt from step 5, changing `Cycle: n` and adding "Fix the review findings on PR #n" (use `gh pr view <n> --comments` to paste the findings), (4) relaunch the reviewer in a new session with `CYCLE` updated.

**On the 4th cycle** (that is, the reviewer requested changes with the issue already at `cycle:3`), stop and mark it:

```bash
gh issue edit "$N" --repo <owner>/<product> --add-label needs-human --remove-label cycle:3
```

Do not relaunch anyone. The owner decides: respecify the task (FRK4), move up the tier (a task that fails twice moves up one tier, FR11) or take it over.

### After the merge: record the agreement

Update `<product>/.fabrica/levels.md` (and commit it in the product):

- The owner **agreed** with the reviewer (approved what it approved, or requested what it requested): add 1 to `Agreements in a row`. At 10, the owner decides whether to move up to level 2 and records it in the History.
- The owner **disagreed** (the reviewer approved something the owner refused, or the owner found an error the reviewer did not see): `Agreements in a row: 0` and a proposed row for the factory's `LEARNINGS.md` (Caught by = `owner`; it counts as a reviewer failure). The agent never writes to the factory repository: the owner pastes the row and opens the PR there.
- A production regression from an auto-approved PR: move down one level, with a line in the History.

### Role swap (FR10)

During the Codex month, **on every 5th task** Codex builds and Claude reviews. Count the month's tasks:

```bash
gh pr list --repo <owner>/<product> --state merged --search "merged:>=$(date +%Y-%m)-01" --json number | python -c "import json,sys; print(len(json.load(sys.stdin)))"
```

If the total already merged is a multiple of 4 (the next one is the 5th, 10th...), swap:

- Builder: `orca agent launch --agent codex --worktree branch:t-xx --surface terminal --focus --prompt "$PROMPT"` with `builder.md`. The PR has `Builder: codex/<model>` (the `builder.md` prompt says to fill in `<executor>/<model>`).
- Reviewer: `orca agent launch --agent claude --model <id from the "Reviewer, afterwards" row> ...` with `reviewer.md`, new session.
- Record it in LEARNINGS with `Builder: codex/...`. Since the builder is Codex, the trust from step C applies to the builder and so does the "no network" rule: Codex commits in the worktree, and **the owner pushes and opens the PR** (`git -C <worktree> push -u origin t-xx` and `gh pr create --fill`, filling in `Builder: codex/<model>`).

## Level 2: coordinator in Orca, auto-merge

Prerequisite: `.fabrica/levels.md` at level 2 (10 agreements in a row) and the decision about automatic merging (below).

### Who does what

| Step | Who |
|---|---|
| Issue, worktree, builder, reviewer, cycles | Coordinator (Orca's main session, a Claude chat) |
| Launching the reviewer | Coordinator, when the builder signals `worker_done` |
| Merge | Automatic, if G1 to G4 are green and the `level-2` label is present (see the limitation) |
| LEARNINGS | Reviewer; the owner reviews every week |

### Coordinator loop

First of all: `orca skills get orchestration` (the guide for the installed version) and `orca skills get orchestration --reference references/coordinator-loop.md`. Use `--environment local` in every command.

1. **Version** (step D) and **labels** (step A).
2. **Create the issue**: `"$FABRICA" task-to-issue "$TASKS" "$ID" --repo <owner>/<product>`.
3. **Create the Run and the task in Orca** (the task spec goes in a file, so it does not depend on quoting):
   ```bash
   orca orchestration run-create --environment local --objective "T-05 of <product>"
   # generate the file with the builder prompt (builder.md + task block), for example:
   { cat "$FAB/roles/builder.md"; printf '\n\n---\n# Task (issue #%s, Cycle: 1)\n\n%s\n' "$N" "$TASK_BLOCK"; } > /tmp/t-05-build.md
   orca orchestration task-create --environment local --spec-file /tmp/t-05-build.md --task-title "T-05 build" --json
   ```
4. **Meter (G6).** Before each dispatch: **there is no CLI command for usage**; the coordinator asks the owner in the chat ("is Orca's meter below 80%?") and only continues with a "yes". Above ~80%, pause.
5. **Dispatch the builder.** Two verified ways:
   - Design default: create the worktree (`orca worktree create ... --name t-05 --branch t-05 --json`), a terminal with the agent (`orca agent launch --agent claude --worktree branch:t-05 --model <id>` and `orca terminal list --worktree branch:t-05` for the handle) and dispatch:
     ```bash
     orca orchestration dispatch --environment local --task <task_id> --to <handle> --json
     ```
   - Shortcut: `orca orchestration worker-start --environment local --task <task_id> --worktree new-top-level --repo path:<BASE>/<product> --name t-05 --agent claude --model claude-sonnet-5-5 --json` (creates the worktree, the agent and the dispatch together).
   Then **end the turn**: Orca wakes the coordinator with the message. Do not poll.
6. **When the builder finishes** (`worker_done`, with `--outcome succeeded|failed`) the coordinator is woken. It reads with `orca orchestration check --environment local` (consumes the Run's inbox) or `orca orchestration inbox --run <run_id> --full` (re-reads what was already read), and `orca orchestration worker-read --dispatch <dispatch_id>` to see the output. If the builder has a question, it uses `orca orchestration ask`; the coordinator answers with `orca orchestration reply --id <msg_id> --body "..."`.
7. **Dispatch the reviewer** (Codex, new session, same worktree): check the meter (step 4), build the prompt as in level 1 and create another task + dispatch, or:
   ```bash
   orca orchestration worker-start --environment local --spec-file /tmp/t-05-review.md \
     --worktree branch:t-05 --agent codex --task-title "T-05 review" --json
   ```
   (`--worktree <selector>` accepts `branch:t-05`; for `strong`, `--model gpt-6.3-astra --effort high`.) The reviewer writes `.review/pr-<n>.md` and signals `worker_done`; the coordinator publishes it with `gh pr review <n> --comment --body-file <worktree>/.review/pr-<n>.md`.
8. **Cycles.** If `CHANGES_REQUESTED`: `gh issue edit "$N" --add-label cycle:n --remove-label cycle:n-1`, meter, and `orca orchestration send --to dispatch:<builder_id> --subject "fix the review of PR #n" --body-file findings.md` (the finished builder receives it as a new task and answers with `worker_done`); then a new reviewer. Maximum of 3 cycles. On the 4th: `gh issue edit "$N" --add-label needs-human --remove-label cycle:3` and **stop** (mark the task: `orca orchestration task-update --environment local --id <task_id> --status blocked --result needs-human`).
9. **Merge** (see the limitation). With `level-2` on the issue/PR and G1 to G4 green: `gh pr merge <n> --auto --squash`. With a delegated owner, this step is **always** step 4 of "Delegated owner" (`merge-check` + a merge tied to the SHA).
10. **Record:** as in level 1, the owner updates `.fabrica/levels.md`; an error caught by the owner or by production counts as a reviewer failure. The owner audits 1 in 5 approved PRs even at level 2 (FRK1).

### Automatic merge limitation (FQ7)

On GitHub Free, a private repository has no branch protection or auto-merge (FQ7). The way out adopted on 2026-12-15 is the delegated owner with `fabrica merge-check`, which works in both cases; `app-financas` and `fabrica` have been public since 2026-12-18. `gh pr merge --auto` exists in the CLI (checked in `--help`), but only works where the repository allows auto-merge. Without delegation and without auto-merge, the coordinator leaves the PR ready and the owner merges.

## Delegated owner (FR12)

Applies at any level, when `.fabrica/policy.toml` **on the product's default branch** says `delegated_owner = true` (the owner's decision, dated in the History of `levels.md`). The main session becomes the coordinator and makes, **without asking**, the decisions that belong to the owner at levels 0–2. Gates, the cycle cap and the usage cap **do not change**. Neither does the rest of the runbook: issue through `task-to-issue`, `cycle:n` labels, builder by tier (`executors.md`), reviewer in a new session, publishing the report.

**Policy.** `.fabrica/policy.toml` (template in `templates/policy.toml`) is what the machine reads; `levels.md` remains the record for people. Every policy change is the owner's decision and changes both files in the same PR (with the line in the History of `levels.md`); only the `Agreements in a row` counter is updated by the coordinator alone (step 6): `level` equal to `Current level`; `delegated_owner`; and, in `[checks]`, the **exact** names of the CI check runs that prove each gate G1–G4 (G1 and G2 have to run in the product's CI; without them, the delegated merge stays blocked).

**G3 in CI.** `merge-check` requires **all** runs of each check on the commit to pass (`skipped` also fails). That is why the G3 check (`review`) may only be created **after** the report: it lives in its own workflow, `templates/review-gate.yml`, triggered only by `pull_request_review`; `pr-gates.yml` keeps only `size`. Expected sequence: open the PR or push → only `size` runs; publish the report → `review` runs on that commit; new push → the new commit has no `review` until the next report (`merge-check` blocks). If the reviewer requests changes and then approves **the same commit**, the failed run is still there: make a new commit (the builder fixes it; with nothing to fix, an empty commit) and ask for the report again. Never remove G3 from `[checks]`.

**Record.** Every delegated decision becomes a comment **before** it is carried out, on the PR or, if it does not exist yet, on the issue. If the comment fails, the decision is not carried out:

```bash
gh pr comment <n> --repo <owner>/<product> --body "Delegated decision: <decision> — <reason>"
gh issue comment "$N" --repo <owner>/<product> --body "Delegated decision: <decision> — <reason>"   # no PR yet
```

What changes in each step:

1. **Review at level 0.** The coordinator does not review: it launches the reviewer as in level 1 (new session, executor or model different from the builder) and publishes the report.
2. **Meter (G6), per executor.** Before each launch **and before the main session starts a build** (`strong` task), read the usage **of the account that will run the work**. Codex: Orca uses its own `CODEX_HOME` (section C2); check that there is **one** account folder and read its most recent log:
   ```bash
   ACCOUNTS=$(ls -d "$APPDATA"/orca/codex-accounts/*/home); [ "$(echo "$ACCOUNTS" | wc -l)" -eq 1 ] || echo "more than one account: stop and confirm with the owner"
   F=$(ls -t "$ACCOUNTS"/sessions/*/*/*/*.jsonl | head -1)
   python - "$F" <<'EOF'
   import json, math, sys, time
   last = None
   for line in open(sys.argv[1], encoding="utf-8"):
       try:
           ev = json.loads(line)
       except ValueError:  # unreadable line (e.g. truncated): invalidates the previous sample
           last = None
           continue
       p = ev.get("payload") if isinstance(ev, dict) else None
       if isinstance(p, dict) and p.get("type") == "token_count":
           last = p.get("rate_limits")  # the MOST RECENT one, even if invalid
   now, ok = time.time(), True
   for name in ("primary", "secondary"):
       w = last.get(name) if isinstance(last, dict) else None
       u = w.get("used_percent") if isinstance(w, dict) else None
       if not (type(u) in (int, float) and math.isfinite(u) and u >= 0
               and type(w.get("resets_at")) is int):  # bool, negative and NaN do not count
           sys.exit("no valid reading: stop and ask the owner")
       print(name, w["used_percent"], w["resets_at"])
       ok = ok and (w["used_percent"] < 80 or w["resets_at"] <= now)
   sys.exit(0 if ok else "above 80%: do not start")
   EOF
   ```
   The script reads **only the most recent usage event** (`token_count`) of the most recent log: `primary` is the 5 h window, `secondary` the weekly one, `used_percent` the usage and `resets_at` the renewal in Unix seconds (a window whose `resets_at` has passed is renewed). It exits with an error if any window is at 80% or more, or if the reading fails (event without `rate_limits`, null window or a field of another type); in that case, do not use an earlier sample. Only start with exit code 0. **Without a valid reading for that account** (more than one account, missing file, script with a read error) and for Claude, which has no reading (FQ2), including for the main session itself: ask the owner whether Orca's meter is below 80% and until when the window lasts; the answer is valid until that time. Only a cycle already in progress may finish without a new reading (FR8).
3. **Limit reached.** If an agent shows "usage limit" or "rate limit" (`orca terminal read --terminal <h>`), close the terminal (`orca terminal close --terminal <h>`); at the "Switch to ...?" prompt do not change the model from `executors.md`. Wait for the renewal **of the window that limited that executor** (Codex: the `resets_at` from step 2; Claude: the owner's confirmation) in a background command of the coordinator, which wakes the session when it ends:
   ```bash
   until [ "$(date +%s)" -ge <resets_at> ]; do sleep 60; done
   ```
   Then redo step 2 and resume the **same** task in the existing worktree, with the same `Cycle:`:
   - Levels 0–1: `orca agent launch --agent <id> --worktree branch:<branch> ...` (never `--worktree new-top-level`).
   - Level 2: launch the agent in the same worktree, get the handle (`orca terminal list --worktree branch:<branch>`) and dispatch the same task again, `orca orchestration dispatch --environment local --task <task_id> --to <new handle> --json`; from then on follow the new `dispatch_id`.
4. **Merge.** At any level with delegation, including 2 (where it replaces step 9 of the loop), `fabrica merge-check` does the checking. It reads the policy **from the default branch** through the API (never the PR's) and only prints the head SHA (exit code 0, and nothing else on stdout) if: `delegated_owner = true`; at level 2, the PR has the `level-2` label; the cross review (G3) approves that same commit, with the PR's head and body equal before and after reading the reviews; and **every** name in `[checks]` passes (`completed`/`success`) in **all** runs on that commit. A block returns 1; a read failure returns 2. The messages are fixed and never repeat values read.
   ```bash
   R=<owner>/<product>; PR=<n>
   SHA=$("$FABRICA" merge-check --repo "$R" --pr "$PR") \
   && gh pr comment "$PR" --repo "$R" --body "Delegated decision: merge — merge-check approved G1-G4 and the review at $SHA" \
   && gh pr merge "$PR" --repo "$R" --merge --match-head-commit "$SHA"
   ```
   If any step fails, nothing is merged: fix the cause and run the block again. Stacked PR: before deleting the base branch, `gh pr edit <next> --base main`.
5. **Cycles.** With delegation, the label follows the PR's `Cycle:`: move the issue from `cycle:0` to `cycle:1` **before** the 1st build and move up one on each `CHANGES_REQUESTED`, before relaunching the builder. After the 2nd `CHANGES_REQUESTED`, if the builder got wrong something the spec already says, the coordinator may move up the tier for the 3rd cycle (record the decision; the count continues). **On the 3rd `CHANGES_REQUESTED`** (the issue already at `cycle:3`), do not relaunch anyone: the maximum is three builds and three reviews (FR8). Record and block, in this order, stopping if the record fails:
   ```bash
   gh pr comment "$PR" --repo "$R" --body "Delegated decision: respecify — <reason>" \
   && gh issue edit "$N" --repo "$R" --add-label needs-human \
   && if [ "<level>" = 2 ]; then orca orchestration task-update --environment local --id <task_id> --status blocked --result needs-human; fi
   ```
   The only delegated decision is to respecify: a new task in `tasks.md` (new `<ID>`, new issue, its own count), with the findings as requirements, reviewed like any PR; when it goes in, close the old PR with `Delegated decision: respecified in <new task>`. There is never a merge without `REVIEW: APPROVED`. `[minor]` findings from an approved review become a follow-up issue, without touching the approved PR.
6. **After the merge.** The coordinator updates `levels.md` (an agreement when it followed the reviewer) and proposes the LEARNINGS rows; changes to the factory follow the factory's normal flow (task, issue, reviewer).
7. **Still with the owner:** secrets and real data (FNF1, FNF2, FF2-7), moving up a level, new spending and changing the delegation or `policy.toml`. Every 5 PRs merged by delegation, the coordinator lists the numbers in the chat for the owner's audit (FRK1); if the owner disagrees, `delegated_owner = false` and `Agreements in a row: 0`.

## Weekly routine: LEARNINGS (F-T11)

Once a week, in the factory folder, for each product:

```bash
"$FABRICA" collect-learnings --repo <owner>/<product> --since YYYY-MM-DD
```

The command only **prints** the proposed rows (it writes to no file). The owner reviews them, pastes them into `learnings/YYYY-MM.md` and opens a PR in the factory; if it goes over 400 lines, split it into batches (G4). Only the synthesis and what escaped the reviewer or changed the process go into `LEARNINGS.md` (FR9). A recurring type (3 or more) becomes an item in `checklists/review.md` or an automatic rule. At the end of the Codex month: a summary at the top of `LEARNINGS.md` and the FQ3 decision in an ADR.

## Quick reference

Every command used above, with the result of checking it on this machine (2026-12-13). "Source" column: the `--help` (or run) the syntax was copied from.

| Command | Status | Source |
|---|---|---|
| `orca agent-context` | ✅ verified | run; it is the command schema |
| `orca status` | ✅ verified | `orca status --help` and a run (no usage/limit field) |
| `orca agent installed` | ✅ verified | `orca agent installed --help` (ids: `claude`, `codex`, `copilot`) |
| `orca agent models --agent <id>` | ✅ verified | `orca agent models --help` and a run |
| `orca repo list` | ✅ verified | `orca repo list --help` and a run |
| `orca repo add --path <path>` | ✅ verified | `orca repo add --help` |
| `orca worktree list` | ✅ verified | `orca worktree list --help` and a run |
| `orca worktree show --worktree <selector> --json` | ✅ verified | `orca worktree show --help` |
| `orca worktree create --repo path:<p> --name <n> --branch <b> --base-branch main --issue <n> --no-parent --json` | ✅ verified | `orca worktree create --help` |
| `orca worktree create ... --agent <id> --model <id> --prompt <text>` | ✅ verified | `orca worktree create --help` |
| `orca agent launch --agent <id> --worktree <selector> --model <id> --effort <level> --surface terminal --focus --prompt <text> --json` | ✅ verified | `orca agent launch --help` |
| `orca agent list --worktree <selector> [--state ...]` | ✅ verified | `orca agent list --help` |
| `orca agent read <id>` | ✅ verified | `orca agent read --help` |
| `orca terminal list --worktree <selector>` | ✅ verified | `orca terminal list --help` |
| `orca terminal wait --terminal <handle> --for tui-idle` | ✅ verified | `orca terminal wait --help` |
| `orca skills get orchestration [--reference ...]` | ✅ verified | run (`orca skills get orchestration`) |
| `orca orchestration run-create --objective <text>` | ✅ verified | `orca orchestration run-create --help` |
| `orca orchestration task-create --spec-file <file> --task-title <t>` | ✅ verified | `orca orchestration task-create --help` |
| `orca orchestration task-update --id <id> --status <s> --result <t>` | ✅ verified | `orca orchestration task-update --help` |
| `orca orchestration dispatch --task <id> --to <handle>` | ✅ verified | `orca orchestration dispatch --help` |
| `orca orchestration worker-start --spec-file ... --worktree ... --agent ...` | ✅ verified | `orca orchestration worker-start --help` |
| `orca orchestration worker-read --dispatch <id>` | ✅ verified | `orca orchestration worker-read --help` |
| `orca orchestration check` | ✅ verified | `orca orchestration check --help` |
| `orca orchestration inbox --run <id> --full` | ✅ verified | `orca orchestration inbox --help` |
| `orca orchestration send --to dispatch:<id> --subject ... --body-file ...` | ✅ verified | `orca orchestration send --help` |
| `orca orchestration ask` / `reply --id <msg>` | ✅ verified | `orca orchestration ask --help`, `reply --help` |
| `gh label create <name> --color --description --force` | ✅ verified | `gh label create --help` |
| `gh issue edit <n> --add-label --remove-label` | ✅ verified | `gh issue edit --help` |
| `gh pr review <n> --comment --body-file <file>` | ✅ verified | `gh pr review --help` |
| `gh pr diff <n>` | ✅ verified | `gh pr diff --help` |
| `gh pr list --state merged --search ... --json number` | ✅ verified | `gh pr list --help` |
| `gh pr merge <n> --auto --squash` | ✅ verified | `gh pr merge --help` (depends on the GitHub plan, FQ7) |
| `git -C "$FAB" describe --tags` | ✅ verified | run |
| `fabrica task-to-issue TASKS_MD ID [--repo] [--dry-run]` | ✅ verified | `fabrica task-to-issue --help` |
| `fabrica collect-learnings --repo --since` | ✅ verified | `fabrica collect-learnings --help` |
| Extra agent arguments (`-c sandbox_mode=...`, `-c approval_policy=...`) | ❌ not supported | `orca agent launch --help` and `orca worktree create --help` have no flag for it |
| Initial prompt read from a file (`--prompt-file`) | ❌ not supported | `orca agent launch --help`: only `--prompt <text>` |
| Subscription usage/limit meter through the CLI | ❌ not supported | `orca status --help`, `orca agent-context`, `orca account list --help`: no usage field; see the meter in Orca's interface (there is no CLI command) |
| Automatic merge on a private repository on GitHub Free | ❌ not supported | plan limitation (FQ7), not Orca's |
