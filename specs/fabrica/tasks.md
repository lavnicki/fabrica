# Fábrica de software — Tasks (mínimo para os níveis 0–1)

> Fase 4 do SDD. Cada tarefa precisa ser executável por um agente **sem acesso à conversa** que gerou as specs.
> Antes de qualquer tarefa, leia `specs/fabrica/spec.md` e `specs/fabrica/design.md` (seções citadas na tarefa) e, depois de F-T2, o `AGENTS.md`.
> Tiers: `light` (modelo barato), `standard` (médio), `strong` (sessão principal), `human` (o dono, com a sessão principal ao lado).
> Repositório: **`fabrica`** (`D:\projects\fabrica`), salvo quando a tarefa disser `app-financas` (`D:\projects\app-financas`).
> Ordem: F-T1 → (F-T2 ∥ F-T3 ∥ F-T4) → (F-T5 ∥ F-T6) → F-T7 → F-T8 → F-T9 → F-T10. F-T11 pode esperar o primeiro PR do app.

- [x] **F-T1 Esqueleto do repositório `fabrica`** — covers [FR5, F-ADR-07] — tier: light
  - files: criar `pyproject.toml`, `src/fabrica_tools/__init__.py`, `src/fabrica_tools/cli.py`, `tests/test_smoke.py`, `scripts/check.py`, `.gitignore`, `README.md`
  - inputs/outputs:
    - `pyproject.toml`: build hatchling; `name = "fabrica-tools"`; `requires-python = ">=3.12"`; sem dependências de runtime; extra `dev` = `pytest>=8.3`, `pytest-cov>=5.0`, `ruff>=0.7`, `mypy>=1.13`, `pre-commit>=4.0`, `detect-secrets>=1.5`; `[project.scripts] fabrica = "fabrica_tools.cli:main"`; `packages = ["src/fabrica_tools"]`.
    - `cli.py`: `main(argv: list[str] | None = None) -> int` com `argparse` e subcomandos vazios registrados por nome: `pr-size`, `review-gate`, `scan-sensitive`, `task-to-issue`, `collect-learnings` (cada um devolve 2 com "não implementado" até a sua tarefa).
    - ruff: `line-length = 100`, `target-version = "py312"`, `select = ["E","F","W","I","UP","B","SIM","RUF","S","PT"]`, `ignore = ["S101"]`, `"tests/**" = ["S"]`. mypy: `strict = true`, `mypy_path = "src"`, `packages = ["fabrica_tools"]`. pytest: `testpaths = ["tests"]`.
    - `scripts/check.py`: roda, com o interpretador atual (`sys.executable -m ...`), `ruff check .`, `ruff format --check .`, `mypy` e `pytest --cov=fabrica_tools`, parando no primeiro que falhar. Substitui o `make`, que não existe no Windows do dono (decisão de 2026-12-13).
    - `README.md`: o que é a fábrica (1 parágrafo), a estrutura do design (seção "Repositório `fabrica`") e como um produto adota (link para F-T10).
  - follow: `specs/fabrica/design.md`, seção "Dois repositórios"
  - do not touch: `specs/`
  - done when: `pip install -e ".[dev]" && python scripts/check.py` passa — test: `python scripts/check.py`

- [x] **F-T2 Papéis, checklist, executores, LEARNINGS e AGENTS base** — covers [FR3, FR4, FR5, FR9, FR11, F-ADR-01] — tier: standard — (depends on F-T1) — [parallel with F-T3, F-T4]
  - files: criar `AGENTS.md`, `CLAUDE.md`, `roles/builder.md`, `roles/reviewer.md`, `checklists/review.md`, `executors.md`, `LEARNINGS.md`, `templates/AGENTS.base.md`, `templates/levels.md`
  - inputs/outputs:
    - `templates/AGENTS.base.md` (regras comuns a todo produto), começando com `<!-- fabrica: vX.Y.Z -->`: **Regras que você NUNCA quebra**: (1) nunca ler, criar, imprimir ou pedir segredos, `.env` real, credenciais ou dados reais de usuários; (2) não desligar nem afrouxar gates, testes de segurança/isolamento ou permissões; (3) não alterar testes de aceitação para passar: mude a spec antes; (4) logs nunca contêm dados pessoais nem financeiros; (5) só altere os arquivos listados na tarefa; se precisar de outro, pare e pergunte; (6) uma tarefa por PR, com `Task:`, `Builder:` e `Cycle:` preenchidos. **Fluxo SDD**: specs em `specs/<feature>/`, referência a `T-xx`/`R*` nos commits.
    - `AGENTS.md` (da própria fábrica): o conteúdo de `templates/AGENTS.base.md` + o mapa deste repositório (estrutura do design) + `python scripts/check.py`.
    - `CLAUDE.md`: `@AGENTS.md`.
    - `roles/builder.md` e `roles/reviewer.md`: os passos de `specs/fabrica/design.md`, seção "Papéis e executores", com o formato fixo `REVIEW: APPROVED | CHANGES_REQUESTED` / `Reviewer:` / `Cycle:` / `Findings:` e severidades `[blocker|major|minor]`. O revisor não edita código.
    - `checklists/review.md`: lista numerada: escopo de arquivos; teste que falharia sem o código; critério de pronto; regras do AGENTS; acesso a dados pelo caminho autorizado do produto; nada sensível em logs; sem segredo/dado real; nomes e tipos conforme a tarefa; PR ≤ 400 linhas.
    - `executors.md`: a tabela de papéis × tiers do design.
    - `LEARNINGS.md`: as colunas do design **mais** `Projeto` (logo após `Data`) e uma seção "Resumo por executor" vazia.
    - `templates/levels.md`: "Nível atual: 0", tabela de histórico (data, de, para, motivo), "Concordâncias seguidas: 0".
  - follow: F-ADR-01, F-ADR-07; design, seções "Papéis e executores", "Aprendizado", "Registro de nível"
  - do not touch: `src/`, `tests/`, `actions/`
  - done when: os arquivos existem com as seções acima — test: `grep -q "@AGENTS.md" CLAUDE.md && grep -q "REVIEW: APPROVED" roles/reviewer.md && grep -q "Projeto" LEARNINGS.md && python scripts/check.py`

