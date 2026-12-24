# Fábrica de software com agentes — Design

> Fase 3 do SDD: **como** atender `specs/fabrica/spec.md`.
> Princípio: o app guia a fábrica. Este design cobre os níveis 0 a 2; o `app-financas` está no nível 2, com dono delegado, desde 2026-12-16. O nível 3 fica fora.
> Reaproveita convenções já usadas pelo dono em `linkedin-job-agent` (CLAUDE.md com regras invioláveis, ADRs, gates de CI) e `roadmap-site` (specs por feature, plan resumido no PR).

## Visão geral

```mermaid
flowchart LR
    SPEC[spec/design/tasks.md<br/>aprovados pelo dono] --> ISS[GitHub Issue<br/>T-xx]
    ISS --> WT[Orca: worktree<br/>branch t-xx]
    subgraph Orca["Orca (PC do dono)"]
        WT --> B[Construtor<br/>Claude Code<br/>roles/builder.md]
        B -- PR --> R[Revisor<br/>Codex → depois substituto<br/>roles/reviewer.md]
        R -- pede mudança<br/>ciclo ≤ 3 --> B
    end
    B -- push --> PR[Pull Request]
    R -- comentário REVIEW --> PR
    PR --> CI{Gates CI<br/>G1 G2 G3 G4}
    CI -- verde --> M{Merge}
    M -- nível 0–1 --> H[Dono aprova]
    M -- nível 2 --> AUTO[Auto-merge]
    H & AUTO --> DEP[deploy.yml<br/>G5 canário + rollback]
    R & H --> L[LEARNINGS.md]
    L --> CK[checklist / lint / teste novo]
```

## Dois repositórios: fábrica e produto (F-ADR-07)

A fábrica vive no repositório **`fabrica`** (público desde 2026-12-18). Cada produto (primeiro: **`app-financas`**) guarda só o que as ferramentas exigem dentro dele e consome a fábrica por **versão fixa** (tag `vX.Y.Z`).

### Repositório `fabrica`
```
README.md
AGENTS.md                      # regras para agentes que trabalham NA fábrica
CLAUDE.md                      # "@AGENTS.md"
specs/fabrica/                 # spec, design, tasks
roles/builder.md               # prompt do papel construtor (independe de ferramenta)
roles/reviewer.md              # prompt do papel revisor
checklists/review.md           # checklist que o revisor aplica (cresce com o LEARNINGS)
executors.md                   # papel × tier → executor/modelo (trocar aqui = trocar executor)
runbook-orca.md                # passo a passo dos níveis 0–2 no Orca, para qualquer produto
LEARNINGS.md                   # registro CENTRAL: resumo, recorrentes e o que escapou do revisor
learnings/AAAA-MM.md           # achados do mês, saída do collect-learnings
templates/
  AGENTS.base.md               # regras invioláveis comuns; o AGENTS.md do produto inclui/copia
  claude-settings.json         # permissões negadas (segredos, gcloud, psql remoto)
  codex-config.toml
  PULL_REQUEST_TEMPLATE.md
  ISSUE_TEMPLATE-task.md
  pr-gates.yml                 # workflow de exemplo que o produto copia
  review-gate.yml              # G3, num workflow próprio
  levels.md
  policy.toml                  # política lida pelo merge-check (FR12)
src/fabrica_tools/             # pacote Python: funções puras + CLIs
  pr_size.py                   # G4
  review_gate.py               # G3
  scan_sensitive.py            # G2 (CPF/CNPJ/cartão/e-mail real)
  task_to_issue.py             # FR1
  collect_learnings.py         # FR9: lê comentários REVIEW dos PRs dos produtos e propõe linhas para learnings/AAAA-MM.md
  merge_check.py               # FR12: confere política e gates antes do merge delegado
actions/
  pr-size/action.yml           # composite actions que os produtos chamam
  review-gate/action.yml
  scan-sensitive/action.yml
tests/
.github/workflows/ci.yml       # CI da própria fábrica + release por tag
```

