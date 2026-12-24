<!-- fabrica: vX.Y.Z -->
# Runbook do Orca: níveis 0, 1 e 2

Passo a passo para rodar uma tarefa na fábrica, para qualquer produto. Os comandos do Orca foram conferidos em 2026-12-13 com `orca agent-context` e `orca <comando> --help` (o resultado de cada um está na "Referência rápida", no fim). O que a CLI não oferece está marcado como **não suportado**; nada aqui foi inventado.

Convenções (Git Bash; `orca` e `gh` no PATH):

```bash
BASE=~/projetos                          # onde ficam os repositórios nesta máquina
FAB=$BASE/fabrica                        # a fábrica, na tag do produto
PROD=$BASE/<produto>                     # pasta local do produto
FABRICA="$FAB/.venv/Scripts/fabrica"     # CLI da fábrica
export PYTHONUTF8=1                      # acentos corretos nos pipes do Python
```

`<BASE>` nos comandos do Orca é o mesmo caminho em formato Windows (ex.: `C:/Users/<você>/projetos`).

Siga os níveis na ordem da "Fluxo por nível" do design. Quem muda de nível é o dono (`<produto>/.fabrica/levels.md`).

## Antes de tudo (uma vez por produto)

### A. Criar os labels no GitHub

Rode uma vez por repositório de produto (`--force` atualiza se já existir):

```bash
R=<dono>/<produto>
for t in light standard strong; do gh label create "tier:$t" --repo "$R" --color 1D76DB --description "Tier da tarefa" --force; done
for n in 0 1 2 3; do gh label create "cycle:$n" --repo "$R" --color FBCA04 --description "Ciclo de correção $n" --force; done
gh label create needs-human --repo "$R" --color D93F0B --description "Parou: precisa do dono" --force
gh label create level-2 --repo "$R" --color 0E8A16 --description "PR elegível a auto-merge (nível 2)" --force
```

Não existe label `cycle:4`: o 4º ciclo vira `needs-human` (passo "Ciclos").

### B. Registrar o produto no Orca

O Orca só cria worktrees em repositórios registrados. Conferir e, se faltar, registrar:

```bash
orca repo list
orca repo add --path "<BASE>/<produto>"      # só se não aparecer na lista
```

Anote o seletor do repositório (`path:<BASE>/<produto>` ou `id:<id>` do `orca repo list`).

### C. Marcar o produto como confiável no Codex

O `.codex/config.toml` do projeto (copiado de `templates/codex-config.toml`) **só vale em projeto confiável**. Edite o `~/.codex/config.toml` do usuário:

```toml
[projects."<BASE>/<produto>"]
trust_level = "trusted"
```

O worktree do revisor fica em outro caminho. Depois de criá-lo (passo "Criar o worktree"), pegue o caminho real e repita o bloco acima para ele:

```bash
orca worktree show --worktree branch:t-xx --json
```

Não verifiquei se o Codex herda a confiança do repositório principal para os worktrees; trate cada worktree como não confiável até marcar.

**Opções por linha de comando (`-c sandbox_mode=... -c approval_policy=...`): não suportado.** `orca agent launch --help` e `orca worktree create --help` não têm flag de argumentos extras para o agente (só `--agent`, `--model`, `--effort`, `--prompt`, `--surface`, `--focus`). Logo, a única proteção do Codex pelo Orca é (C) acima: se o worktree não estiver marcado como confiável, o Codex ignora `sandbox_mode = "workspace-write"` e `approval_policy = "on-request"` e usa o padrão dele. **Confirme a confiança antes de cada lançamento do revisor.**

**Rede do Codex (decidido em 2026-12-13):** o template define `network_access = false` e assim fica. O Codex não roda `gh`: o diff vai no prompt, o revisor grava o parecer em `.review/pr-<n>.md` (a pasta `.review/` está no `.gitignore` do produto) e **quem lançou o revisor publica**. Motivo: o revisor lê código e diff, e sem rede não tem como mandar nada para fora.

### C2. Permissão dos agentes no Orca (BLOQUEANTE)

