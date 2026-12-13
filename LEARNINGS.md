# LEARNINGS

Registro central de achados de review, de todos os produtos. Uma linha por achado.

Agentes nos repositórios dos produtos **não escrevem aqui**. As linhas são propostas por `fabrica collect-learnings` (a partir dos comentários `REVIEW:` dos PRs) e adicionadas pelo dono via PR na fábrica.

| Data | Projeto | Task | Tier | Builder | Reviewer | Achado | Severidade | Pego por | Ação |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-13 | fabrica | F-T5 | standard | claude/claude-sonnet-5-5 | claude/claude-opus-5-5 (sessão principal) | actions/pr-size/action.yml:5 — YAML inválido (`ex.: origin/main` sem aspas); o revisor não validou o YAML e o erro só apareceu quando o app usou a action | blocker | gate | teste `tests/test_yaml_files.py` valida todo YAML versionado (v0.1.1) |
| 2026-12-13 | fabrica | F-T6 | standard | claude/claude-sonnet-5-5 | claude/claude-opus-5-5 (sessão principal) | src/fabrica_tools/review_gate.py — G3 comparava a data do review com a data do commit, que vem do relógio da máquina de quem comitou; com o relógio 2 min adiantado, um review válido sumia (e um review velho poderia valer) | major | dono | o review só vale se `commit_id` == `head.sha` do PR; comentário solto não conta mais (v0.1.2) |
| 2026-12-13 | fabrica | F-T6 | standard | claude/claude-sonnet-5-5 | claude/claude-opus-5-5 (sessão principal) | src/fabrica_tools/review_gate.py — parecer com CRLF (Codex no Windows) não era reconhecido: `REVIEW: APPROVED\r` não casava com `[ \t]*$`, e o gate ficava no CHANGES_REQUESTED anterior | major | dono | normaliza CRLF/CR antes de ler `REVIEW:`/`Builder:`/`Reviewer:`; testes com CRLF (v0.1.3) |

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