### Repositório de produto (`app-financas`): camada fina
```
AGENTS.md                      # regras do produto + cópia das regras de templates/AGENTS.base.md (versão anotada)
CLAUDE.md                      # "@AGENTS.md"
.claude/settings.json          # cópia de templates/claude-settings.json (+ ajustes do produto)
.codex/config.toml             # cópia de templates/codex-config.toml
.github/PULL_REQUEST_TEMPLATE.md
.github/ISSUE_TEMPLATE/task.md
.github/workflows/ci.yml       # G1 do produto (testes, RLS, Terraform) + uses: <dono>/fabrica/actions/scan-sensitive@vX
.github/workflows/pr-gates.yml # G4: uses <dono>/fabrica/actions/pr-size@vX
.github/workflows/review-gate.yml # G3: uses <dono>/fabrica/actions/review-gate@vX, só no parecer
.github/workflows/deploy.yml   # G5
.fabrica/levels.md             # nível de autonomia DESTE produto
.fabrica/version               # tag da fábrica em uso (ex.: v0.2.2)
.fabrica/policy.toml           # nível, dono delegado e checks de G1–G4 (lido pela máquina)
```

**Por que composite actions e não workflow reutilizável:** o workflow reutilizável roda no contexto do produto e não enxerga os arquivos da fábrica sem um token. A composite action é baixada inteira na versão pedida, e os scripts ficam em `${{ github.action_path }}`. Com a `fabrica` pública, nenhum ajuste de acesso é necessário; se ela voltar a ser privada, ligar *Settings → Actions → Access → "Accessible from repositories owned by the user"* (F-T9).

**Cópias versus referência:** arquivos que a ferramenta só lê de dentro do repositório (AGENTS.md, CLAUDE.md, permissões, templates do GitHub) são **copiados** e anotados com a versão da fábrica de onde vieram. O resto é **referenciado** pela tag.

**Prompts dos papéis no Orca:** o runbook lança construtor e revisor passando o conteúdo de `roles/*.md` (da pasta local da `fabrica`, na versão de `.fabrica/version`) junto com a tarefa no prompt inicial. O agente não precisa ler fora do worktree do produto.

**LEARNINGS central:** agentes nos produtos **não escrevem** no repositório da fábrica. O revisor deixa os achados no comentário `REVIEW:` do PR. Uma vez por semana, o dono (ou a sessão principal) roda `fabrica collect-learnings` na fábrica, grava a saída em `learnings/<AAAA-MM>.md`, atualiza o resumo do `LEARNINGS.md` e abre um PR na fábrica.

## Papéis e executores (FR3, FR4, FR5, FR11)

`executors.md` (repositório `fabrica`) é a **única** tabela a mudar quando um executor sai:

| Papel | Executor | `light` | `standard` | `strong` |
|---|---|---|---|---|
| Construtor | Claude Code | Haiku 5.5 | Sonnet 5.5 | Opus 5.5 |
| Revisor (mês do Codex) | Codex CLI | modelo padrão do Codex | idem | idem, esforço alto |
| Revisor (depois) | Claude Code, **sessão nova**, modelo ≠ construtor | Sonnet 5.5 | Opus 5.5 | Opus 5.5 (construtor fica no Sonnet) |
| Alternativa avaliada | GitHub Copilot CLI (instalado no Orca) | — | — | — |

Regras: o revisor **nunca** usa a mesma sessão do construtor nem herda o contexto dele. Uma tarefa `strong` é construída pela sessão principal (o dono acompanha). Uma tarefa que falha duas vezes sobe um tier (FR11).

### `roles/builder.md` (conteúdo mínimo)
1. Ler a tarefa inteira, mais as seções de `spec.md`/`design.md` que ela cita e o `AGENTS.md`.
2. Alterar **só** os arquivos listados na tarefa. Se precisar de outro, parar e perguntar (`orca orchestration ask` ou um comentário na issue).
3. Escrever o teste da tarefa primeiro e depois o código. Rodar `python scripts/check.py` (ruff, mypy, pytest; funciona no Windows e no Linux).
4. Abrir o PR com o template preenchido: `Task: T-xx`, requisitos, `Builder: claude/<modelo>`, `Cycle: n`.
5. Nunca ler, criar ou pedir segredos, `.env` real ou dados financeiros reais.

