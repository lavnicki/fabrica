# fabrica

Fábrica de software com agentes de IA: papéis (construtor/revisor), checklists, registro central de aprendizados, gates de CI reutilizáveis (composite actions) e templates que os repositórios de produto copiam. O primeiro produto atendido é o `app-financas`.

## Estrutura

- `specs/fabrica/`: especificação da própria fábrica (requisitos, design e tarefas).
- `roles/`: papéis de agente (construtor, revisor) e suas responsabilidades.
- `checklists/`: checklists usados pelos papéis nas revisões e entregas.
- `executors.md`: executores de agentes disponíveis e como são acionados.
- `runbook-orca.md`: procedimento operacional para rodar o fluxo com o Orca.
- `LEARNINGS.md`: registro central de aprendizados que alimenta as próximas tarefas.
- `templates/`: arquivos que os repositórios de produto copiam para se adotar a fábrica.
- `src/fabrica_tools/`: ferramentas de linha de comando (`fabrica`) usadas pelos gates e fluxos.
- `actions/`: composite actions de CI reutilizáveis.

Nota: a maioria desses itens ainda não existe; eles são criados por tarefas posteriores.

## Desenvolvimento

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
python scripts/check.py
```

## Adoção por um produto

Ver a tarefa F-T10 em `specs/fabrica/tasks.md`.