- [x] **F-T3 Templates de permissão e pre-commit** — covers [FNF1, FNF2, FNF3] — tier: strong — (depends on F-T1) — [parallel with F-T2, F-T4]
  - files: criar `templates/claude-settings.json`, `templates/codex-config.toml`, `.claude/settings.json` (cópia do template, para a própria fábrica), `.pre-commit-config.yaml`, `.secrets.baseline`
  - inputs/outputs:
    - `templates/claude-settings.json` → `permissions.deny`: `Read(**/.env)`, `Read(**/.env.*)`, `Read(**/*secret*)`, `Read(**/*.pem)`, `Read(~/.config/gcloud/**)`, `Bash(gcloud secrets:*)`, `Bash(gcloud auth print-access-token:*)`, `Bash(gcloud auth print-identity-token:*)`, `Bash(supabase db dump:*)`, `Bash(psql:*)`; `permissions.allow`: `Read(**/.env.example)`. Antes de escrever, confirmar a sintaxe atual de permissões do Claude Code na documentação oficial.
    - `templates/codex-config.toml`: `sandbox_mode = "workspace-write"`, `approval_policy = "on-request"`. Confirmar as chaves na documentação oficial do Codex CLI; chave inexistente → registrar no PR, não inventar.
    - pre-commit: `ruff`, `ruff-format`, `detect-secrets --baseline .secrets.baseline`.
  - follow: FNF1–FNF3; design, seção "Segredos e dados reais"
  - do not touch: qualquer arquivo fora da lista
  - done when: `pre-commit run --all-files` passa; o dono confirma manualmente que o Claude Code é negado ao tentar ler um `.env` de teste (anotar no PR) — test: `pre-commit run --all-files`
  - **feito (2026-12-13), com desvios registrados:**
    - `Read(**/*secret*)` **não** foi usado: bloquearia `infra/secrets.tf` (que a A-T23 precisa editar) e `.secrets.baseline`. No lugar: `*.pem`, `*.key`, `*.p12`, `client_secret*.json`, `*credentials*.json`, `*service-account*.json`, `*.tfstate*`, `dump-shape/**`, a pasta de config do gcloud (Linux e Windows) e as credenciais do Codex e do Claude.
    - Exceção do `.env.example` feita com negação `!` **dentro do `deny`** (a doc diz que `allow` não abre exceção em `deny`). Adicionado `blockReadsOutsideWorkingDirectories: true` e negados `printenv`/`env`/`pg_dump`.
    - Sintaxe Bash `Bash(cmd *)` (a doc aceita também `:*`). Chaves do Codex confirmadas na doc; o `.codex/config.toml` do projeto **só vale se o projeto estiver marcado como confiável** no config do usuário (anotado no template; o runbook F-T8 passa as opções por `-c`).
    - Hook `ruff-check` (o id `ruff` é alias antigo). Baseline do detect-secrets gerado só sobre arquivos versionáveis (1 falso positivo registrado em `specs/fabrica/tasks.md`).
    - Extra: `.gitattributes` (`* text=auto eol=lf`) para scripts e workflows não irem com CRLF.
    - **Pendente (dono):** abrir o Claude Code em `D:\projects\fabrica`, pedir para ler um `.env` de teste e confirmar a recusa.