### `roles/reviewer.md` (conteúdo mínimo)
1. Ler a tarefa, o diff (`git diff main...HEAD`), as ADRs citadas e `checklists/review.md`.
2. Verificar: escopo (só os arquivos permitidos), critério de pronto, testes que realmente falhariam sem o código, regras do `AGENTS.md`, segurança (RLS, logs sem dados, segredos).
3. Responder em formato fixo no arquivo `.review/pr-<n>.md` (fora do git). O revisor roda sem rede; quem o lançou publica como **review do PR** (`gh pr review <n> --comment --body-file .review/pr-<n>.md`):
   ```
   REVIEW: APPROVED | CHANGES_REQUESTED
   Reviewer: <executor>/<modelo>
   Cycle: <n>
   Findings:
   - [blocker|major|minor] arquivo:linha — problema — como corrigir
   ```
4. Não editar o código. Só apontar.

## Fluxo por nível (FR6)

| Passo | Nível 0 | Nível 1 | Nível 2 |
|---|---|---|---|
| Criar a issue a partir da tarefa | Dono (`task_to_issue.py`) | Dono | Coordenador Orca (sessão principal) |
| Criar o worktree e lançar o construtor | Dono, no Orca | Dono, no Orca | `orca orchestration task-create` + `dispatch` |
| Lançar o revisor | Dono revisa | Dono lança o Codex no worktree com `reviewer.md` | Coordenador despacha o revisor quando o construtor sinaliza `worker_done` |
| Ciclos de correção | Dono decide | Até 3, dono acompanha | Até 3, automático; no 4º → `needs-human` |
| Merge | Dono | Dono (anota se concordou com o revisor) | Auto-merge do GitHub se G1–G4 verdes e label `level-2` |
| Registrar no LEARNINGS | Dono | Revisor + dono | Revisor; dono revisa semanalmente |

Com **dono delegado** (FR12), as células "Dono" acima passam ao coordenador (sessão principal), que registra cada decisão como `Decisão delegada:` no PR (ou na issue, antes do PR), com três limites: a revisão do nível 0 vira um revisor independente lançado por ele (nunca ele mesmo); o merge, em qualquer nível (no 2, no lugar do auto-merge), só acontece depois de o `fabrica merge-check` aprovar o commit (G1–G4 no CI e `REVIEW: APPROVED`); e o 4º ciclo só sai por reespecificação, numa tarefa nova. Segredos, subir de nível e gastos continuam com o dono.

As **flags exatas** da CLI do Orca entram no `runbook-orca.md` (tarefa F-T7), verificadas com `orca agent-context` e `orca <cmd> --help`, sem suposição.

## Gates (FR7)

