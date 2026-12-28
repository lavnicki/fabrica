# Software factory — Tasks (levels 0–2)

> SDD Phase 4. Each task has to be executable by an agent **without access to the conversation** that produced the specs.
> Before any task, read `specs/fabrica/spec.md` and `specs/fabrica/design.md` (the sections cited in the task) and, after F-T2, `AGENTS.md`.
> Tiers: `light` (cheap model), `standard` (medium), `strong` (main session), `human` (the owner, with the main session alongside).
> Repository: **`fabrica`**, unless the task says `app-financas`. The `D:\projects\...` paths in old tasks are from the machine where they were done.
> **Status on 2026-12-24:** all tasks done, in `v0.2.2`. Open follow-ups: #22, #25, #28 and #29.
> Order: F-T1 → (F-T2 ∥ F-T3 ∥ F-T4) → (F-T5 ∥ F-T6) → F-T7 → F-T8 → F-T9 → F-T10. F-T11 can wait for the app's first PR.

- [x] **F-T1 Skeleton of the `fabrica` repository** — covers [FR5, F-ADR-07] — tier: light
  - files: create `pyproject.toml`, `src/fabrica_tools/__init__.py`, `src/fabrica_tools/cli.py`, `tests/test_smoke.py`, `scripts/check.py`, `.gitignore`, `README.md`
  - inputs/outputs:
    - `pyproject.toml`: hatchling build; `name = "fabrica-tools"`; `requires-python = ">=3.12"`; no runtime dependencies; `dev` extra = `pytest>=8.3`, `pytest-cov>=5.0`, `ruff>=0.7`, `mypy>=1.13`, `pre-commit>=4.0`, `detect-secrets>=1.5`; `[project.scripts] fabrica = "fabrica_tools.cli:main"`; `packages = ["src/fabrica_tools"]`.
    - `cli.py`: `main(argv: list[str] | None = None) -> int` with `argparse` and empty subcommands registered by name: `pr-size`, `review-gate`, `scan-sensitive`, `task-to-issue`, `collect-learnings` (each returns 2 with "não implementado" ("not implemented") until its own task).
    - ruff: `line-length = 100`, `target-version = "py312"`, `select = ["E","F","W","I","UP","B","SIM","RUF","S","PT"]`, `ignore = ["S101"]`, `"tests/**" = ["S"]`. mypy: `strict = true`, `mypy_path = "src"`, `packages = ["fabrica_tools"]`. pytest: `testpaths = ["tests"]`.
    - `scripts/check.py`: runs, with the current interpreter (`sys.executable -m ...`), `ruff check .`, `ruff format --check .`, `mypy` and `pytest --cov=fabrica_tools`, stopping at the first failure. It replaces `make`, which does not exist on the owner's Windows (decision of 2026-12-13).
    - `README.md`: what the factory is (1 paragraph), the design structure (section "`fabrica` repository") and how a product adopts it (link to F-T10).
  - follow: `specs/fabrica/design.md`, section "Two repositories"
  - do not touch: `specs/`
  - done when: `pip install -e ".[dev]" && python scripts/check.py` passes — test: `python scripts/check.py`