- [x] **F-T4 Scanner de dados sensíveis (G2) + CI da fábrica** — covers [FR7 G2] — tier: standard — (depends on F-T1) — [parallel with F-T2, F-T3]
  - files: criar `src/fabrica_tools/scan_sensitive.py`, `tests/test_scan_sensitive.py`, `actions/scan-sensitive/action.yml`, `.github/workflows/ci.yml`
  - inputs/outputs:
    - Função pura `scan(files: dict[str, str], allowlist: set[str]) -> list[Finding]`, com `Finding(path, line, kind)` e `kind ∈ {"cpf","cnpj","card","email"}`. Padrões: CPF `\d{3}\.\d{3}\.\d{3}-\d{2}`; CNPJ `\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}`; cartão = 13–19 dígitos (com espaços ou hífens opcionais) que passem no Luhn; e-mail fora de `@example.com`/`@example.org`. Uma linha que contenha uma string da allowlist é ignorada.
    - CLI `fabrica scan-sensitive [--allowlist PATH]`: lê `git ls-files` do diretório atual, ignora binários, imprime `path:line kind` e sai com 1 se houver achados.
    - `actions/scan-sensitive/action.yml` (composite): `actions/setup-python@v5` (3.12) → `pip install "${{ github.action_path }}/../.."` → `fabrica scan-sensitive --allowlist ${{ inputs.allowlist }}` (input opcional, padrão `config/sensitive_allowlist.txt`, ignorado se não existir).
    - `.github/workflows/ci.yml` da fábrica: `push` na `main` e `pull_request`; Python 3.12; `pip install -e ".[dev]"`; `python scripts/check.py`; `pip-audit --skip-editable`; e o próprio scanner sobre a fábrica.
  - follow: FR7; design, seções "Gates" e "Dois repositórios"
  - do not touch: `roles/`, `templates/`
  - done when: cobertura de 100% em `scan_sensitive.py`; CI da fábrica verde — test: `pytest tests/test_scan_sensitive.py -q --cov=fabrica_tools.scan_sensitive --cov-fail-under=100`

- [x] **F-T5 Gate de tamanho de PR (G4)** — covers [FR7 G4, F-ADR-04] — tier: standard — (depends on F-T4) — [parallel with F-T6]
  - files: criar `src/fabrica_tools/pr_size.py`, `tests/test_pr_size.py`, `actions/pr-size/action.yml`
  - inputs/outputs:
    - Função pura `count_lines(numstat: str, excludes: list[str]) -> int`: soma adições + remoções do formato `git diff --numstat`, ignora linhas binárias (`-\t-\t`) e caminhos que casem (`fnmatch`) com `excludes`.
    - `DEFAULT_EXCLUDES = ["*.lock", "uv.lock", "tests/fixtures/**", "**/*.svg", "**/migrations/*_snapshot*"]`.
    - CLI `fabrica pr-size --base REF [--max 400] [--exclude GLOB ...]`: roda `git diff --numstat REF...HEAD` e imprime `pr_size: <n> linhas (máx <max>)`. Se `n > max`, sai com 1 e a mensagem `PR grande demais: quebre a tarefa (F-ADR-04)`.
    - `actions/pr-size/action.yml` (composite): inputs `base` (obrigatório) e `max` (padrão `400`); instala o pacote a partir de `github.action_path` e roda o CLI. O chamador precisa de `actions/checkout` com `fetch-depth: 0`.
  - follow: F-ADR-04
  - do not touch: `scan_sensitive.py`
  - done when: testes cobrem 400 (passa), 401 (falha), exclusões e binários — test: `pytest tests/test_pr_size.py -q`

- [x] **F-T6 Gate de review cruzado (G3)** — covers [FR4, FR7 G3, F-ADR-02] — tier: standard — (depends on F-T4) — [parallel with F-T5]
  - files: criar `src/fabrica_tools/review_gate.py`, `tests/test_review_gate.py`, `actions/review-gate/action.yml`
  - inputs/outputs:
    - Tipos: `Comment(author: str, created_at: datetime, body: str)`, `GateResult(ok: bool, reason: str)`.
    - Função pura `evaluate(pr_body: str, comments: list[Comment], last_commit_at: datetime) -> GateResult`. Regras: existe um comentário com a linha `REVIEW: APPROVED` criado **depois** de `last_commit_at`; ele tem a linha `Reviewer: <executor>/<modelo>`; o PR tem `Builder: <executor>/<modelo>`; executor **ou** modelo diferentes entre Reviewer e Builder; o comentário aprovado mais recente não contém `[blocker]`.
    - CLI `fabrica review-gate --repo OWNER/NAME --pr N`: busca o corpo, os comentários e a data do último commit via `gh api` (usa `GH_TOKEN`), chama `evaluate` e sai com 1 imprimindo o `reason`.
    - `actions/review-gate/action.yml` (composite): inputs `repo`, `pr` e `token`; exporta `GH_TOKEN` e roda o CLI.
  - follow: F-ADR-02; o formato em `roles/reviewer.md`
  - do not touch: `pr_size.py`
  - done when: testes cobrem aprovado válido, aprovação anterior ao último commit, mesmo executor e mesmo modelo, `[blocker]` presente e marcador ausente — test: `pytest tests/test_review_gate.py -q`