Encontrado em 2026-12-13, no primeiro review real (lavnicki/app-financas#2): o Orca lança o Codex com **`permissions: YOLO mode`** (sem sandbox e sem aprovação), por cima do `.codex/config.toml` do projeto. A origem é a configuração do Orca `agentPermissionDefault = "full-access"` (com `agentPermissionOverrides` vazio; o chat nativo também está em `nativeChatPermissionMode = "full-access"`).

Antes de qualquer tarefa com dado ou código que não seja seu: nas **Configurações do Orca → permissão dos agentes**, troque o padrão (ou crie um override para `codex` e `claude`) para um modo com sandbox/aprovação. Depois, lance o Codex e confira a linha `permissions:` no topo do terminal (`orca terminal read --terminal <handle>`): **não pode dizer `YOLO mode`**. Não há comando de CLI para essa configuração (não suportado).

Observação: a conta do Codex é gerenciada pelo Orca, que usa um `CODEX_HOME` próprio (`%APPDATA%\orca\codex-accounts\<id>\home`). A confiança do passo C precisa estar no `config.toml` **dessa** pasta, não (só) no `~/.codex/config.toml`.

### D. Fixar a versão da fábrica

`<produto>/.fabrica/version` guarda a tag da fábrica em uso (ex.: `v0.2.2`). Antes de **cada** tarefa, confirme que a pasta da fábrica está nessa tag:

```bash
cat "$PROD/.fabrica/version"
git -C "$FAB" describe --tags
```

Os dois valores têm que ser iguais. Se não forem: `git -C "$FAB" checkout <tag-do-produto>` e só então siga.

### E. Modelos (ids reais do Orca)

Conferidos com `orca agent models --agent claude` e `orca agent models --agent codex`. A tabela vem de `executors.md`; se o `executors.md` mudar, mude aqui só os ids.

| Papel | Tier | Agente | `--model` |
|---|---|---|---|
| Construtor | light | `claude` | `claude-haiku-5-5` |
| Construtor | standard | `claude` | `claude-sonnet-5-5` |
| Construtor | strong | `claude` | `claude-opus-5-5` (a sessão principal constrói; o dono acompanha) |
| Revisor, mês do Codex | todos | `codex` | omitir `--model` (padrão do Orca: `gpt-6.3-astra`); em `strong`, `--model gpt-6.3-astra --effort high` (o `--effort` exige `--model`) |
| Revisor, depois | light | `claude` | `claude-sonnet-5-5` |
| Revisor, depois | standard e strong | `claude` | `claude-opus-5-5` (em `strong` o construtor fica no `claude-sonnet-5-5`) |

Conferir a lista na hora: `orca agent installed` (ids dos agentes: `claude`, `codex`, `copilot`) e `orca agent models --agent <id>`.

### F. Como montar o prompt

`orca agent launch` recebe o prompt inicial **só como texto** em `--prompt <text>`. Não há flag para ler de arquivo (não suportado). Monte o texto no shell com `$(cat ...)`.

O bloco da tarefa sai do `fabrica task-to-issue ... --dry-run`, que imprime em JSON os argumentos do `gh issue create`; o valor depois de `--body` é o bloco:

```bash
TASKS="$PROD/specs/<feature>/tasks.md"
ID=T-05                                   # id da tarefa
N=<numero-da-issue>                       # número devolvido por task-to-issue
BRANCH=t-05                               # id em minúsculas

TASK_BLOCK="$("$FABRICA" task-to-issue "$TASKS" "$ID" --dry-run \
  | python -c "import json,sys; a=json.load(sys.stdin); print(a[a.index('--body')+1])")"

TIER=$("$FABRICA" task-to-issue "$TASKS" "$ID" --dry-run \
  | python -c "import json,sys; a=json.load(sys.stdin); print([a[i+1] for i,x in enumerate(a) if x=='--label' and a[i+1].startswith('tier:')][0])")
```

**Forma usada na prática (2026-12-13):** passar texto longo com quebras de linha e crases por `orca.cmd` é frágil. Grave o prompt completo em `<worktree>/.review/prompt-<id>.md` (pasta fora do git) e passe um `--prompt` curto, sem acentos: `"Leia o arquivo .review/prompt-<id>.md desta pasta e siga as instrucoes dele a risca."`. O diff vai em `.review/pr-<n>.diff` (`gh pr diff <n> > ...`). Assim funcionou no primeiro review do Codex.

## Nível 0: o dono revisa e faz o merge

Fluxo da tabela: dono cria a issue, dono cria o worktree e lança o construtor, dono revisa, dono faz o merge.

1. **Versão.** Passo D acima.
2. **Criar a issue.** Rótulos `tier:<tier>` e `cycle:0` saem do próprio comando:
   ```bash
   "$FABRICA" task-to-issue "$TASKS" "$ID" --repo <dono>/<produto> --dry-run   # confira
   "$FABRICA" task-to-issue "$TASKS" "$ID" --repo <dono>/<produto>             # cria; imprime a URL (N = número)
   ```
3. **Criar o worktree** para a branch `t-xx`, ligado à issue:
   ```bash
   orca worktree create --repo path:<BASE>/<produto> --name t-05 --branch t-05 \
     --base-branch main --issue "$N" --no-parent --json
   ```
4. **Medidor de uso (G6).** Antes de lançar, olhe o medidor de uso na interface do Orca; pause em ~80% da janela. **Não há comando de CLI para o uso da assinatura** (não suportado): `orca status`, `orca agent-context` e `orca account list` não expõem uso ou limite.
5. **Lançar o construtor** (Claude Code, modelo do tier) com `roles/builder.md` + a tarefa:
   ```bash
   MODEL=claude-sonnet-5-5                  # standard; veja a tabela do passo E
   PROMPT="$(cat "$FAB/roles/builder.md"; printf '\n\n---\n# Tarefa (issue #%s, Cycle: 1)\n\n%s\n' "$N" "$TASK_BLOCK")"
   orca agent launch --agent claude --worktree branch:t-05 --model "$MODEL" \
     --surface terminal --focus --prompt "$PROMPT" --json
   ```
   Atalho equivalente, criando worktree e agente de uma vez: `orca worktree create ... --agent claude --model "$MODEL" --prompt "$PROMPT"`.
6. **Acompanhar.** `orca agent list --worktree branch:t-05` mostra o estado (`working`, `blocked`, `waiting`, `done`) e o id de sessão; `orca agent read <id>` lê o que o agente disse; `orca terminal wait --terminal <handle> --for tui-idle` espera o agente parar (o handle sai de `orca terminal list --worktree branch:t-05`). O construtor abre o PR com `Task:`, `Requisitos:`, `Builder:` e `Cycle:`.
7. **Revisar e fazer o merge** (o dono): `gh pr diff <n>`, olhar o CI (G1 a G4) e fazer o merge pela interface do GitHub. No nível 0 o revisor automático não roda; o gate G3 (`review-gate`) exige um `REVIEW: APPROVED`, então o dono pode publicar um review próprio no formato do `roles/reviewer.md` ou lançar o Codex como no nível 1.
8. **Ciclo de correção.** Se pedir mudança, o dono decide: veja "Ciclos" no nível 1; as mesmas regras de label valem.
9. **Depois do merge:** registre no LEARNINGS (dono) e atualize `<produto>/.fabrica/levels.md` (passo "Depois do merge" do nível 1).

## Nível 1: o dono lança o Codex como revisor

Passos 1 a 6 do nível 0, mais:

### Lançar o revisor (Codex) no mesmo worktree

Sessão **nova** (nunca a do construtor). O prompt é `roles/reviewer.md` + `checklists/review.md` + o bloco da tarefa + o diff do PR:

```bash
PR=<numero-do-pr>
CYCLE=1                                   # ciclo atual (label cycle:n da issue)

# G6: confira o medidor do Orca (não há comando) e a confiança do Codex no worktree (passo C)
PROMPT="$(cat "$FAB/roles/reviewer.md"; printf '\n\n---\n'; cat "$FAB/checklists/review.md"; \
  printf '\n\n---\n# Tarefa (issue #%s, PR #%s, Cycle: %s)\n\n%s\n\n---\n# Diff do PR\n\n```diff\n' "$N" "$PR" "$CYCLE" "$TASK_BLOCK"; \
  gh pr diff "$PR" --repo <dono>/<produto>; printf '```\n')"

WT=$(orca worktree show --worktree branch:t-05 --json | python -c "import json,sys; print(json.load(sys.stdin)['result']['worktree']['path'])")
mkdir -p "$WT/.review" && printf '%s' "$PROMPT" > "$WT/.review/prompt-pr$PR.md"

orca agent launch --agent codex --worktree branch:t-05 \
  --surface terminal --focus --json \
  --prompt "Leia o arquivo .review/prompt-pr$PR.md desta pasta e siga as instrucoes dele a risca."
# strong: acrescente  --model gpt-6.3-astra --effort high   (o --effort sozinho é recusado)
```

O prompt vai num arquivo porque o diff estoura o limite de linha de comando do Windows (~32 mil caracteres). No seletor `path:`, use o caminho absoluto do Windows (`path:C:/Users/...`); a forma do Git Bash (`/c/Users/...`, como sai do `$PWD`) dá `selector_not_found`.

Não passamos `-c sandbox_mode=...`: a CLI do Orca não repassa argumentos ao Codex (veja a seção C do começo). Quando o revisor terminar, **o dono publica** o parecer que ele gravou:

```bash
gh pr review "$PR" --repo <dono>/<produto> --comment --body-file "$WT/.review/pr-$PR.md"
```

O arquivo tem o formato fixo `REVIEW: APPROVED | CHANGES_REQUESTED`, `Reviewer: codex/<modelo>`, `Cycle: <n>` e os `Findings`. Tem que ser um **review** do PR (não comentário solto): o gate G3 escuta `pull_request_review`.

Ler o parecer: `orca agent list --worktree branch:t-05` (estado `done`) e `orca agent read <id>`; ou direto no PR: `gh pr view <n> --comments`.

### Ciclos de correção (G6)

Cada volta ao construtor sobe o label da issue de `cycle:n-1` para `cycle:n`:

```bash
gh issue edit "$N" --repo <dono>/<produto> --add-label cycle:1 --remove-label cycle:0
gh issue edit "$N" --repo <dono>/<produto> --add-label cycle:2 --remove-label cycle:1
gh issue edit "$N" --repo <dono>/<produto> --add-label cycle:3 --remove-label cycle:2
```

Depois de cada `CHANGES_REQUESTED`: (1) suba o label, (2) confira o medidor, (3) relance o construtor com o mesmo prompt do passo 5 trocando `Cycle: n` e acrescentando "Corrija os achados do review do PR #n" (use `gh pr view <n> --comments` para colar os achados), (4) relance o revisor numa sessão nova com `CYCLE` atualizado.

**No 4º ciclo** (ou seja, o revisor pediu mudança com a issue já em `cycle:3`), pare e marque:

```bash
gh issue edit "$N" --repo <dono>/<produto> --add-label needs-human --remove-label cycle:3
```

Não relance ninguém. O dono decide: reespecificar a tarefa (FRK4), subir o tier (uma tarefa que falha duas vezes sobe um tier, FR11) ou assumir.

### Depois do merge: registrar a concordância

Atualize `<produto>/.fabrica/levels.md` (e comite no produto):

- O dono **concordou** com o revisor (aprovou o que ele aprovou, ou pediu o que ele pediu): some 1 em `Concordâncias seguidas`. Chegando a 10, o dono decide se sobe ao nível 2 e registra no Histórico.
- O dono **discordou** (o revisor aprovou algo que o dono recusou, ou o dono achou um erro que o revisor não viu): `Concordâncias seguidas: 0` e uma proposta de linha no `LEARNINGS.md` da fábrica (Pego por = `dono`; isso conta como falha do revisor). O agente nunca escreve no repositório da fábrica: o dono cola a linha e abre o PR lá.
- Regressão em produção vinda de PR auto-aprovado: desce um nível, com uma linha no Histórico.

### Inversão de papéis (FR10)

No mês do Codex, **a cada 5ª tarefa** o Codex constrói e o Claude revisa. Conte as tarefas do mês:

```bash
gh pr list --repo <dono>/<produto> --state merged --search "merged:>=$(date +%Y-%m)-01" --json number | python -c "import json,sys; print(len(json.load(sys.stdin)))"
```

Se o total já mergeado for múltiplo de 4 (a próxima é a 5ª, 10ª...), inverta:

- Construtor: `orca agent launch --agent codex --worktree branch:t-xx --surface terminal --focus --prompt "$PROMPT"` com o `builder.md`. No PR vai `Builder: codex/<modelo>` (o prompt do `builder.md` manda preencher `<executor>/<modelo>`).
- Revisor: `orca agent launch --agent claude --model <id da linha "Revisor, depois"> ...` com o `reviewer.md`, sessão nova.
- Registre no LEARNINGS com `Builder: codex/...`. Como o construtor é o Codex, a confiança do passo C vale para o construtor e a regra "sem rede" também: o Codex comita no worktree, e **o dono faz o push e abre o PR** (`git -C <worktree> push -u origin t-xx` e `gh pr create --fill`, preenchendo `Builder: codex/<modelo>`).

## Nível 2: coordenador no Orca, auto-merge

Pré-requisito: `.fabrica/levels.md` em nível 2 (10 concordâncias seguidas) e a decisão sobre o merge automático (abaixo).

### Quem faz o quê

| Passo | Quem |
|---|---|
| Issue, worktree, construtor, revisor, ciclos | Coordenador (sessão principal do Orca, um chat Claude) |
| Disparo do revisor | Coordenador, quando o construtor sinaliza `worker_done` |
| Merge | Automático, se G1 a G4 verdes e label `level-2` (ver limitação) |
| LEARNINGS | Revisor; dono revisa toda semana |

### Loop do coordenador

Antes de tudo: `orca skills get orchestration` (o guia da versão instalada) e `orca skills get orchestration --reference references/coordinator-loop.md`. Em todos os comandos use `--environment local`.

1. **Versão** (passo D) e **labels** (passo A).
2. **Criar a issue**: `"$FABRICA" task-to-issue "$TASKS" "$ID" --repo <dono>/<produto>`.
3. **Criar a Run e a tarefa no Orca** (o spec da tarefa vai num arquivo, para não depender de aspas):
   ```bash
   orca orchestration run-create --environment local --objective "T-05 do <produto>"
   # gere o arquivo com o prompt do construtor (builder.md + bloco da tarefa), por exemplo:
   { cat "$FAB/roles/builder.md"; printf '\n\n---\n# Tarefa (issue #%s, Cycle: 1)\n\n%s\n' "$N" "$TASK_BLOCK"; } > /tmp/t-05-build.md
   orca orchestration task-create --environment local --spec-file /tmp/t-05-build.md --task-title "T-05 construir" --json
   ```
4. **Medidor (G6).** Antes de cada dispatch: **não há comando de CLI para o uso**; o coordenador pergunta ao dono no chat ("o medidor do Orca está abaixo de 80%?") e só segue com um "sim". Acima de ~80%, pausa.
5. **Despachar o construtor.** Duas formas verificadas:
   - Padrão do design: criar o worktree (`orca worktree create ... --name t-05 --branch t-05 --json`), um terminal com o agente (`orca agent launch --agent claude --worktree branch:t-05 --model <id>` e `orca terminal list --worktree branch:t-05` para o handle) e despachar:
     ```bash
     orca orchestration dispatch --environment local --task <task_id> --to <handle> --json
     ```
   - Atalho: `orca orchestration worker-start --environment local --task <task_id> --worktree new-top-level --repo path:<BASE>/<produto> --name t-05 --agent claude --model claude-sonnet-5-5 --json` (cria o worktree, o agente e o dispatch juntos).
   Depois **termine o turno**: o Orca acorda o coordenador com a mensagem. Não faça polling.
6. **Quando o construtor termina** (`worker_done`, com `--outcome succeeded|failed`) o coordenador é acordado. Ele lê com `orca orchestration check --environment local` (consome a caixa da Run) ou `orca orchestration inbox --run <run_id> --full` (reler o que já foi lido), e `orca orchestration worker-read --dispatch <dispatch_id>` para ver a saída. Se o construtor tiver dúvida, ele usa `orca orchestration ask`; o coordenador responde com `orca orchestration reply --id <msg_id> --body "..."`.
7. **Despachar o revisor** (Codex, sessão nova, mesmo worktree): confira o medidor (passo 4), monte o prompt como no nível 1 e crie outra tarefa + dispatch, ou:
   ```bash
   orca orchestration worker-start --environment local --spec-file /tmp/t-05-review.md \
     --worktree branch:t-05 --agent codex --task-title "T-05 revisar" --json
   ```
   (`--worktree <seletor>` aceita `branch:t-05`; para `strong`, `--model gpt-6.3-astra --effort high`.) O revisor grava `.review/pr-<n>.md` e sinaliza `worker_done`; o coordenador publica com `gh pr review <n> --comment --body-file <worktree>/.review/pr-<n>.md`.
8. **Ciclos.** Se `CHANGES_REQUESTED`: `gh issue edit "$N" --add-label cycle:n --remove-label cycle:n-1`, medidor, e `orca orchestration send --to dispatch:<id_do_construtor> --subject "corrigir review do PR #n" --body-file achados.md` (o construtor finalizado recebe como nova tarefa e responde com `worker_done`); depois novo revisor. Máximo de 3 ciclos. No 4º: `gh issue edit "$N" --add-label needs-human --remove-label cycle:3` e **pare** (marque a tarefa: `orca orchestration task-update --environment local --id <task_id> --status blocked --result needs-human`).
9. **Merge** (veja a limitação). Com `level-2` na issue/PR e G1 a G4 verdes: `gh pr merge <n> --auto --squash`. Com dono delegado, este passo é **sempre** o passo 4 de "Dono delegado" (`merge-check` + merge amarrado ao SHA).
10. **Registro:** como no nível 1, o dono atualiza `.fabrica/levels.md`; erro que o dono ou a produção pegar conta como falha do revisor. O dono audita 1 em 5 PRs aprovados mesmo no nível 2 (FRK1).

### Limitação do merge automático (FQ7)

No GitHub Free, repositório privado não tem proteção de branch nem auto-merge (FQ7). A saída adotada em 2026-12-15 é o dono delegado com `fabrica merge-check`, que funciona nos dois casos; o `app-financas` e a `fabrica` são públicos desde 2026-12-18. `gh pr merge --auto` existe na CLI (verificado no `--help`), mas só funciona onde o repositório permite auto-merge. Sem delegação e sem auto-merge, o coordenador deixa o PR pronto e o dono faz o merge.

## Dono delegado (FR12)

Vale em qualquer nível, quando o `.fabrica/policy.toml` **da branch padrão** do produto diz `delegated_owner = true` (decisão do dono, com data no Histórico do `levels.md`). A sessão principal vira o coordenador e toma, **sem perguntar**, as decisões que nos níveis 0–2 são do dono. Gates, teto de ciclos e teto de uso **não mudam**. O resto do runbook também não: issue por `task-to-issue`, labels `cycle:n`, construtor pelo tier (`executors.md`), revisor numa sessão nova, publicar o parecer.

**Política.** O `.fabrica/policy.toml` (modelo em `templates/policy.toml`) é o que a máquina lê; o `levels.md` continua sendo o registro para pessoas. Toda mudança de política é decisão do dono e muda os dois arquivos no mesmo PR (com a linha no Histórico do `levels.md`); só o contador `Concordâncias seguidas` o coordenador atualiza sozinho (passo 6): `level` igual a `Nível atual`; `delegated_owner`; e, em `[checks]`, os nomes **exatos** dos check runs do CI que provam cada gate G1–G4 (G1 e G2 precisam rodar no CI do produto; sem eles, o merge delegado fica bloqueado).

**G3 no CI.** O `merge-check` exige que **todas** as execuções de cada check do commit estejam aprovadas (`skipped` também reprova). Por isso o check do G3 (`review`) só pode nascer **depois** do parecer: ele fica num workflow próprio, `templates/review-gate.yml`, disparado só por `pull_request_review`; o `pr-gates.yml` fica só com o `size`. Sequência esperada: abrir o PR ou fazer push → só `size` roda; publicar o parecer → `review` roda nesse commit; novo push → o commit novo fica sem `review` até o próximo parecer (o `merge-check` bloqueia). Se o revisor pedir mudança e depois aprovar **o mesmo commit**, a execução reprovada continua lá: faça um commit novo (o construtor corrige; sem correção, um commit vazio) e peça o parecer de novo. Nunca tire o G3 de `[checks]`.

**Registro.** Toda decisão delegada vira um comentário **antes** de ser executada, no PR ou, se ele ainda não existe, na issue. Se o comentário falhar, a decisão não é executada:

```bash
gh pr comment <n> --repo <dono>/<produto> --body "Decisão delegada: <decisão> — <motivo>"
gh issue comment "$N" --repo <dono>/<produto> --body "Decisão delegada: <decisão> — <motivo>"   # sem PR ainda
```

O que muda em cada passo:

1. **Revisão no nível 0.** O coordenador não revisa: lança o revisor como no nível 1 (sessão nova, executor ou modelo diferente do construtor) e publica o parecer.
2. **Medidor (G6), por executor.** Antes de cada disparo **e antes de a sessão principal começar uma construção** (tarefa `strong`), leia o uso **da conta que vai rodar o trabalho**. Codex: o Orca usa um `CODEX_HOME` próprio (seção C2); confira que há **uma** pasta de conta e leia o registro mais recente dela:
   ```bash
   CONTAS=$(ls -d "$APPDATA"/orca/codex-accounts/*/home); [ "$(echo "$CONTAS" | wc -l)" -eq 1 ] || echo "mais de uma conta: pare e confirme com o dono"
   F=$(ls -t "$CONTAS"/sessions/*/*/*/*.jsonl | head -1)
   python - "$F" <<'EOF'
   import json, math, sys, time
   last = None
   for line in open(sys.argv[1], encoding="utf-8"):
       try:
           ev = json.loads(line)
       except ValueError:  # linha ilegível (ex.: truncada): invalida a amostra anterior
           last = None
           continue
       p = ev.get("payload") if isinstance(ev, dict) else None
       if isinstance(p, dict) and p.get("type") == "token_count":
           last = p.get("rate_limits")  # o MAIS RECENTE, mesmo se inválido
   now, ok = time.time(), True
   for name in ("primary", "secondary"):
       w = last.get(name) if isinstance(last, dict) else None
       u = w.get("used_percent") if isinstance(w, dict) else None
       if not (type(u) in (int, float) and math.isfinite(u) and u >= 0
               and type(w.get("resets_at")) is int):  # bool, negativo e NaN não valem
           sys.exit("sem leitura válida: pare e pergunte ao dono")
       print(name, w["used_percent"], w["resets_at"])
       ok = ok and (w["used_percent"] < 80 or w["resets_at"] <= now)
   sys.exit(0 if ok else "acima de 80%: não comece")
   EOF
   ```
   O script lê **só o evento de uso mais recente** (`token_count`) do registro mais recente: `primary` é a janela de 5 h, `secondary` a semanal, `used_percent` o uso e `resets_at` a renovação em segundos Unix (janela com `resets_at` já passado está renovada). Ele sai com erro se alguma janela está em 80% ou mais, ou se a leitura falha (evento sem `rate_limits`, janela nula ou campo de outro tipo); nesse caso, não use uma amostra anterior. Só comece com saída 0. **Sem leitura válida dessa conta** (mais de uma conta, arquivo ausente, script com erro de leitura) e no Claude, que não tem leitura (FQ2), inclusive para a própria sessão principal: pergunte ao dono se o medidor do Orca está abaixo de 80% e até quando a janela vale; a resposta vale até esse horário. Só o ciclo já em andamento pode terminar sem nova leitura (FR8).
3. **Limite atingido.** Se um agente mostra "usage limit" ou "rate limit" (`orca terminal read --terminal <h>`), feche o terminal (`orca terminal close --terminal <h>`); no aviso "Switch to ...?" não troque o modelo do `executors.md`. Espere a renovação **da janela que limitou aquele executor** (Codex: o `resets_at` do passo 2; Claude: a confirmação do dono) num comando em segundo plano do coordenador, que acorda a sessão quando termina:
   ```bash
   until [ "$(date +%s)" -ge <resets_at> ]; do sleep 60; done
   ```
   Depois, refaça o passo 2 e retome a **mesma** tarefa no worktree que já existe, com o mesmo `Cycle:`:
   - Níveis 0–1: `orca agent launch --agent <id> --worktree branch:<branch> ...` (nunca `--worktree new-top-level`).
   - Nível 2: lance o agente no mesmo worktree, pegue o handle (`orca terminal list --worktree branch:<branch>`) e faça um novo dispatch da mesma tarefa, `orca orchestration dispatch --environment local --task <task_id> --to <novo handle> --json`; passe a acompanhar o `dispatch_id` novo.
4. **Merge.** Em qualquer nível com delegação, inclusive no 2 (onde substitui o passo 9 do loop), quem confere é o `fabrica merge-check`. Ele lê a política **da branch padrão** pela API (nunca a do PR) e só imprime o SHA do head (código 0, e nada mais no stdout) se: `delegated_owner = true`; no nível 2, o PR tem o label `level-2`; o review cruzado (G3) aprova esse mesmo commit, com o head e o corpo do PR iguais antes e depois da leitura dos reviews; e **cada** nome de `[checks]` aparece aprovado (`completed`/`success`) em **todas** as execuções desse commit. Bloqueio dá 1; falha de leitura dá 2. As mensagens são fixas e nunca repetem valores lidos.
   ```bash
   R=<dono>/<produto>; PR=<n>
   SHA=$("$FABRICA" merge-check --repo "$R" --pr "$PR") \
   && gh pr comment "$PR" --repo "$R" --body "Decisão delegada: merge — merge-check aprovou G1-G4 e o review em $SHA" \
   && gh pr merge "$PR" --repo "$R" --merge --match-head-commit "$SHA"
   ```
   Se qualquer passo falhar, nada é mergeado: corrija a causa e rode o bloco de novo. PR empilhado: antes de apagar o branch base, `gh pr edit <próximo> --base main`.
5. **Ciclos.** Com delegação, o label acompanha o `Cycle:` do PR: passe a issue de `cycle:0` para `cycle:1` **antes** da 1ª construção e suba um a cada `CHANGES_REQUESTED`, antes de relançar o construtor. Depois do 2º `CHANGES_REQUESTED`, se o construtor errou o que a spec já diz, o coordenador pode subir o tier para o 3º ciclo (registre a decisão; a contagem segue). **No 3º `CHANGES_REQUESTED`** (a issue já em `cycle:3`), não relance ninguém: são no máximo três construções e três revisões (FR8). Registre e bloqueie, nesta ordem, parando se o registro falhar:
   ```bash
   gh pr comment "$PR" --repo "$R" --body "Decisão delegada: reespecificar — <motivo>" \
   && gh issue edit "$N" --repo "$R" --add-label needs-human \
   && if [ "<nível>" = 2 ]; then orca orchestration task-update --environment local --id <task_id> --status blocked --result needs-human; fi
   ```
   A única decisão delegada é reespecificar: uma tarefa nova no `tasks.md` (`<ID>` novo, issue nova, contagem própria), com os achados como requisitos, revisada como qualquer PR; quando ela entra, feche o PR antigo com `Decisão delegada: reespecificado em <nova tarefa>`. Nunca há merge sem `REVIEW: APPROVED`. Achados `[minor]` de um review aprovado viram uma issue de acompanhamento, sem mexer no PR aprovado.
6. **Depois do merge.** O coordenador atualiza o `levels.md` (concordância quando seguiu o revisor) e propõe as linhas do LEARNINGS; mudanças na fábrica seguem o fluxo normal da fábrica (tarefa, issue, revisor).
7. **Continua com o dono:** segredos e dados reais (FNF1, FNF2, FF2-7), subir de nível, gastos novos e mudar a delegação ou o `policy.toml`. A cada 5 PRs mergeados por delegação, o coordenador lista os números no chat para a auditoria do dono (FRK1); se o dono discordar, `delegated_owner = false` e `Concordâncias seguidas: 0`.

## Rotina semanal: LEARNINGS (F-T11)

Uma vez por semana, na pasta da fábrica, em cada produto:

```bash
"$FABRICA" collect-learnings --repo <dono>/<produto> --since YYYY-MM-DD
```

O comando só **imprime** as linhas propostas (não escreve em arquivo nenhum). O dono revisa, cola as linhas em `learnings/AAAA-MM.md` e abre um PR na fábrica; se passar de 400 linhas, divide em lotes (G4). No `LEARNINGS.md` entram só a síntese e o que escapou do revisor ou mudou o processo (FR9). Tipo recorrente (3 ou mais) vira item do `checklists/review.md` ou regra automática. No fim do mês do Codex: resumo no topo do `LEARNINGS.md` e a decisão de FQ3 em ADR.

## Referência rápida

Cada comando usado acima, com o resultado da verificação nesta máquina (2026-12-13). Coluna "Origem": o `--help` (ou execução) de onde a sintaxe foi copiada.

| Comando | Status | Origem |
|---|---|---|
| `orca agent-context` | ✅ verificado | executado; é o esquema de comandos |
| `orca status` | ✅ verificado | `orca status --help` e execução (sem campo de uso/limite) |
| `orca agent installed` | ✅ verificado | `orca agent installed --help` (ids: `claude`, `codex`, `copilot`) |
| `orca agent models --agent <id>` | ✅ verificado | `orca agent models --help` e execução |
| `orca repo list` | ✅ verificado | `orca repo list --help` e execução |
| `orca repo add --path <caminho>` | ✅ verificado | `orca repo add --help` |
| `orca worktree list` | ✅ verificado | `orca worktree list --help` e execução |
| `orca worktree show --worktree <seletor> --json` | ✅ verificado | `orca worktree show --help` |
| `orca worktree create --repo path:<p> --name <n> --branch <b> --base-branch main --issue <n> --no-parent --json` | ✅ verificado | `orca worktree create --help` |
| `orca worktree create ... --agent <id> --model <id> --prompt <texto>` | ✅ verificado | `orca worktree create --help` |
| `orca agent launch --agent <id> --worktree <seletor> --model <id> --effort <nível> --surface terminal --focus --prompt <texto> --json` | ✅ verificado | `orca agent launch --help` |
| `orca agent list --worktree <seletor> [--state ...]` | ✅ verificado | `orca agent list --help` |
| `orca agent read <id>` | ✅ verificado | `orca agent read --help` |
| `orca terminal list --worktree <seletor>` | ✅ verificado | `orca terminal list --help` |
| `orca terminal wait --terminal <handle> --for tui-idle` | ✅ verificado | `orca terminal wait --help` |
| `orca skills get orchestration [--reference ...]` | ✅ verificado | executado (`orca skills get orchestration`) |
| `orca orchestration run-create --objective <texto>` | ✅ verificado | `orca orchestration run-create --help` |
| `orca orchestration task-create --spec-file <arquivo> --task-title <t>` | ✅ verificado | `orca orchestration task-create --help` |
| `orca orchestration task-update --id <id> --status <s> --result <t>` | ✅ verificado | `orca orchestration task-update --help` |
| `orca orchestration dispatch --task <id> --to <handle>` | ✅ verificado | `orca orchestration dispatch --help` |
| `orca orchestration worker-start --spec-file ... --worktree ... --agent ...` | ✅ verificado | `orca orchestration worker-start --help` |
| `orca orchestration worker-read --dispatch <id>` | ✅ verificado | `orca orchestration worker-read --help` |
| `orca orchestration check` | ✅ verificado | `orca orchestration check --help` |
| `orca orchestration inbox --run <id> --full` | ✅ verificado | `orca orchestration inbox --help` |
| `orca orchestration send --to dispatch:<id> --subject ... --body-file ...` | ✅ verificado | `orca orchestration send --help` |
| `orca orchestration ask` / `reply --id <msg>` | ✅ verificado | `orca orchestration ask --help`, `reply --help` |
| `gh label create <nome> --color --description --force` | ✅ verificado | `gh label create --help` |
| `gh issue edit <n> --add-label --remove-label` | ✅ verificado | `gh issue edit --help` |
| `gh pr review <n> --comment --body-file <arquivo>` | ✅ verificado | `gh pr review --help` |
| `gh pr diff <n>` | ✅ verificado | `gh pr diff --help` |
| `gh pr list --state merged --search ... --json number` | ✅ verificado | `gh pr list --help` |
| `gh pr merge <n> --auto --squash` | ✅ verificado | `gh pr merge --help` (depende do plano do GitHub, FQ7) |
| `git -C "$FAB" describe --tags` | ✅ verificado | executado |
| `fabrica task-to-issue TASKS_MD ID [--repo] [--dry-run]` | ✅ verificado | `fabrica task-to-issue --help` |
| `fabrica collect-learnings --repo --since` | ✅ verificado | `fabrica collect-learnings --help` |
| Argumentos extras ao agente (`-c sandbox_mode=...`, `-c approval_policy=...`) | ❌ não suportado | `orca agent launch --help` e `orca worktree create --help` não têm flag para isso |
| Prompt inicial lido de arquivo (`--prompt-file`) | ❌ não suportado | `orca agent launch --help`: só `--prompt <text>` |
| Medidor de uso/limite da assinatura por CLI | ❌ não suportado | `orca status --help`, `orca agent-context`, `orca account list --help`: sem campo de uso; ver o medidor na interface do Orca (não há comando de CLI) |
| Merge automático em repositório privado no GitHub Free | ❌ não suportado | limitação do plano (FQ7), não do Orca |