| Gate | Implementação | Onde |
|---|---|---|
| **G1** testes/lint/tipos | `ruff check`, `ruff format --check`, `mypy --strict`, `pytest` (cobertura ≥ 95% em `rules/`, ≥ 80% total), testes de isolamento RLS com Postgres no container | `ci.yml` |
| **G2** contrato do conector | `tests/contract/` com fixtures fictícias; `ci.yml` falha se existir fixture fora de `tests/fixtures/` ou se o scanner achar CPF/CNPJ/número de cartão/e-mail real (regex + allowlist de dados fictícios) | `ci.yml` |
| **G3** review cruzado | `review_gate.py`: exige um review do PR com `REVIEW: APPROVED` feito no commit atual, `Reviewer` ≠ `Builder` (executor **ou** modelo diferente) e nenhum `blocker` aberto | `review-gate.yml` |
| **G4** tamanho | `pr_size.py`: soma `git diff --numstat` contra a base, excluindo `*.lock`, `uv.lock`, `**/migrations/*_snapshot*`, `tests/fixtures/**`, `*.svg` e os globs extras do produto (input `exclude` da action, só código de terceiros sem alteração; cada glob começa por um diretório literal, senão sai 2). Acima de 400 → falha com a mensagem "quebre a tarefa" | `pr-gates.yml` |
| **G5** deploy + rollback | `deploy.yml`: migração (compatível com a versão anterior, *expand/contract*) → nova revisão Cloud Run `--no-traffic` → smoke test numa rota de saúde e noutra de prontidão (no `app-financas`, `/health` e `/ready`: o Cloud Run reserva caminhos terminados em `z`) (com ID token, como no job-agent) → 100% do tráfego; se falhar, a revisão nova não recebe tráfego e o job do sync é revertido ao digest anterior | `deploy.yml` |
| **G6** teto de uso | Label `cycle:n` na issue (o construtor/coordenador incrementa); `cycle:4` → label `needs-human` e parada. Pausa em ~80% da janela: no nível 0–1 o dono olha o medidor do Orca; no nível 2 o coordenador consulta antes de cada dispatch (forma de leitura: FQ2) | issue labels + runbook |

**Proteção de branch na `main`** (desejada; ainda não ligada: hoje quem confere é o `merge-check`): PR obrigatório, sem push direto, e como checks obrigatórios os jobs que provam cada gate: os de G1 e G2 do CI do produto (os mesmos nomes de `[checks]` no `policy.toml`), `size` (G4, `pr-gates.yml`) e `review` (G3, `review-gate.yml`). O GitHub exige o nome do job, não o do workflow. O environment `prod` (deploy/apply) exige aprovação do dono até o nível 2 estar estável.

## Segredos e dados reais fora do alcance dos agentes (FNF1, FNF2)
- O repositório não tem `.env` real. `.env.example` tem só nomes. O modo de desenvolvimento usa `FakeProvider` + Postgres local (docker compose) com seed fictício.
- `templates/claude-settings.json` (copiado para `.claude/settings.json` de cada repositório) nega a leitura/edição de `.env`/`.env.*` (exceto `.env.example`, por negação `!` dentro do `deny`), chaves e certificados, arquivos de credenciais, `*.tfstate*`, `dump-shape/`, a config do gcloud e as credenciais do Codex/Claude; nega `gcloud secrets *`, `gcloud auth print-*`, `supabase db dump *`, `psql *`, `pg_dump *`, `printenv`/`env`. **Não** liga `blockReadsOutsideWorkingDirectories` (decisão do dono, 2026-12-14, v0.1.4): a opção faz o Claude pedir aprovação a cada comando cujo caminho ele não consegue analisar, mesmo em `bypass permissions`, e trava o construtor esperando o dono. A proteção de segredos fica nas regras `deny`, que bloqueiam sem perguntar. O `templates/codex-config.toml` usa `sandbox_mode = "workspace-write"`, `approval_policy = "on-request"` e rede desligada; só vale em projeto marcado como confiável, então o runbook também passa essas opções por `-c`.
- Hook de pre-commit `detect-secrets` (baseline como no `btc-zero-prd`). O CI repete a checagem.
- O comando `finapp dev --provider pluggy --dump-shape` (RK2 do app) só roda com credenciais do dono, **fora** da fábrica. A saída (só chaves e tipos) é revisada pelo dono antes de virar fixture.

## Aprendizado (FR9, FR10)

`learnings/<AAAA-MM>.md`, uma linha por achado (o `LEARNINGS.md` usa as mesmas colunas, só para o que escapou do revisor ou mudou o processo):

| Data | Projeto | Task | Tier | Builder | Reviewer | Achado | Severidade | Pego por | Ação |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-20 | app-exemplo | T-05 | standard | claude/sonnet | codex | teste não falha sem o código | major | reviewer | checklist #2 |