- [x] **F-T7 Templates do GitHub e `task-to-issue`** — covers [FR1, FR8, FNF5] — tier: standard — (depends on F-T5, F-T6)
  - files: criar `templates/PULL_REQUEST_TEMPLATE.md`, `templates/ISSUE_TEMPLATE-task.md`, `templates/pr-gates.yml`, `src/fabrica_tools/task_to_issue.py`, `tests/test_task_to_issue.py`
  - inputs/outputs:
    - PR template com os campos `Task:`, `Requisitos:`, `Builder:`, `Cycle:` e um checklist de pronto (os itens de `checklists/review.md`).
    - `templates/pr-gates.yml`: workflow com gatilhos `pull_request` (`opened`, `synchronize`, `edited`) e `pull_request_review` (`submitted`, `edited`) — *alterado na execução: um check disparado por `issue_comment` não se prende ao commit do PR, por isso o revisor publica o veredito como review do PR (`gh pr review --comment`)*; job `size` (checkout com `fetch-depth: 0` + `uses: <OWNER>/fabrica/actions/pr-size@<TAG>`, base `origin/${{ github.base_ref }}`); job `review` (`uses: <OWNER>/fabrica/actions/review-gate@<TAG>` com o `GITHUB_TOKEN` e `permissions: pull-requests: read`). `<OWNER>` e `<TAG>` ficam como marcadores literais, que o produto substitui ao copiar.
    - Função pura `parse_task(markdown: str, task_id: str) -> Task(id, title, tier, covers: list[str], body: str)`, que lê do `- [ ] **<ID> ` até o próximo `- [ ] **` ou o fim. CLI `fabrica task-to-issue TASKS_MD ID [--repo OWNER/NAME]`: `gh issue create --title "<ID> <title>" --label tier:<tier> --label cycle:0 --body <body>`.
  - follow: FR1; design, seção "Fluxo por nível"
  - do not touch: `roles/`, `actions/`
  - done when: `parse_task` testado com as tarefas F-T1 e F-T5 **deste arquivo** (lido do disco no teste) — test: `pytest tests/test_task_to_issue.py -q`

- [x] **F-T8 Runbook do Orca** — covers [FR2, FR6, FR8, FR10, F-ADR-03] — tier: standard — (depends on F-T7)
  - *feito em 2026-12-13: todos os comandos conferidos (5 marcados como não suportados). Decidido na execução: o Codex roda sem rede, grava o parecer em `.review/pr-<n>.md` e quem o lançou publica com `gh pr review`. Falta o dono rodar os passos 1–5 numa tarefa real (F-T10 é a primeira).*
  - files: criar `runbook-orca.md`
  - inputs/outputs: passo a passo dos níveis 0, 1 e 2 conforme a tabela "Fluxo por nível" do design, para um produto genérico (`<produto>` = pasta local). **Cada comando do Orca precisa ser verificado** com `orca agent-context` e `orca <comando> --help` nesta máquina, copiando a sintaxe real; o que não existir fica marcado como "não suportado". Cobrir:
    1. Ler a tag em `<produto>/.fabrica/version` e confirmar que `D:\projects\fabrica` está nessa tag (`git -C D:\projects\fabrica describe --tags`).
    2. Criar a issue (`fabrica task-to-issue`).
    3. Criar o worktree no Orca para a branch `t-xx`.
    4. Lançar o construtor (`claude`, modelo do tier conforme `executors.md`) com o prompt = conteúdo de `roles/builder.md` + o bloco da tarefa.
    5. Lançar o revisor (`codex`) no mesmo worktree com o prompt = conteúdo de `roles/reviewer.md` + `checklists/review.md` + o bloco da tarefa + `gh pr diff`.
    6. Ciclos: `gh issue edit --add-label cycle:n --remove-label cycle:n-1`; no 4º ciclo, `needs-human`.
    7. Conferir o medidor de uso do Orca antes de cada lançamento (G6, pausa em ~80%).
    8. Inversão de papéis a cada 5ª tarefa no mês do Codex (FR10).
    9. Depois do merge: atualizar `<produto>/.fabrica/levels.md` (concordância).
    10. Toda semana: `fabrica collect-learnings` (F-T11).
    11. Comandos `gh label create` para `tier:light|standard|strong`, `cycle:0..3`, `needs-human` e `level-2`.
  - follow: F-ADR-03, F-ADR-07 ("Prompts dos papéis no Orca")
  - do not touch: qualquer outro arquivo
  - done when: nenhum comando do runbook deixa de ser verificado; o dono executa os passos 1–5 numa tarefa real do app e confirma — test: revisão do dono (anotar em `LEARNINGS.md`)

