<!-- fabrica: vX.Y.Z -->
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