- [x] **F-T2 Roles, checklist, executors, LEARNINGS and base AGENTS** — covers [FR3, FR4, FR5, FR9, FR11, F-ADR-01] — tier: standard — (depends on F-T1) — [parallel with F-T3, F-T4]
  - files: create `AGENTS.md`, `CLAUDE.md`, `roles/builder.md`, `roles/reviewer.md`, `checklists/review.md`, `executors.md`, `LEARNINGS.md`, `templates/AGENTS.base.md`, `templates/levels.md`
  - inputs/outputs:
    - `templates/AGENTS.base.md` (rules common to every product), starting with `<!-- fabrica: vX.Y.Z -->`: **Rules you NEVER break**: (1) never read, create, print or ask for secrets, a real `.env`, credentials or real user data; (2) do not turn off or loosen gates, security/isolation tests or permissions; (3) do not change acceptance tests to make them pass: change the spec first; (4) logs never contain personal or financial data; (5) change only the files listed in the task; if you need another one, stop and ask; (6) one task per PR, with `Task:`, `Builder:` and `Cycle:` filled in. **SDD flow**: specs in `specs/<feature>/`, reference to `T-xx`/`R*` in commits.
    - `AGENTS.md` (the factory's own): the contents of `templates/AGENTS.base.md` + the map of this repository (design structure) + `python scripts/check.py`.
    - `CLAUDE.md`: `@AGENTS.md`.
    - `roles/builder.md` and `roles/reviewer.md`: the steps from `specs/fabrica/design.md`, section "Roles and executors", with the fixed format `REVIEW: APPROVED | CHANGES_REQUESTED` / `Reviewer:` / `Cycle:` / `Findings:` and severities `[blocker|major|minor]`. The reviewer does not edit code.
    - `checklists/review.md`: numbered list: file scope; test that would fail without the code; done criterion; AGENTS rules; data access through the product's authorized path; nothing sensitive in logs; no secret/real data; names and types match the task; PR ≤ 400 lines.
    - `executors.md`: the design's table of roles × tiers.
    - `LEARNINGS.md`: the design's columns **plus** `Project` (right after `Date`) and an empty "Summary by executor" section.
    - `templates/levels.md`: "Current level: 0", history table (date, from, to, reason), "Agreements in a row: 0".
  - follow: F-ADR-01, F-ADR-07; design, sections "Roles and executors", "Learning", "Level record"
  - do not touch: `src/`, `tests/`, `actions/`
  - done when: the files exist with the sections above — test: `grep -q "@AGENTS.md" CLAUDE.md && grep -q "REVIEW: APPROVED" roles/reviewer.md && grep -q "Project" LEARNINGS.md && python scripts/check.py`

- [x] **F-T3 Permission templates and pre-commit** — covers [FNF1, FNF2, FNF3] — tier: strong — (depends on F-T1) — [parallel with F-T2, F-T4]
  - files: create `templates/claude-settings.json`, `templates/codex-config.toml`, `.claude/settings.json` (a copy of the template, for the factory itself), `.pre-commit-config.yaml`, `.secrets.baseline`
  - inputs/outputs:
    - `templates/claude-settings.json` → `permissions.deny`: `Read(**/.env)`, `Read(**/.env.*)`, `Read(**/*secret*)`, `Read(**/*.pem)`, `Read(~/.config/gcloud/**)`, `Bash(gcloud secrets:*)`, `Bash(gcloud auth print-access-token:*)`, `Bash(gcloud auth print-identity-token:*)`, `Bash(supabase db dump:*)`, `Bash(psql:*)`; `permissions.allow`: `Read(**/.env.example)`. Before writing, confirm the current Claude Code permission syntax in the official documentation.
    - `templates/codex-config.toml`: `sandbox_mode = "workspace-write"`, `approval_policy = "on-request"`. Confirm the keys in the official Codex CLI documentation; if a key does not exist → record it on the PR, do not make it up.
    - pre-commit: `ruff`, `ruff-format`, `detect-secrets --baseline .secrets.baseline`.
  - follow: FNF1–FNF3; design, section "Secrets and real data"
  - do not touch: any file outside the list
  - done when: `pre-commit run --all-files` passes; the owner manually confirms that Claude Code is denied when it tries to read a test `.env` (note it on the PR) — test: `pre-commit run --all-files`
  - **done (2026-12-13), with recorded deviations:**
    - `Read(**/*secret*)` was **not** used: it would block `infra/secrets.tf` (which A-T23 has to edit) and `.secrets.baseline`. Instead: `*.pem`, `*.key`, `*.p12`, `client_secret*.json`, `*credentials*.json`, `*service-account*.json`, `*.tfstate*`, `dump-shape/**`, the gcloud config folder (Linux and Windows) and the Codex and Claude credentials.
    - The `.env.example` exception is made with a `!` negation **inside `deny`** (the docs say `allow` does not open an exception in `deny`). Added `blockReadsOutsideWorkingDirectories: true` and denied `printenv`/`env`/`pg_dump`.
    - Bash syntax `Bash(cmd *)` (the docs also accept `:*`). Codex keys confirmed in the docs; the project's `.codex/config.toml` **only applies if the project is marked as trusted** in the user's config (noted in the template; the F-T8 runbook passes the options with `-c`).
    - `ruff-check` hook (the id `ruff` is an old alias). detect-secrets baseline generated only over trackable files (1 false positive recorded in `specs/fabrica/tasks.md`).
    - Extra: `.gitattributes` (`* text=auto eol=lf`) so scripts and workflows do not go in with CRLF.
    - **Pending (owner):** open Claude Code in `D:\projects\fabrica`, ask it to read a test `.env` and confirm the refusal.

- [x] **F-T4 Sensitive data scanner (G2) + factory CI** — covers [FR7 G2] — tier: standard — (depends on F-T1) — [parallel with F-T2, F-T3]
  - files: create `src/fabrica_tools/scan_sensitive.py`, `tests/test_scan_sensitive.py`, `actions/scan-sensitive/action.yml`, `.github/workflows/ci.yml`
  - inputs/outputs:
    - Pure function `scan(files: dict[str, str], allowlist: set[str]) -> list[Finding]`, with `Finding(path, line, kind)` and `kind ∈ {"cpf","cnpj","card","email"}`. Patterns: CPF `\d{3}\.\d{3}\.\d{3}-\d{2}`; CNPJ `\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}`; card = 13–19 digits (with optional spaces or hyphens) that pass Luhn; e-mail outside `@example.com`/`@example.org`. An allowlist string is ignored, but not the rest of its line (F-T25).
    - CLI `fabrica scan-sensitive [--allowlist PATH]`: reads `git ls-files` from the current directory, ignores binaries, prints `path:line kind` and exits with 1 if there are findings.
    - `actions/scan-sensitive/action.yml` (composite): `actions/setup-python@v5` (3.12) → `pip install "${{ github.action_path }}/../.."` → `fabrica scan-sensitive --allowlist ${{ inputs.allowlist }}` (optional input, default `config/sensitive_allowlist.txt`, ignored if it does not exist).
    - The factory's `.github/workflows/ci.yml`: `push` on `main` and `pull_request`; Python 3.12; `pip install -e ".[dev]"`; `python scripts/check.py`; `pip-audit --skip-editable`; and the scanner itself over the factory.
  - follow: FR7; design, sections "Gates" and "Two repositories"
  - do not touch: `roles/`, `templates/`
  - done when: 100% coverage in `scan_sensitive.py`; factory CI green — test: `pytest tests/test_scan_sensitive.py -q --cov=fabrica_tools.scan_sensitive --cov-fail-under=100`

- [x] **F-T5 PR size gate (G4)** — covers [FR7 G4, F-ADR-04] — tier: standard — (depends on F-T4) — [parallel with F-T6]
  - files: create `src/fabrica_tools/pr_size.py`, `tests/test_pr_size.py`, `actions/pr-size/action.yml`
  - inputs/outputs:
    - Pure function `count_lines(numstat: str, excludes: list[str]) -> int`: sums additions + deletions from the `git diff --numstat` format, ignores binary lines (`-\t-\t`) and paths that match (`fnmatch`) `excludes`.
    - `DEFAULT_EXCLUDES = ["*.lock", "uv.lock", "tests/fixtures/**", "**/*.svg", "**/migrations/*_snapshot*"]`.
    - CLI `fabrica pr-size --base REF [--max 400] [--exclude GLOB ...]`: runs `git diff --numstat REF...HEAD` and prints `pr_size: <n> linhas (máx <max>)`. If `n > max`, exits with 1 and the message `PR grande demais: quebre a tarefa (F-ADR-04)`.
    - `actions/pr-size/action.yml` (composite): inputs `base` (required) and `max` (default `400`); installs the package from `github.action_path` and runs the CLI. The caller needs `actions/checkout` with `fetch-depth: 0`.
  - follow: F-ADR-04
  - do not touch: `scan_sensitive.py`
  - done when: tests cover 400 (passes), 401 (fails), exclusions and binaries — test: `pytest tests/test_pr_size.py -q`

- [x] **F-T6 Cross review gate (G3)** — covers [FR4, FR7 G3, F-ADR-02] — tier: standard — (depends on F-T4) — [parallel with F-T5]
  - files: create `src/fabrica_tools/review_gate.py`, `tests/test_review_gate.py`, `actions/review-gate/action.yml`
  - inputs/outputs:
    - Types: `Comment(author: str, created_at: datetime, body: str)`, `GateResult(ok: bool, reason: str)`.
    - Pure function `evaluate(pr_body: str, comments: list[Comment], last_commit_at: datetime) -> GateResult`. Rules: there is a comment with the line `REVIEW: APPROVED` created **after** `last_commit_at`; it has the line `Reviewer: <executor>/<model>`; the PR has `Builder: <executor>/<model>`; executor **or** model differ between Reviewer and Builder; the most recent approved comment does not contain `[blocker]`.
    - CLI `fabrica review-gate --repo OWNER/NAME --pr N`: fetches the body, the comments and the date of the last commit via `gh api` (uses `GH_TOKEN`), calls `evaluate` and exits with 1 printing the `reason`.
    - `actions/review-gate/action.yml` (composite): inputs `repo`, `pr` and `token`; exports `GH_TOKEN` and runs the CLI.
  - follow: F-ADR-02; the format in `roles/reviewer.md`
  - do not touch: `pr_size.py`
  - done when: tests cover a valid approval, an approval before the last commit, same executor and same model, `[blocker]` present and marker missing — test: `pytest tests/test_review_gate.py -q`

- [x] **F-T7 GitHub templates and `task-to-issue`** — covers [FR1, FR8, FNF5] — tier: standard — (depends on F-T5, F-T6)
  - files: create `templates/PULL_REQUEST_TEMPLATE.md`, `templates/ISSUE_TEMPLATE-task.md`, `templates/pr-gates.yml`, `src/fabrica_tools/task_to_issue.py`, `tests/test_task_to_issue.py`
  - inputs/outputs:
    - PR template with the fields `Task:`, `Requirements:`, `Builder:`, `Cycle:` and a done checklist (the items in `checklists/review.md`).
    - `templates/pr-gates.yml`: workflow with the triggers `pull_request` (`opened`, `synchronize`, `edited`) and `pull_request_review` (`submitted`, `edited`) — *changed during execution: a check triggered by `issue_comment` does not attach to the PR's commit, so the reviewer publishes the verdict as a PR review (`gh pr review --comment`)*; job `size` (checkout with `fetch-depth: 0` + `uses: <OWNER>/fabrica/actions/pr-size@<TAG>`, base `origin/${{ github.base_ref }}`); job `review` (`uses: <OWNER>/fabrica/actions/review-gate@<TAG>` with the `GITHUB_TOKEN` and `permissions: pull-requests: read`). `<OWNER>` and `<TAG>` stay as literal markers, which the product replaces when copying.
    - Pure function `parse_task(markdown: str, task_id: str) -> Task(id, title, tier, covers: list[str], body: str)`, which reads from `- [ ] **<ID> ` to the next `- [ ] **` or the end. CLI `fabrica task-to-issue TASKS_MD ID [--repo OWNER/NAME]`: `gh issue create --title "<ID> <title>" --label tier:<tier> --label cycle:0 --body <body>`.
  - follow: FR1; design, section "Flow by level"
  - do not touch: `roles/`, `actions/`
  - done when: `parse_task` tested with the tasks F-T1 and F-T5 **from this file** (read from disk in the test) — test: `pytest tests/test_task_to_issue.py -q`

- [x] **F-T8 Orca runbook** — covers [FR2, FR6, FR8, FR10, F-ADR-03] — tier: standard — (depends on F-T7)
  - *done on 2026-12-13: all commands checked (5 marked as not supported). Decided during execution: Codex runs without network access, writes the report to `.review/pr-<n>.md` and whoever launched it publishes it with `gh pr review`. The owner still has to run steps 1–5 on a real task (F-T10 is the first).*
  - files: create `runbook-orca.md`
  - inputs/outputs: step by step for levels 0, 1 and 2 following the design's "Flow by level" table, for a generic product (`<product>` = local folder). **Every Orca command has to be verified** with `orca agent-context` and `orca <command> --help` on this machine, copying the real syntax; whatever does not exist is marked "not supported". Cover:
    1. Read the tag in `<product>/.fabrica/version` and confirm that `D:\projects\fabrica` is at that tag (`git -C D:\projects\fabrica describe --tags`).
    2. Create the issue (`fabrica task-to-issue`).
    3. Create the worktree in Orca for the `t-xx` branch.
    4. Launch the builder (`claude`, the tier's model per `executors.md`) with the prompt = contents of `roles/builder.md` + the task block.
    5. Launch the reviewer (`codex`) in the same worktree with the prompt = contents of `roles/reviewer.md` + `checklists/review.md` + the task block + `gh pr diff`.
    6. Cycles: `gh issue edit --add-label cycle:n --remove-label cycle:n-1`; on the 4th cycle, `needs-human`.
    7. Check Orca's usage meter before each launch (G6, pause at ~80%).
    8. Role swap on every 5th task during the Codex month (FR10).
    9. After the merge: update `<product>/.fabrica/levels.md` (agreement).
    10. Every week: `fabrica collect-learnings` (F-T11).
    11. `gh label create` commands for `tier:light|standard|strong`, `cycle:0..3`, `needs-human` and `level-2`.
  - follow: F-ADR-03, F-ADR-07 ("Role prompts in Orca")
  - do not touch: any other file
  - done when: no runbook command is left unverified; the owner runs steps 1–5 on a real app task and confirms — test: owner review (note it in `LEARNINGS.md`)

- [x] **F-T9 GitHub: repositories, access to the actions, protection and release** — covers [FR1, FR7, F-ADR-07] — tier: human (owner + main session)
  - *done on 2026-12-13: private repositories created; access to the actions = `user`; labels created; tags v0.1.0…v0.1.3. No branch protection/auto-merge/environment (GitHub Free, FQ7): soft gates. The test PR (app-financas#2) downloaded the actions from the private factory; G3 blocked without a review, with a review by the builder itself and with CHANGES_REQUESTED, and unblocked with Codex's approval. The test found 3 factory bugs (YAML, date × commit, CRLF), fixed in v0.1.1–v0.1.3.*
  - steps:
    1. Create the **private** repositories `fabrica` and `app-financas` and push both. **The initial push goes straight to `main`, before turning on protection** (step 3): the factory's initial commit has ~2,300 lines and would be blocked by G4. From then on, everything goes in by PR.
    2. In `fabrica`: *Settings → Actions → General → Access* → "Accessible from repositories owned by the user". Create the tag `v0.1.0` after F-T1…F-T8.
    3. **Limitation found (GitHub Free):** on a private repository the API answers "Upgrade to GitHub Pro or make this repository public" for branch protection; *auto-merge* and a required environment reviewer are not available either. Until there is a decision (FQ7), the gates run in CI as **soft gates**: they turn red on the PR, but the block is guaranteed by the owner, who only merges with everything green (levels 0 and 1 are already manual merges). Original text of the step:
       In `app-financas`: protection on `main` (mandatory PR; `quality`, `size` and `review` checks required; no direct push or force-push); `prod` environment with the owner as required reviewer, only on `main`; enable *Allow auto-merge* (used only at level 2); labels from the runbook.
  - done when: in `app-financas`, a test PR that uses `pr-size@v0.1.0` and `review-gate@v0.1.0` **can download the actions from the private factory**; without `REVIEW: APPROVED` the PR is blocked and, with a valid approval, it is unblocked — test: test PR (result noted in `app-financas/.fabrica/levels.md`)

- [x] **F-T10 Adoption by `app-financas` (thin layer)** — covers [FR5, F-ADR-07] — tier: light — (depends on F-T8; repository: **app-financas**) — [must be the 1st task in the app, before A-T1]
  - *done on 2026-12-13 (app-financas#2, factory v0.1.3): 1st task with a Codex reviewer via Orca, 3 cycles. `.gitignore` with `.review/` and `.gitattributes` went into the initial commit.*
  - files (in `D:\projects\app-financas`): create `AGENTS.md`, `CLAUDE.md`, `.claude/settings.json`, `.codex/config.toml`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/ISSUE_TEMPLATE/task.md`, `.github/workflows/pr-gates.yml`, `.fabrica/levels.md`, `.fabrica/version`
  - inputs/outputs:
    - Copy from `D:\projects\fabrica\templates\` at the latest tag (at execution time: `v0.1.2`, which fixes the YAML of the `pr-size` action and G3 by commit): `claude-settings.json` → `.claude/settings.json`; `codex-config.toml` → `.codex/config.toml`; the PR/issue templates; `pr-gates.yml` (replacing `<OWNER>` with the GitHub owner and `<TAG>` with the tag); `levels.md` → `.fabrica/levels.md`.
    - `.fabrica/version`: the same tag.
    - The product's `AGENTS.md` = contents of `templates/AGENTS.base.md` + the **Product rules** section: (a) all database access goes through `finapp.db` and `user_session` (ADR-02); (b) never turn off RLS or the isolation tests; (c) only `providers/pluggy.py` talks to Pluggy and only `notify/resend.py` sends e-mail; (d) `rules/` is pure, no I/O. Plus the **Code map** (copy the "Components" table from `specs/app-financas/design.md`) and **Commands** (`python scripts/check.py`, `finapp migrate`, `finapp dev`).
    - `CLAUDE.md`: `@AGENTS.md`.
  - follow: F-ADR-01, F-ADR-07; `specs/app-financas/design.md`
  - do not touch: `specs/`, `src/`
  - done when: the files exist; `.fabrica/version` = the tag used, equal to both `@<tag>` references in `pr-gates.yml`; `pr-gates.yml` without the `<OWNER>`/`<TAG>` markers — test: `V=$(cat .fabrica/version) && ! grep -q "<OWNER>\|<TAG>" .github/workflows/pr-gates.yml && test "$(grep -c "@$V\$" .github/workflows/pr-gates.yml)" = 2 && test -f .fabrica/levels.md` *(test strengthened in cycle 1 of the Codex review, app-financas#2)*

- [x] **F-T11 `collect-learnings`** — covers [FR9] — tier: standard — (depends on F-T6) — can wait for the app's first PRs
  - files: create `src/fabrica_tools/collect_learnings.py`, `tests/test_collect_learnings.py`
  - inputs/outputs:
    - Pure function `parse_review(body: str) -> Review | None`, which extracts `status`, `reviewer`, `cycle` and `findings[(severity, location, problem)]` from the fixed format.
    - Pure function `to_rows(project: str, pr: PrInfo, reviews: list[Review]) -> list[str]`, which generates rows in the format of the `LEARNINGS.md` table (`Caught by = reviewer`).
    - CLI `fabrica collect-learnings --repo OWNER/NAME --since YYYY-MM-DD`: reads the closed PRs and the comments via `gh api` and **prints** the proposed rows (it does not write to the file). The owner pastes the rows and opens a PR in the factory.
  - follow: design, section "Learning"
  - do not touch: `LEARNINGS.md`
  - done when: tests with 3 sample comments (approved with no findings, changes with a blocker, comment outside the format) — test: `pytest tests/test_collect_learnings.py -q`

- [x] **F-T20 `merge_check`: policy in strict TOML and the delegated merge decision** — covers [FR12, FR7, F-ADR-02] — tier: strong — (depends on F-T6)
  - Respecification of F-T14 (PR #13), F-T15 (PR #15) and F-T18 (PR #17), all `needs-human` on the 3rd cycle (2026-12-15). The findings showed that reading the policy from free-form markdown (indentation, code block, link, BOM, Unicode space) never closes. So the policy the machine reads becomes a TOML file of its own. `levels.md` stays as the human record. Reading GitHub and the CLI are in F-T19, the local check in F-T16 and the documentation (including the `policy.toml` template) in F-T17.
  - files: create `src/fabrica_tools/merge_check.py`, `tests/test_merge_check.py`; edit `specs/fabrica/tasks.md` (only this entry and the count by tier)
  - inputs/outputs (pure functions, no network):
    - Format of `.fabrica/policy.toml`: `level = <integer 0-3>` (FR6), `delegated_owner = <true|false>` and the `[checks]` table with exactly `G1`, `G2`, `G3` and `G4`, each a non-empty list of check names (non-empty text, no surrounding spaces).
    - `parse_policy(text) -> Policy`: reads with `tomllib` (which refuses invalid syntax and duplicate keys) and refuses a missing or unknown key and any type other than the exact one (`level = true` or `"1"` do not count; `delegated_owner = 1` does not count; `checks = 1` does not count). A giant number or deep nesting (`tomllib`/Python errors) also make the policy invalid, with no exception escaping. Otherwise, `Policy.error` gives the reason.
    - `evaluate(policy, sha, labels, checks, review) -> GateResult`: blocks on a SHA that is not 40 hex; invalid policy; `delegated_owner = false`; level 2 (only it) without the `level-2` label; G3 (`review`) failed; a gate with a complete `<...>` marker (`Python < 3.13` is a valid name); `check local` (not supported yet; F-T16); a check missing or failed in **any** run in `checks` (name compared literally). Otherwise, it releases.
    - The reasons from `parse_policy` and `evaluate` are fixed texts (at most the gate name, G1–G4) and never repeat a value received: SHA, check name, TOML value or G3 reason.
  - follow: FR12 (delegated owner) is not yet in the `spec.md` on `main`: it comes in with F-T17 (spec, design and runbook). Until then, this entry is the current definition of what the code covers. `review_gate.GateResult`
  - do not touch: the other files in `src/`
  - done when: the tests cover the release (levels 1 and 3 without the label, level 2 with it, `Python < 3.13`), each block, a repeated key (also the revocation added before `[checks]`), a missing or unknown key, `g1`, each wrong type, empty list, empty name or name with surrounding spaces, `<nome>` blocked even with a passing run called `<nome>`, BOM, text that is not TOML, `checks` that is not a table, `level` with 5,000 digits, 600 nested lists, a green run next to a failed one of the same check, and reasons without a fictitious marker received — test: `pytest tests/test_merge_check.py -q && python scripts/check.py`

- [x] **F-T21 `fabrica merge-check`: reading GitHub and the CLI** — covers [FR12, FR7, F-ADR-02] — tier: strong — (depends on F-T20)
  - Second part of F-T18, split off in its 1st cycle because of G4; F-T18 was respecified in F-T20 (policy in `.fabrica/policy.toml`). F-T19 (PR #19) became `needs-human` on the 3rd cycle (2026-12-15) and was respecified here, with that cycle's findings as requirements.
  - files: edit `src/fabrica_tools/merge_check.py` (only add the reading and the CLI), `src/fabrica_tools/cli.py` and `tests/test_smoke.py` (register `merge-check`) and `specs/fabrica/tasks.md` (only this entry and the count by tier); create `tests/test_merge_check_run.py`
  - inputs/outputs:
    - `fabrica merge-check --repo OWNER/NAME --pr N`: prints **only** the released SHA on stdout and returns 0; blocks with 1 (F-T20's decision); a read failure returns 2.
    - Policy: `.fabrica/policy.toml` **from the default branch** (API, F-T20's `parse_policy`), never the PR's.
    - Checks: **all** runs on the commit (`check-runs?filter=all`, every page). A page without the `check_runs` list or a run without a textual `name` is a read failure.
    - Reviews: read by `merge_check.py` (every page); the G3 decision stays in `review_gate.evaluate`. Only a review not yet submitted (`submitted_at` missing or null) is ignored up front. Every submitted review is validated before anything is discarded: textual `body` (empty is only discarded after validation), non-empty textual `user.login`, `commit_id` of 40 hex, `submitted_at` in strict ISO 8601 with a time zone (offset up to 23:59). Any failure is a read failure.
    - PR: `pr view` (textual `headRefOid`, textual `labels[].name`) and `pulls/N` (`body` present, textual or null; missing is a read failure, `head.sha` of 40 hex) read and validated by `merge_check.py`; an invalid field is a read failure. Valid SHAs (`headRefOid`, `head.sha`, `commit_id`) are normalized to lower case on reading, because G3 compares the texts. Any exception while reading (including `RecursionError` from JSON nested too deep and invalid UTF-8 in the output of `gh`, which is read as bytes and decoded on the main thread) is a read failure (2), with the step's fixed message.
    - Head and body: the PR is read again **after** the last page of reviews; if the head or the body (and with it the `Builder:`) changed, it blocks through G3.
    - stderr: on a read failure, only the step and the field name, with fixed text; on a block, only F-T20's fixed reason. Never the value received or the exception text (AGENTS.md, rule 4).
  - follow: spec, FR12; `review_gate.py` (reuse of `evaluate` and `Comment`)
  - do not touch: the other files in `src/`; F-T20's part of `merge_check.py`
  - done when: the tests cover the release with only the SHA on stdout, the delegation revoked on the default branch, the failure to read the policy, the head changing before or during the reading of the reviews, a green rerun next to a failure or a pending check on different pages (the simulator only serves the following pages with `--paginate --slurp`), each invalid review and page (including page `{}`, null item, short or non-hexadecimal `commit_id`), each invalid PR field with the field name on stderr (including `body` missing on the first read and only on the reread, short and non-hexadecimal `head.sha`), an approval revoked by a valid, later `CHANGES_REQUESTED` on the 2nd page (return 1 with G3's fixed reason), the same revocation with the `commit_id` in upper case, the head in upper case released in lower case, the policy read by the exact call (default branch path, raw content, no `ref`), the `Builder:` changed to the reviewer's identity only on the reread (return 1, G3's fixed reason), a reviews response with 5,000 nested lists (return 2), a local subprocess that emits invalid UTF-8 (return 2, stderr equal to only the fixed message), the change request without `commit_id` on the 2nd page, the unsubmitted review ignored and a fictitious marker that does not appear on stderr (read failure, invalid `headRefOid` and malformed policy excerpt) — test: `pytest tests/test_merge_check_run.py -q && python scripts/check.py`

- [x] **F-T17 Document the delegated owner (FR12)** — covers [FR12, FR6, FR8, FR7] — tier: strong — (depends on F-T20, F-T21)
  - Respecification of the documentation part of F-T13 (PR #11, `needs-human` on the 3rd cycle), adjusted to what went in: policy in `.fabrica/policy.toml` (F-T20) and `fabrica merge-check` (F-T21). F-T16 (local check) was cancelled by a delegated decision (2026-12-15): FR7 already asks for G1 and G2 in the product's CI, and `check local` stays blocked in `merge-check`.
  - files: edit `specs/fabrica/spec.md` (FR12 and the FF2-9 row), `specs/fabrica/design.md` (note in "Flow by level", "Level record" and FRK7), `runbook-orca.md` (section "Delegated owner (FR12)" and step 9 of level 2), `templates/levels.md`, `AGENTS.md` (only the map), `templates/pr-gates.yml` (the `review` job goes away) and `specs/fabrica/tasks.md` (only this entry and the count by tier); create `templates/policy.toml` and `templates/review-gate.yml` (a workflow only for `pull_request_review`, with the `review` job)
  - inputs/outputs:
    - spec FR12: delegated decisions recorded before they are carried out (PR, or issue before the PR; record failed → not carried out); merge only with `merge-check` approving the commit (default branch policy in strict TOML, G1–G4 in CI, head and body unchanged, `level-2` at level 2) and `--match-head-commit`; level 0 review by an independent reviewer; tier only moves up for the 3rd cycle; 4th cycle only through respecification; usage cap per account, with the owner's confirmation when there is no valid reading; what stays with the owner.
    - runbook: the section with the record, G3 in CI (the `review` check is only created on the report, in its own workflow, without `skipped`; sequence open → report → new push; the same commit failed and later approved needs a new commit), the meter per account (a script that reads only the most recent usage event, invalidates the sample on an unreadable line, refuses a negative, non-finite or boolean percentage and fails without a valid reading), the limit reached, the `merge-check` → comment → merge block, the cycles and the respecification; with delegation, step 9 of level 2 is **always** that block.
    - `templates/levels.md`: how to count the delegated merge in `Agreements in a row` and reset it on an audit disagreement.
    - `templates/policy.toml`: `level = 0`, `delegated_owner = false` and `[checks]` with `<...>` in G1 and G2 (it blocks until the owner fills it in), `review` and `size` in G3 and G4 (jobs from `review-gate.yml` and `pr-gates.yml`).
  - follow: spec FR6, FR7, FR8; `merge_check.py`; PR #11 (previous text)
  - do not touch: `src/`, `tests/`
  - done when: `templates/policy.toml` passes `parse_policy` (valid, `delegated_owner = false`); spec, design, runbook and templates say the same thing about policy, merge and cycles — test: `python -c "import pathlib; from fabrica_tools.merge_check import parse_policy as p; r = p(pathlib.Path('templates/policy.toml').read_text(encoding='utf-8')); assert r.error is None and not r.delegated"` and `python scripts/check.py`

- [x] **F-T22 G4: third-party code exclusions declared by the product** — covers [FR7, F-ADR-04] — tier: standard — (depends on F-T2)
  - Reason: `app-financas` has to serve the official Pluggy Connect script without a CDN (5,328 lines, A-T20b); without an exclusion, no PR with the file passes G4.
  - files: edit `src/fabrica_tools/pr_size.py`, `tests/test_pr_size.py`, `actions/pr-size/action.yml`, `templates/pr-gates.yml` (comment with the example), `specs/fabrica/spec.md` (G4 line), `specs/fabrica/design.md` (gates table and F-ADR-04) and `specs/fabrica/tasks.md` (only this entry and the count by tier)
  - inputs/outputs:
    - `extra_exclude_error(pattern) -> str | None`: refuses an extra glob that is empty, has surrounding spaces, has no `/`, or whose 1st segment is empty, `.`, `..` or has `*`, `?` or `[`.
    - `run`: with any invalid extra glob, prints the exclusion and the reason on stderr and returns 2, without reading the diff; with valid globs, prints the list on stdout (it stays in the check's log) and adds them to the defaults.
    - `pr-size` action: `exclude` input (one glob per line, empty lines and `\r` ignored), passed through an environment variable, never interpolated in the script.
  - follow: FR7 (G4), F-ADR-04
  - do not touch: the default exclusions
  - done when: the tests cover the sum with the defaults, a `vendor` directory of 5,000 lines left out of the count, each refused form (`**`, `**/*.js`, `*.py`, `*/vendor/**`, without `/`, `/x/**`, `./x/**`, `../x/**`, `?` and `[` in the 1st segment, surrounding spaces, empty) without reading the diff, and an invalid one among valid ones — test: `pytest tests/test_pr_size.py -q && python scripts/check.py`

- [x] **F-T24 `scan-sensitive` linear on long lines (respecified)** — covers [FR7 (G2)] — tier: standard — (depends on F-T4)
  - Respecification of F-T23 (PR #33, `needs-human`). The new requirement comes from the 3rd cycle: the allowlist ignores the whole line, so the fictitious addresses in the new tests are built by concatenation (`AT = "@"`) and the allowlist does not change.
  - Reason: the e-mail regex restarts at each position of a sequence without `@` and rereads the whole sequence, which takes quadratic time. The base64 sourcemap in the Pluggy Connect bundle (one line of 595,824 characters, A-T20b in `app-financas`) ran for over 4 minutes without finishing.
  - files: edit `src/fabrica_tools/scan_sensitive.py` (only the e-mail regex), `tests/test_scan_sensitive.py` and `specs/fabrica/tasks.md` (only this entry and the count by tier)
  - inputs/outputs: `_email_domains(line)` visits each `@` once. The local part is the sequence of allowed characters right before it, cut at the end of the previous finding, as `finditer` would resume (e.g. a real address glued with `+` to the end of one from `example.org` is also found). The domain matches from the `@`. The result is the same as the old regex, in linear time.
  - follow: FR7 (G2)
  - do not touch: the CPF, CNPJ and card rules; `config/sensitive_allowlist.txt`
  - done when: a line of 300 thousand characters without `@` (letters, repeated `a.` and `9-`) and one with a real e-mail at the end are scanned in under 3 s each, with the same result; e-mails at the start, after `-`, in parentheses, right after an allowed one and those from `example.com`/`example.org` stay as before; on short lines, the domains found are equal to the old regex's; `fabrica scan-sensitive` passes on the repository itself without changing the allowlist — test: `pytest tests/test_scan_sensitive.py -q && python scripts/check.py`

- [x] **F-T25 `scan-sensitive`: the allowlist covers only the listed string (#29)** — covers [FR7 (G2)] — tier: standard — (depends on F-T24)
  - Reason: a line with an allowed string was skipped whole, so a second e-mail on it, or an address whose domain only starts with the allowed one (`exemplo.test.invalid`), passed G2.
  - files: edit `src/fabrica_tools/scan_sensitive.py`, `tests/test_scan_sensitive.py`, `config/sensitive_allowlist.txt` (only the comment) and `specs/fabrica/tasks.md` (only this entry, F-T4's rule and the count by tier)
  - inputs/outputs: an entry with `@` is compared with each e-mail found, never with the line: `@domain` allows any address in that exact domain (no subdomain, same letter case) and `local@domain` allows that address. Any other entry is removed from the line, when not glued to a letter or digit, before looking for CPF, CNPJ and card. What is left of the line is always scanned.
  - do not touch: the detection rules; the allowlist entries
  - done when: the tests cover the two cases of #29, a subdomain, another letter case, two addresses in both orders, an exact address, another kind of data next to an allowed e-mail, a second CPF next to an allowed one and allowed digits inside a longer number; `fabrica scan-sensitive` passes on this repository and on `app-financas` with the current allowlists — test: `pytest tests/test_scan_sensitive.py -q && python scripts/check.py`

## Count by tier
- light: 2 (F-T1, F-T10)
- standard: 10 (F-T2, F-T4, F-T5, F-T6, F-T7, F-T8, F-T11, F-T22, F-T24, F-T25)
- strong: 4 (F-T3, F-T20, F-T21, F-T17)
- human: 1 (F-T9)