- [x] **F-T9 GitHub: repositórios, acesso às actions, proteção e release** — covers [FR1, FR7, F-ADR-07] — tier: human (dono + sessão principal)
  - *feito em 2026-12-13: repositórios privados criados; acesso às actions = `user`; labels criados; tags v0.1.0…v0.1.3. Sem proteção de branch/auto-merge/environment (GitHub Free, FQ7): gates brandos. O PR de teste (app-financas#2) baixou as actions da fábrica privada; G3 bloqueou sem review, com review do próprio construtor e com CHANGES_REQUESTED, e liberou com aprovação do Codex. O teste achou 3 bugs da fábrica (YAML, data × commit, CRLF), corrigidos em v0.1.1–v0.1.3.*
  - passos:
    1. Criar os repositórios **privados** `fabrica` e `app-financas` e fazer o push dos dois. **O push inicial vai direto para a `main`, antes de ligar a proteção** (passo 3): o commit inicial da fábrica tem ~2.300 linhas e seria barrado pelo G4. A partir daí, tudo entra por PR.
    2. Em `fabrica`: *Settings → Actions → General → Access* → "Accessible from repositories owned by the user". Criar a tag `v0.1.0` depois de F-T1…F-T8.
    3. **Limitação encontrada (GitHub Free):** em repositório privado a API responde "Upgrade to GitHub Pro or make this repository public" para proteção de branch; *auto-merge* e revisor obrigatório de environment também não ficam disponíveis. Enquanto não houver decisão (FQ7), os gates rodam no CI como **gates brandos**: ficam vermelhos no PR, mas quem garante o bloqueio é o dono, que só faz merge com todos verdes (níveis 0 e 1 já são merge manual). Texto original do passo:
       Em `app-financas`: proteção da `main` (PR obrigatório; checks `quality`, `size` e `review` obrigatórios; sem push direto nem force-push); environment `prod` com o dono como revisor obrigatório, só na `main`; habilitar *Allow auto-merge* (usado só no nível 2); labels do runbook.
  - done when: em `app-financas`, um PR de teste que usa `pr-size@v0.1.0` e `review-gate@v0.1.0` **consegue baixar as actions da fábrica privada**; sem `REVIEW: APPROVED` o PR fica bloqueado e, com aprovação válida, fica liberado — test: PR de teste (resultado anotado em `app-financas/.fabrica/levels.md`)

- [x] **F-T10 Adoção pelo `app-financas` (camada fina)** — covers [FR5, F-ADR-07] — tier: light — (depends on F-T8; repositório: **app-financas**) — [deve ser a 1ª tarefa no app, antes de A-T1]
  - *feito em 2026-12-13 (app-financas#2, fábrica v0.1.3): 1ª tarefa com revisor Codex via Orca, 3 ciclos. `.gitignore` com `.review/` e `.gitattributes` entraram no commit inicial.*
  - files (em `D:\projects\app-financas`): criar `AGENTS.md`, `CLAUDE.md`, `.claude/settings.json`, `.codex/config.toml`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/ISSUE_TEMPLATE/task.md`, `.github/workflows/pr-gates.yml`, `.fabrica/levels.md`, `.fabrica/version`
  - inputs/outputs:
    - Copiar de `D:\projects\fabrica\templates\` na tag mais recente (na execução: `v0.1.2`, que corrige o YAML da action `pr-size` e o G3 por commit): `claude-settings.json` → `.claude/settings.json`; `codex-config.toml` → `.codex/config.toml`; os templates de PR/issue; `pr-gates.yml` (substituindo `<OWNER>` pelo dono do GitHub e `<TAG>` pela tag); `levels.md` → `.fabrica/levels.md`.
    - `.fabrica/version`: a mesma tag.
    - `AGENTS.md` do produto = conteúdo de `templates/AGENTS.base.md` + a seção **Regras do produto**: (a) todo acesso ao banco passa por `finapp.db` e `user_session` (ADR-02); (b) nunca desligar RLS nem testes de isolamento; (c) só `providers/pluggy.py` fala com a Pluggy e só `notify/resend.py` envia e-mail; (d) `rules/` é pura, sem I/O. Mais o **Mapa de código** (copiar a tabela "Componentes" de `specs/app-financas/design.md`) e **Comandos** (`python scripts/check.py`, `finapp migrate`, `finapp dev`).
    - `CLAUDE.md`: `@AGENTS.md`.
  - follow: F-ADR-01, F-ADR-07; `specs/app-financas/design.md`
  - do not touch: `specs/`, `src/`
  - done when: os arquivos existem; `.fabrica/version` = tag usada, igual às duas referências `@<tag>` do `pr-gates.yml`; `pr-gates.yml` sem marcadores `<OWNER>`/`<TAG>` — test: `V=$(cat .fabrica/version) && ! grep -q "<OWNER>\|<TAG>" .github/workflows/pr-gates.yml && test "$(grep -c "@$V\$" .github/workflows/pr-gates.yml)" = 2 && test -f .fabrica/levels.md` *(teste reforçado no ciclo 1 do review do Codex, app-financas#2)*

- [x] **F-T11 `collect-learnings`** — covers [FR9] — tier: standard — (depends on F-T6) — pode esperar os primeiros PRs do app
  - files: criar `src/fabrica_tools/collect_learnings.py`, `tests/test_collect_learnings.py`
  - inputs/outputs:
    - Função pura `parse_review(body: str) -> Review | None`, que extrai `status`, `reviewer`, `cycle` e `findings[(severidade, local, problema)]` do formato fixo.
    - Função pura `to_rows(project: str, pr: PrInfo, reviews: list[Review]) -> list[str]`, que gera linhas no formato da tabela do `LEARNINGS.md` (`Pego por = reviewer`).
    - CLI `fabrica collect-learnings --repo OWNER/NAME --since YYYY-MM-DD`: lê os PRs fechados e os comentários via `gh api` e **imprime** as linhas propostas (não escreve no arquivo). O dono cola as linhas e abre um PR na fábrica.
  - follow: design, seção "Aprendizado"
  - do not touch: `LEARNINGS.md`
  - done when: testes com 3 comentários de exemplo (aprovado sem achados, mudanças com blocker, comentário fora do formato) — test: `pytest tests/test_collect_learnings.py -q`

- [ ] **F-T20 `merge_check`: política em TOML estrito e decisão do merge delegado** — covers [FR12, FR7, F-ADR-02] — tier: strong — (depends on F-T6)
  - Reespecificação da F-T14 (PR #13), da F-T15 (PR #15) e da F-T18 (PR #17), todas `needs-human` no 3º ciclo (2026-12-15). Os achados mostraram que ler a política de um markdown livre (recuo, bloco de código, link, BOM, espaço Unicode) não fecha. Por isso a política lida pela máquina passa a ser um arquivo TOML próprio. O `levels.md` segue como registro humano. A leitura do GitHub e a CLI ficam na F-T19, o check local na F-T16 e a documentação (inclusive o template do `policy.toml`) na F-T17.
  - files: criar `src/fabrica_tools/merge_check.py`, `tests/test_merge_check.py`; editar `specs/fabrica/tasks.md` (só esta entrada e a contagem por tier)
  - inputs/outputs (funções puras, sem rede):
    - Formato do `.fabrica/policy.toml`: `level = <inteiro 0-3>` (FR6), `delegated_owner = <true|false>` e a tabela `[checks]` com exatamente `G1`, `G2`, `G3` e `G4`, cada um uma lista não vazia de nomes de check (texto não vazio, sem espaço nas pontas).
    - `parse_policy(text) -> Policy`: lê com `tomllib` (que recusa sintaxe inválida e chave duplicada) e recusa chave ausente ou desconhecida e tipo diferente do exato (`level = true` ou `"1"` não valem; `delegated_owner = 1` não vale; `checks = 1` não vale). Número gigante ou aninhamento profundo (erros do `tomllib`/Python) também tornam a política inválida, sem exceção escapar. Senão, `Policy.error` diz o motivo.
    - `evaluate(policy, sha, labels, checks, review) -> GateResult`: bloqueia com SHA fora de 40 hex; política inválida; `delegated_owner = false`; nível 2 (só ele) sem o label `level-2`; G3 (`review`) reprovado; gate com um marcador `<...>` completo (`Python < 3.13` é nome válido); `check local` (ainda não suportado; F-T16); check ausente ou reprovado em **qualquer** execução de `checks` (nome comparado literalmente). Senão, libera.
    - Os motivos de `parse_policy` e `evaluate` são textos fixos (no máximo o nome do gate, G1–G4) e nunca repetem valor recebido: SHA, nome de check, valor do TOML ou motivo do G3.
  - follow: FR12 (dono delegado) ainda não está no `spec.md` da `main`: entra com a F-T17 (spec, design e runbook). Até lá, esta entrada é a definição vigente do que o código cobre. `review_gate.GateResult`
  - do not touch: os demais arquivos de `src/`
  - done when: os testes cobrem a liberação (níveis 1 e 3 sem o label, nível 2 com ele, `Python < 3.13`), cada bloqueio, chave repetida (também a revogação acrescentada antes de `[checks]`), chave ausente ou desconhecida, `g1`, cada tipo errado, lista vazia, nome vazio ou com espaço nas pontas, `<nome>` bloqueado mesmo com uma execução aprovada chamada `<nome>`, BOM, texto que não é TOML, `checks` que não é tabela, `level` com 5.000 algarismos, 600 listas aninhadas, uma execução verde junto de uma reprovada do mesmo check e motivos sem um marcador fictício recebido — test: `pytest tests/test_merge_check.py -q && python scripts/check.py`

- [ ] **F-T21 `fabrica merge-check`: leitura do GitHub e CLI** — covers [FR12, FR7, F-ADR-02] — tier: strong — (depends on F-T20)
  - Segunda parte da F-T18, separada no 1º ciclo dela pelo G4; a F-T18 foi reespecificada na F-T20 (política em `.fabrica/policy.toml`). A F-T19 (PR #19) ficou `needs-human` no 3º ciclo (2026-12-15) e foi reespecificada aqui, com os achados desse ciclo como requisitos.
  - files: editar `src/fabrica_tools/merge_check.py` (só acrescentar a leitura e a CLI), `src/fabrica_tools/cli.py` e `tests/test_smoke.py` (registrar `merge-check`) e `specs/fabrica/tasks.md` (só esta entrada e a contagem por tier); criar `tests/test_merge_check_run.py`
  - inputs/outputs:
    - `fabrica merge-check --repo OWNER/NAME --pr N`: imprime **só** o SHA liberado no stdout e devolve 0; bloqueia com 1 (decisão da F-T20); falha de leitura dá 2.
    - Política: o `.fabrica/policy.toml` **da branch padrão** (API, `parse_policy` da F-T20), nunca o do PR.
    - Checks: **todas** as execuções do commit (`check-runs?filter=all`, todas as páginas). Página sem a lista `check_runs` ou execução sem `name` textual é falha de leitura.
    - Reviews: lidos por `merge_check.py` (todas as páginas); a decisão do G3 continua em `review_gate.evaluate`. Só o review ainda não enviado (`submitted_at` ausente ou nulo) é ignorado de saída. Todo review enviado é validado antes de qualquer descarte: `body` textual (vazio só é descartado depois de validado), `user.login` textual não vazio, `commit_id` de 40 hex, `submitted_at` em ISO 8601 estrito com fuso (deslocamento de até 23:59). Qualquer falha é falha de leitura.
    - PR: `pr view` (`headRefOid` textual, `labels[].name` textual) e `pulls/N` (`body` presente, textual ou nulo; ausente é falha de leitura, `head.sha` de 40 hex) lidos e validados por `merge_check.py`; campo inválido é falha de leitura. SHAs válidos (`headRefOid`, `head.sha`, `commit_id`) são normalizados para minúsculas na leitura, porque o G3 compara os textos. Qualquer exceção na leitura (inclusive `RecursionError` de JSON aninhado demais e UTF-8 inválido na saída do `gh`, que é lida em bytes e decodificada na thread principal) é falha de leitura (2), com a mensagem fixa da etapa.
    - Head e corpo: o PR é lido de novo **depois** da última página de reviews; se o head ou o corpo (e com ele o `Builder:`) mudou, bloqueia pelo G3.
    - stderr: em falha de leitura, só a etapa e o nome do campo, com texto fixo; no bloqueio, só o motivo fixo da F-T20. Nunca o valor recebido nem o texto da exceção (AGENTS.md, regra 4).
  - follow: spec, FR12; `review_gate.py` (reuso de `evaluate` e `Comment`)
  - do not touch: os demais arquivos de `src/`; a parte da F-T20 em `merge_check.py`
  - done when: os testes cobrem a liberação com stdout só com o SHA, a delegação revogada na branch padrão, a falha ao ler a política, o head que muda antes ou durante a leitura dos reviews, uma reexecução verde junto de uma falha ou de um check pendente em páginas distintas (o simulador só entrega as páginas seguintes com `--paginate --slurp`), cada review e página inválidos (inclusive página `{}`, item nulo, `commit_id` curto ou não hexadecimal), cada campo inválido do PR com o nome do campo no stderr (inclusive `body` ausente na primeira leitura e só na releitura, `head.sha` curto e não hexadecimal), uma aprovação revogada por um `CHANGES_REQUESTED` válido e posterior na 2ª página (retorno 1 com o motivo fixo do G3), a mesma revogação com o `commit_id` em maiúsculas, o head em maiúsculas liberado em minúsculas, a política lida pela chamada exata (caminho da branch padrão, conteúdo bruto, sem `ref`), o `Builder:` trocado para a identidade do revisor só na releitura (retorno 1, motivo fixo do G3), uma resposta de reviews com 5.000 listas aninhadas (retorno 2), um subprocesso local que emite UTF-8 inválido (retorno 2, stderr igual só à mensagem fixa), o pedido de mudanças sem `commit_id` na 2ª página, o review não enviado ignorado e um marcador fictício que não aparece no stderr (falha de leitura, `headRefOid` inválido e trecho malformado da política) — test: `pytest tests/test_merge_check_run.py -q && python scripts/check.py`

- [ ] **F-T17 Documentar o dono delegado (FR12)** — covers [FR12, FR6, FR8, FR7] — tier: strong — (depends on F-T20, F-T21)
  - Reespecificação da parte de documentação da F-T13 (PR #11, `needs-human` no 3º ciclo), ajustada ao que entrou: política em `.fabrica/policy.toml` (F-T20) e `fabrica merge-check` (F-T21). A F-T16 (check local) foi cancelada por decisão delegada (2026-12-15): o FR7 já pede G1 e G2 no CI do produto, e `check local` segue bloqueado no `merge-check`.
  - files: editar `specs/fabrica/spec.md` (FR12 e a linha FF2-9), `specs/fabrica/design.md` (nota em "Fluxo por nível", "Registro de nível" e FRK7), `runbook-orca.md` (seção "Dono delegado (FR12)" e o passo 9 do nível 2), `templates/levels.md`, `AGENTS.md` (só o mapa), `templates/pr-gates.yml` (sai o job `review`) e `specs/fabrica/tasks.md` (só esta entrada e a contagem por tier); criar `templates/policy.toml` e `templates/review-gate.yml` (workflow só de `pull_request_review`, com o job `review`)
  - inputs/outputs:
    - spec FR12: decisões delegadas registradas antes de executar (PR, ou issue antes do PR; registro falhou → não executa); merge só com `merge-check` aprovando o commit (política da branch padrão em TOML estrito, G1–G4 no CI, head e corpo inalterados, `level-2` no nível 2) e `--match-head-commit`; revisão do nível 0 por revisor independente; tier sobe só para o 3º ciclo; 4º ciclo só por reespecificação; teto de uso por conta, com confirmação do dono sem leitura válida; o que continua com o dono.
    - runbook: a seção com o registro, o G3 no CI (check `review` só nasce no parecer, num workflow próprio, sem `skipped`; sequência abrir → parecer → novo push; mesmo commit reprovado e depois aprovado pede commit novo), o medidor por conta (script que lê só o evento de uso mais recente, invalida a amostra em linha ilegível, recusa percentual negativo, não finito ou booleano e falha sem leitura válida), o limite atingido, o bloco `merge-check` → comentário → merge, os ciclos e a reespecificação; com delegação, o passo 9 do nível 2 é **sempre** esse bloco.
    - `templates/levels.md`: como contar o merge delegado em `Concordâncias seguidas` e zerar na discordância da auditoria.
    - `templates/policy.toml`: `level = 0`, `delegated_owner = false` e `[checks]` com `<...>` em G1 e G2 (bloqueia até o dono preencher), `review` e `size` em G3 e G4 (jobs do `review-gate.yml` e do `pr-gates.yml`).
  - follow: spec FR6, FR7, FR8; `merge_check.py`; PR #11 (texto anterior)
  - do not touch: `src/`, `tests/`
  - done when: `templates/policy.toml` passa em `parse_policy` (válido, `delegated_owner = false`); spec, design, runbook e templates dizem a mesma coisa sobre política, merge e ciclos — test: `python -c "import pathlib; from fabrica_tools.merge_check import parse_policy as p; r = p(pathlib.Path('templates/policy.toml').read_text(encoding='utf-8')); assert r.error is None and not r.delegated"` e `python scripts/check.py`

- [ ] **F-T22 G4: exclusões de código de terceiros declaradas pelo produto** — covers [FR7, F-ADR-04] — tier: standard — (depends on F-T2)
  - Motivo: o `app-financas` precisa servir o script oficial do Pluggy Connect sem CDN (5.328 linhas, A-T20b); sem exclusão, nenhum PR com o arquivo passa no G4.
  - files: editar `src/fabrica_tools/pr_size.py`, `tests/test_pr_size.py`, `actions/pr-size/action.yml`, `templates/pr-gates.yml` (comentário com o exemplo), `specs/fabrica/spec.md` (linha do G4), `specs/fabrica/design.md` (tabela dos gates e F-ADR-04) e `specs/fabrica/tasks.md` (só esta entrada e a contagem por tier)
  - inputs/outputs:
    - `extra_exclude_error(pattern) -> str | None`: recusa glob extra vazio, com espaço nas pontas, sem `/`, ou cujo 1º segmento seja vazio, `.`, `..` ou tenha `*`, `?` ou `[`.
    - `run`: com algum glob extra inválido, imprime no stderr a exclusão e o motivo e devolve 2, sem ler o diff; com globs válidos, imprime a lista no stdout (fica no log do check) e os soma aos padrões.
    - Action `pr-size`: input `exclude` (um glob por linha, linhas vazias e `\r` ignorados), passado por variável de ambiente, nunca interpolado no script.
  - follow: FR7 (G4), F-ADR-04
  - do not touch: as exclusões padrão
  - done when: os testes cobrem a soma com os padrões, um diretório `vendor` de 5.000 linhas fora da conta, cada forma recusada (`**`, `**/*.js`, `*.py`, `*/vendor/**`, sem `/`, `/x/**`, `./x/**`, `../x/**`, `?` e `[` no 1º segmento, espaço nas pontas, vazio) sem ler o diff, e um inválido entre válidos — test: `pytest tests/test_pr_size.py -q && python scripts/check.py`

- [x] **F-T23 `scan-sensitive` linear em linhas longas** — substituída pela F-T24 (2026-12-18, decisão delegada: três `CHANGES_REQUESTED` no #33; o 3º recusou os fragmentos de domínio na allowlist).

- [ ] **F-T24 `scan-sensitive` linear em linhas longas (reespecificada)** — covers [FR7 (G2)] — tier: standard — (depends on F-T4)
  - Reespecificação da F-T23 (PR #33, `needs-human`). O requisito novo vem do 3º ciclo: a allowlist ignora a linha inteira, então os endereços fictícios dos testes novos são montados por concatenação (`AT = "@"`) e a allowlist não muda.
  - Motivo: a regex de e-mail recomeça em cada posição de uma sequência sem `@` e relê a sequência inteira, o que dá tempo quadrático. O sourcemap base64 do bundle do Pluggy Connect (uma linha de 595.824 caracteres, A-T20b do `app-financas`) passou de 4 minutos sem terminar.
  - files: editar `src/fabrica_tools/scan_sensitive.py` (só a regex de e-mail), `tests/test_scan_sensitive.py` e `specs/fabrica/tasks.md` (só esta entrada e a contagem por tier)
  - inputs/outputs: `_email_domains(line)` visita cada `@` uma vez. A parte local é a sequência de caracteres permitidos logo antes dele, cortada no fim do achado anterior, como o `finditer` retomaria (ex.: um endereço real colado com `+` ao fim de um de `example.org` também é achado). O domínio casa a partir do `@`. O resultado é o mesmo da regex antiga, em tempo linear.
  - follow: FR7 (G2)
  - do not touch: as regras de CPF, CNPJ e cartão; `config/sensitive_allowlist.txt`
  - done when: uma linha de 300 mil caracteres sem `@` (letras, `a.` e `9-` repetidos) e uma com um e-mail real no fim são varridas em menos de 3 s cada, com o mesmo resultado; os e-mails no início, depois de `-`, entre parênteses, logo depois de um permitido e os de `example.com`/`example.org` seguem como antes; em linhas curtas, os domínios achados são iguais aos da regex antiga; `fabrica scan-sensitive` no próprio repositório passa sem mudar a allowlist — test: `pytest tests/test_scan_sensitive.py -q && python scripts/check.py`

## Contagem por tier
- light: 2 (F-T1, F-T10)
- standard: 9 (F-T2, F-T4, F-T5, F-T6, F-T7, F-T8, F-T11, F-T22, F-T24)
- strong: 4 (F-T3, F-T20, F-T21, F-T17)
- human: 1 (F-T9)
