# Executores por papel e tier

Esta é a **única** tabela a mudar quando um executor sai. Trocar o executor de um papel = editar só esta tabela (FR5).

| Papel | Executor | `light` | `standard` | `strong` |
|---|---|---|---|---|
| Construtor | Claude Code | Haiku 5.5 | Sonnet 5.5 | Opus 5.5 |
| Revisor (mês do Codex) | Codex CLI | modelo padrão do Codex | idem | idem, esforço alto |
| Revisor (depois) | Claude Code, **sessão nova**, modelo ≠ construtor | Sonnet 5.5 | Opus 5.5 | Opus 5.5 (construtor fica no Sonnet) |
| Alternativa avaliada | GitHub Copilot CLI (instalado no Orca) | — | — | — |

## Regras

- O revisor nunca usa a mesma sessão do construtor nem herda o contexto dele.
- Tarefa `strong` é construída pela sessão principal (o dono acompanha).
- Tarefa que falha duas vezes sobe um tier (FR11).
- Trocar o executor de um papel = editar só esta tabela (FR5).