- "Pego por" é `reviewer`, `gate`, `dono` ou `produção`. Um erro que só o dono ou a produção pegou conta como **falha do revisor** (alimenta FQ3 e a regra de descida de nível).
- Tipo recorrente (≥ 3) → item do `checklists/review.md` ou, de preferência, regra automática (ruff custom, teste de arquitetura).
- Alternância (FR10): a cada 5ª tarefa no mês do Codex, inverter construtor e revisor e registrar com `Builder: codex/...`.
- No fim do mês do Codex: resumo no topo do LEARNINGS com a taxa de acerto por executor e tipo de tarefa, e a decisão de FQ3 registrada em ADR.

## Registro de nível (FR6)
``.fabrica/levels.md` (no produto)` guarda o nível atual, a data de cada mudança, o motivo e um contador de "PRs seguidos em que o dono concordou com o revisor" (zera a cada discordância; sobe para o nível 2 em 10). Regressão em produção vinda de PR auto-aprovado → desce um nível, com uma linha no registro. A parte que a máquina lê fica no `.fabrica/policy.toml` (TOML estrito, mudado junto com o `levels.md` e só pelo dono): `level`, `delegated_owner` e, em `[checks]`, os nomes exatos dos check runs que provam G1–G4 (FR12). Markdown não serve de política: recuo, bloco de código e link criam ambiguidade (F-T14, F-T15 e F-T18 reespecificadas por isso). PR mergeado por delegação conta como concordância quando o coordenador seguiu o revisor.

## Custo
Tudo dentro das assinaturas (Claude, ChatGPT) e do GitHub Actions, que não consome cota em repositório público (os dois são públicos desde 2026-12-18; se voltarem a ser privados, valem 2.000 min/mês). Sem API paga.

## ADRs

### F-ADR-01: `AGENTS.md` é a fonte única de regras; `CLAUDE.md` só o importa
- **Contexto:** o Codex lê `AGENTS.md` e o Claude Code lê `CLAUDE.md`. Duas cópias divergem.
- **Decisão:** as regras invioláveis e o mapa de código ficam no `AGENTS.md`. O `CLAUDE.md` contém `@AGENTS.md` mais o específico do Claude.
- **Consequências:** trocar de executor não exige reescrever regras (FR5).

### F-ADR-02: Review registrado como review do PR, em formato fixo, e verificado por gate
- **Contexto:** o nível 2 precisa provar que houve review independente, sem depender da ferramenta.
- **Decisão:** o marcador `REVIEW:` + `Reviewer:` no PR, conferido por `review_gate.py` (G3). O parecer é publicado como **review do PR** e o workflow escuta `pull_request_review`: um check disparado por `issue_comment` roda no contexto da branch padrão e não aparece no PR (revisado em 2026-12-13, F-T7). O review só vale se foi feito no commit atual do PR (`commit_id` do review == `head.sha`), e não por comparação de datas: a data do commit vem do relógio local de quem comitou (revisado em 2026-12-13, v0.1.2).
- **Consequências:** o marcador é autodeclarado. Isso é aceitável numa fábrica de um dono só, e o histórico fica auditável no PR.

### F-ADR-03: Orquestração no Orca, disparada pelo dono até o nível 1
- **Contexto:** o Orca roda no PC e não reage a eventos do GitHub. Ele tem orquestração (tasks, dispatch, ask/reply) e automações por cron e evento.
- **Decisão:** níveis 0–1 com disparo manual. O nível 2 usa uma sessão coordenadora no Orca com `orchestration task-create/dispatch`. Automações do Orca só depois de estáveis.
- **Consequências:** a fábrica só anda com o PC ligado (aceito, FNF6).

### F-ADR-04: Limite de PR medido por script próprio com exclusões explícitas
- **Decisão:** `pr_size.py` com uma lista de exclusões versionada. Teto de 400 linhas.
- **Consequências:** uma migração grande ou uma fixture grande precisam de tarefa própria, com exclusão justificada. Código de terceiros vendorizado (ex.: o script oficial de um widget) entra por um glob extra do produto, restrito a um diretório literal; o produto prova que o arquivo não foi alterado (por exemplo, com o SHA-256 conferido num teste).

