# LEARNINGS

Registro central de achados de review, de todos os produtos. Uma linha por achado.

Agentes nos repositórios dos produtos **não escrevem aqui**. As linhas são propostas por `fabrica collect-learnings` (a partir dos comentários `REVIEW:` dos PRs) e adicionadas pelo dono via PR na fábrica.

| Data | Projeto | Task | Tier | Builder | Reviewer | Achado | Severidade | Pego por | Ação |
|---|---|---|---|---|---|---|---|---|---|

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

