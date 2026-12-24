# fabrica

Fábrica de software com agentes de IA. Um agente constrói, outro (outra ferramenta ou outro modelo, sempre em sessão nova) revisa, e gates automáticos no CI decidem se o PR pode entrar. O humano escreve e aprova as specs, guarda os segredos e define o nível de autonomia.

O primeiro produto é o [`app-financas`](https://github.com/lavnicki/app-financas), no ar desde 2026-12-23.

## Como funciona

```mermaid
flowchart LR
    S[spec, design e tasks<br/>aprovados pelo dono] --> I[Issue]
    I --> B[Construtor<br/>worktree próprio]
    B -- PR --> R[Revisor<br/>outra ferramenta ou modelo,<br/>sessão nova]
    R -- pede mudança<br/>até 3 ciclos --> B
    R -- parecer --> G{Gates<br/>G1 a G4}
    G -- com dono delegado --> K[merge-check] --> M[Merge]
    G -- sem delegação:<br/>dono ou auto-merge --> M
    M --> D[Deploy canário<br/>G5]
    R --> L[LEARNINGS]
    L -. vira checklist ou teste .-> R
```

| Gate | O que garante |
|---|---|
| G1 | Testes, lint e tipos verdes |
| G2 | Testes de contrato do conector de dados, só com dados fictícios. Como complemento, o `scan-sensitive` procura CPF, CNPJ, cartão e e-mail real |
| G3 | Parecer aprovado no commit atual, por executor ou modelo diferente do construtor |
| G4 | PR de até 400 linhas |
| G5 | Deploy com smoke test antes de receber tráfego |
| G6 | Até 3 ciclos por tarefa e pausa perto do limite da assinatura |

Se o 3º ciclo não aprova, a tarefa para e é reespecificada. Nenhum gate é afrouxado para destravar a fila.

### Níveis de autonomia

| Nível | Quem revisa | Quem faz o merge |
|---|---|---|
| 0 | Dono | Dono |
| 1 | Agente revisor | Dono |
| 2 | Agente revisor e gates | Automático, se tudo está verde |
| 3 | Fora de escopo por enquanto | — |

Subir de nível é decisão registrada do dono, e cada passagem tem o seu critério (FR6):

- **0 → 1:** entender o fluxo e as falhas típicas, documentadas no `LEARNINGS.md`.
- **1 → 2:** 10 PRs seguidos sem o dono discordar do revisor.
- **2 → 3:** todos os gates ativos e estáveis, e o rollback testado.

O dono também pode delegar as decisões do dia a dia à sessão principal (FR12); nesse caso o merge só acontece depois do `fabrica merge-check`, e cada decisão fica registrada no PR.

## Resultados até 2026-12-24

Medidos nos PRs do `app-financas`, de 13 a 23/12:

| Métrica | Meta | Resultado |
|---|---|---|
| FM4: ciclos construir → revisar por PR | até 3, em média | 1,83 |
| FM2: custo além das assinaturas | zero | Nenhuma API paga |

A FM1 (parte das tarefas do `tasks.md` que vira PR feito por agente) ainda não foi medida: falta contar as tarefas, e não os PRs. À parte dela, os 133 PRs mergeados do app têm um agente como construtor.

As revisões do app geraram 618 achados: 122 `blocker`, 164 `major` e 332 `minor`. O resumo por executor e os problemas que escaparam da revisão estão no [`LEARNINGS.md`](LEARNINGS.md).

## Estrutura

| Caminho | Conteúdo |
|---|---|
| [`specs/fabrica/`](specs/fabrica/) | Requisitos, design (com ADRs) e tarefas da própria fábrica |
| [`roles/`](roles/) | Prompts do construtor e do revisor |
| [`checklists/review.md`](checklists/review.md) | O que o revisor confere em todo PR |
| [`executors.md`](executors.md) | Qual ferramenta e modelo faz cada papel |
| [`runbook-orca.md`](runbook-orca.md) | Passo a passo para rodar uma tarefa no Orca |
| [`LEARNINGS.md`](LEARNINGS.md), [`learnings/`](learnings/) | Resumo dos aprendizados e registro completo dos achados |
| [`templates/`](templates/) | Arquivos que o produto copia ao adotar a fábrica |
| [`actions/`](actions/) | Composite actions dos gates: `pr-size`, `review-gate`, `scan-sensitive` |
| `src/fabrica_tools/` | CLI `fabrica` |

## CLI

| Comando | Uso |
|---|---|
| `fabrica pr-size` | G4: falha se o PR passa do limite |
| `fabrica review-gate` | G3: exige o parecer aprovado no commit atual |
| `fabrica scan-sensitive` | G2: procura dados sensíveis nos arquivos versionados |
| `fabrica task-to-issue` | Cria a issue a partir de uma tarefa do `tasks.md` |
| `fabrica merge-check` | Confere a política e os gates antes do merge delegado |
| `fabrica collect-learnings` | Extrai os achados dos pareceres dos PRs |

## Adoção por um produto

O produto fixa uma tag da fábrica em `.fabrica/version` e guarda só uma camada fina:

1. Copiar de `templates/`: `AGENTS.base.md` (para o `AGENTS.md`), as permissões do Claude e do Codex, os templates de PR e issue, `pr-gates.yml`, `review-gate.yml`, `levels.md` e `policy.toml`.
2. Trocar `<OWNER>` e `<TAG>` nos workflows e preencher, em `policy.toml`, os nomes exatos dos checks de G1 e G2.
3. Criar os labels e registrar o repositório no Orca ("Antes de tudo", no runbook).
4. Começar no nível 0.

Versão atual: `v0.2.2`. Um exemplo completo é o próprio `app-financas`.

## Desenvolvimento

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pre-commit install
python scripts/check.py     # ruff, mypy e pytest
```
