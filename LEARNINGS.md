# LEARNINGS

Registro central de aprendizados, de todos os produtos.

Agentes nos repositórios dos produtos **não escrevem aqui**. Os achados saem de `fabrica collect-learnings` (a partir dos comentários `REVIEW:` dos PRs) e entram por PR na fábrica.

| Data | Projeto | Task | Tier | Builder | Reviewer | Achado | Severidade | Pego por | Ação |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-13 | fabrica | F-T5 | standard | claude/claude-sonnet-5-5 | claude/claude-opus-5-5 (sessão principal) | actions/pr-size/action.yml:5 — YAML inválido (`ex.: origin/main` sem aspas); o revisor não validou o YAML e o erro só apareceu quando o app usou a action | blocker | gate | teste `tests/test_yaml_files.py` valida todo YAML versionado (v0.1.1) |
| 2026-12-13 | fabrica | F-T6 | standard | claude/claude-sonnet-5-5 | claude/claude-opus-5-5 (sessão principal) | src/fabrica_tools/review_gate.py — G3 comparava a data do review com a data do commit, que vem do relógio da máquina de quem comitou; com o relógio 2 min adiantado, um review válido sumia (e um review velho poderia valer) | major | dono | o review só vale se `commit_id` == `head.sha` do PR; comentário solto não conta mais (v0.1.2) |
| 2026-12-13 | fabrica | F-T6 | standard | claude/claude-sonnet-5-5 | claude/claude-opus-5-5 (sessão principal) | src/fabrica_tools/review_gate.py — parecer com CRLF (Codex no Windows) não era reconhecido: `REVIEW: APPROVED\r` não casava com `[ \t]*$`, e o gate ficava no CHANGES_REQUESTED anterior | major | dono | normaliza CRLF/CR antes de ler `REVIEW:`/`Builder:`/`Reviewer:`; testes com CRLF (v0.1.3) |
| 2026-12-18 | app-financas | #199, #200 | — | vários | vários | os dois PRs passaram no CI, cada um sobre uma base antiga, e juntos quebraram a `main` | major | gate | o coordenador para o merge quando a `main` mudou os mesmos diretórios desde a base do PR; item 12 do checklist |
| 2026-12-23 | app-financas | A-T25 | human | claude/claude-opus-5-6 | — | infra/iam.tf — o repositório usa o *immutable subject* do GitHub no OIDC, e os bindings do WIF esperavam o formato antigo: nenhum job conseguiria autenticar (#280) | blocker | produção | prefixo do `sub` com os ids numéricos |
| 2026-12-23 | app-financas | A-T25 | human | claude/claude-opus-5-6 | — | `/healthz` — o Cloud Run reserva caminhos terminados em `z`; o smoke do primeiro deploy recebeu um 404 que não vinha do app (#281) | blocker | produção | rotas `/health` e `/ready`, com teste que proíbe rota terminada em `z` |
| 2026-12-23 | app-financas | A-T20b | standard | — | — | a CSP bloqueia o `<style>` do modal da Pluggy, e a janela de conexão ficava presa no carregamento (#186, #283) | major | produção | CSS próprio para o modal, sem afrouxar a CSP |

O registro completo, gerado por `fabrica collect-learnings`, fica em `learnings/`: [`2026-12.md`](learnings/2026-12.md). Esta tabela guarda só o que escapou do revisor ou mudou um gate, o checklist ou o processo.

## Como ler

- **Pego por**:
  - `reviewer`: o revisor apontou no review.
  - `gate`: um gate automático (CI, G1–G4) barrou.
  - `dono`: só o dono percebeu.
  - `produção`: só apareceu em produção.
- Um achado pego apenas por `dono` ou `produção` conta como **falha do revisor** (alimenta FQ3 e a regra de descida de nível).
- Tipo recorrente (≥ 3) vira item do `checklists/review.md` ou, de preferência, regra automática (lint custom, teste de arquitetura).
- Alternância (FR10): a cada 5ª tarefa no mês do Codex, inverter construtor e revisor e registrar com `Builder: codex/...`.

## Resumo por executor

PRs mergeados do `app-financas`, de 2026-12-13 a 2026-12-23. "1º ciclo" é aprovado sem pedido de mudança.

| Construtor | Tier | PRs | 1º ciclo | Ciclos, em média |
|---|---|---|---|---|
| Haiku 5.5 | light | 1 | 1 | 1,00 |
| Opus 5.5 | light | 4 | 3 | 1,25 |
| Sonnet 5.5 | standard | 38 | 20 | 1,58 |
| Opus 5.5 | standard | 18 | 9 | 1,61 |
| Opus 5.6 | standard | 18 | 6 | 2,06 |
| Opus 5.5 | strong | 42 | 19 | 1,90 |
| Opus 5.6 | strong | 1 | 1 | 1,00 |

Ficam fora 11 PRs sem tier. No total dos 133 PRs, a média é de 1,83 ciclo, e 62 passaram no 1º. Os números não comparam modelos em igualdade: as tarefas são diferentes, e o Opus 5.6 pegou as telas e a mudança de regra depois da entrada no ar.

**Leitura até aqui:**

- No tier `standard`, Sonnet 5.5 e Opus 5.5 ficaram empatados. Vale manter o Sonnet como construtor padrão.
- A maior parte dos achados está nas specs (274 de 671), e não no código (188). Spec em PR próprio, revisada antes do código, evita ciclos no PR do código.
- O que a revisão não pegou foi comportamento da plataforma (OIDC, caminhos reservados, CSP num navegador real). Isso só aparece com um deploy de verdade, então o primeiro deploy deve acontecer cedo.

## Tipos recorrentes

Contagem aproximada, por palavra-chave, nos 671 achados:

| Tipo | Achados | Onde é tratado |
|---|---|---|
| Teste que passa mesmo sem o código novo | ~60 | checklist, item 2 |
| Dado sensível em log ou mensagem de erro | ~40 | checklist, item 6; logger por allowlist no `app-financas` |
| Isolamento entre usuários | ~30 | checklist, item 5; teste por tabela no `app-financas` |
| Concorrência: leitura antes da trava, ordem de travas | ~30 | checklist, item 10 (novo) |
| Data e fuso: virada de mês, relógio implícito | ~10 | checklist, item 11 (novo) |
