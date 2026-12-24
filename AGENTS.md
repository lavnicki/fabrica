<!-- fabrica: v0.1.0 -->
# Regras comuns a todo produto da fábrica

## Regras que você NUNCA quebra

1. Nunca ler, criar, imprimir ou pedir segredos, `.env` real, credenciais ou dados reais de usuários.
2. Não desligar nem afrouxar gates, testes de segurança/isolamento ou permissões.
3. Não alterar testes de aceitação para passar: mude a spec antes.
4. Logs nunca contêm dados pessoais nem financeiros.
5. Só altere os arquivos listados na tarefa. Se precisar de outro, pare e pergunte.
6. Uma tarefa por PR, com `Task:`, `Builder:` e `Cycle:` preenchidos.

## Fluxo SDD

- As specs ficam em `specs/<feature>/` (`spec.md`, `design.md`, `tasks.md`).
- Os commits e o PR referenciam `T-xx` (tarefa) e `R*` (requisito).

---

# Específico deste repositório (`fabrica`)

## Mapa do repositório

```
README.md                      # visão geral da fábrica
AGENTS.md                      # regras para agentes que trabalham NA fábrica
CLAUDE.md                      # "@AGENTS.md"
specs/fabrica/                 # spec, design e tasks da fábrica
roles/builder.md               # prompt do papel construtor (independe de ferramenta)
roles/reviewer.md              # prompt do papel revisor
checklists/review.md           # checklist que o revisor aplica (cresce com o LEARNINGS)
executors.md                   # papel x tier -> executor/modelo (trocar aqui = trocar executor)
runbook-orca.md                # passo a passo dos níveis 0-2 no Orca, para qualquer produto
LEARNINGS.md                   # registro CENTRAL: resumo e o que escapou do revisor
learnings/AAAA-MM.md           # achados do mês (saída do collect-learnings)
templates/
  AGENTS.base.md               # regras invioláveis comuns; o AGENTS.md do produto copia
  claude-settings.json         # permissões negadas (segredos, gcloud, psql remoto)
  codex-config.toml            # equivalente para o Codex
  PULL_REQUEST_TEMPLATE.md     # template de PR do produto
  ISSUE_TEMPLATE-task.md       # template de issue de tarefa
  pr-gates.yml                 # workflow do G4 que o produto copia
  review-gate.yml              # workflow do G3 que o produto copia
  levels.md                    # registro de nível de autonomia do produto
  policy.toml                  # política lida pelo merge-check (FR12)
src/fabrica_tools/             # pacote Python: funções puras + CLIs
  pr_size.py                   # G4: tamanho do PR
  review_gate.py               # G3: review cruzado
  scan_sensitive.py            # G2: CPF/CNPJ/cartão/e-mail real
  task_to_issue.py             # FR1: tarefa -> issue
  collect_learnings.py         # FR9: propõe linhas do LEARNINGS a partir dos comentários REVIEW
  merge_check.py               # FR12: confere o merge delegado (política + G1-G4)
actions/                       # composite actions que os produtos chamam
  pr-size/action.yml
  review-gate/action.yml
  scan-sensitive/action.yml
tests/                         # testes da fábrica
.github/workflows/ci.yml       # CI da própria fábrica + release por tag
```

## Verificação

Antes de abrir o PR, rode `python scripts/check.py` (ruff, mypy e pytest).
