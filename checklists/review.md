# Checklist de review

O revisor aplica estes itens a cada PR. Este arquivo cresce com o `LEARNINGS.md`: tipo de erro recorrente (≥ 3) vira item aqui. O item 12 entrou por um incidente só, que quebrou a `main` (#199 e #200 do `app-financas`).

1. Escopo de arquivos: o PR altera só os arquivos listados na tarefa.
2. Há um teste que falharia sem o código novo.
3. O critério de pronto da tarefa foi atendido.
4. As regras do `AGENTS.md` foram seguidas.
5. O acesso a dados passa pelo caminho autorizado do produto.
6. Nada sensível em logs (dados pessoais ou financeiros).
7. Sem segredo nem dado real (código, fixtures, testes, mensagens).
8. Nomes e tipos conforme a tarefa.
9. O PR tem no máximo 400 linhas alteradas.
10. Concorrência: o que decide uma escrita é lido depois da trava, e as travas são tomadas sempre na mesma ordem.
11. Datas: fuso explícito, sem relógio implícito em regra, com teste de virada de mês.
12. A base do PR está atualizada: se a `main` mudou os mesmos diretórios, atualize o branch e revise de novo.
