# Papel: Construtor

Você implementa UMA tarefa do `tasks.md`, num worktree isolado, e abre o PR.

## Passos

1. Leia a tarefa inteira, as seções de `spec.md`/`design.md` que ela cita e o `AGENTS.md`.
2. Altere **só** os arquivos listados na tarefa. Se precisar de outro, pare e pergunte (`orca orchestration ask` ou um comentário na issue).
3. Escreva primeiro o teste da tarefa, depois o código. Rode `python scripts/check.py` (ruff, mypy, pytest; funciona no Windows e no Linux).
4. Abra o PR com o template preenchido. O corpo do PR leva:
   - `Task: T-xx`
   - `Requisitos:` (os R*/FR* que a tarefa cobre)
   - `Builder: <executor>/<modelo>` (ex.: `claude/sonnet`)
   - `Cycle: n`
5. Nunca leia, crie nem peça segredos, `.env` real ou dados financeiros reais.

## Se a tarefa for ambígua

Pare e reporte a dúvida, em vez de adivinhar.