### F-ADR-05: Deploy canário com rollback por revisão do Cloud Run
- **Decisão:** revisão nova sem tráfego, smoke test e depois a troca de tráfego. Migrações só no padrão *expand/contract*.
- **Consequências:** o rollback é instantâneo (a revisão anterior continua lá). Uma migração destrutiva exige duas tarefas em deploys separados.

### F-ADR-06: Escolha do revisor substituto por dados
- **Decisão:** quando o mês do Codex acabar, escolher entre Claude em sessão nova com outro modelo e Copilot CLI (se coberto por assinatura existente), pela taxa de "pego pelo revisor" do LEARNINGS. Na falta de dados, usar Claude com outro modelo.
- **Consequências:** a decisão fica registrada e reversível. O OpenCode com modelo grátis fica como segunda opinião opcional.

### F-ADR-07: Fábrica em repositório próprio, consumida por versão fixa
- **Contexto:** a fábrica serve a mais de um produto (`app-financas` agora; `linkedin-job-agent` e `roadmap-site` depois). Os ciclos de vida de processo e produto são diferentes, e o LEARNINGS só vale se for central.
- **Opções:** tudo no repositório do produto; repositório próprio com workflows reutilizáveis; repositório próprio com composite actions + templates copiados.
- **Decisão:** repositório `fabrica` próprio (privado no início, público desde 2026-12-18) com composite actions, um pacote `fabrica_tools` e templates. Os produtos fixam uma tag e copiam só o que precisa estar no repositório.
- **Consequências:** atualizar a fábrica num produto = PR trocando a tag (e recopiando templates, se mudaram). Os produtos podem divergir de versão.

### F-ADR-08: Bootstrap de infraestrutura pela sessão principal (exceção controlada)
- **Contexto:** criar contas, projeto GCP, OAuth client, Supabase, Pluggy e Resend é um trabalho único, cheio de passos manuais, e o dono pediu para fazê-lo com a sessão principal (FF2-7).
- **Decisão:** só a sessão principal, com aprovação de cada comando pelo dono. Valores de segredo são digitados pelo dono no próprio terminal (`gcloud secrets versions add ... --data-file=-`) e nunca passam pelo agente. Workers da fábrica não participam.
- **Consequências:** é mais rápido que um runbook manual. O registro do que foi feito fica num `docs/bootstrap.md` do produto, para refazer depois.

## Riscos

| # | Risco | Mitigação | Dono |
|---|---|---|---|
| FRK1 | O revisor carimba sem ler (concordância falsa) | O dono audita 1 em 5 PRs aprovados mesmo no nível 2. Erro pego pelo dono conta como falha do revisor | Dono |
| FRK2 | O agente lê um segredo por engano | Não há segredos no disco do repositório, há permissões negadas e os valores só existem no Secret Manager | Dono |
| FRK3 | O loop queima a janela da assinatura | G6 (máx. 3 ciclos) + pausa em 80% | Coordenador |
| FRK4 | Tarefas vagas geram retrabalho | FM4 acima de 3 ciclos médios → reespecificar as tarefas no main | Dono |
| FRK6 | Produto e fábrica divergem de versão (templates copiados ficam velhos) | `.fabrica/version` + cabeçalho de versão nos arquivos copiados; `fabrica_tools` ganha um `check-templates` quando houver 2º produto | Dono |
| FRK7 | Com dono delegado, o coordenador força PRs para destravar a fila | Sem merge sem `REVIEW: APPROVED` e `merge-check`; 4º ciclo só por reespecificação; cada decisão registrada antes de executar; auditoria de 1 em 5 pelo dono; discordância desliga a delegação | Dono |
| FRK5 | A cota de CI acaba | Cache de pip/uv, testes de isolamento só quando `db/` ou `migrations/` mudam (paths filter), e monitorar | Fábrica |
