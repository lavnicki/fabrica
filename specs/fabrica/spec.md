# Fábrica de software com agentes — Spec

> Fase 2 (Requisitos) do SDD. Documento agnóstico de ferramenta sempre que possível: os **papéis** são fixos, os **executores** (Claude Code, Codex etc.) são trocáveis.
> Origem: brainstorm de 13/12/2026, decisões D3, D6, D7, D8.
> Repositório próprio (`fabrica`), separado dos produtos. Primeiro produto atendido: repositório `app-financas` (`specs/app-financas/spec.md`).
> Outros projetos do dono (`linkedin-job-agent`, `roadmap-site`) só adotam a fábrica depois que ela estiver estável no nível 1.

## Problema

O app de finanças precisa ser construído com pouco tempo humano e sem custo além das assinaturas já existentes (Claude, ChatGPT/Codex por 1 mês). Agentes de IA escrevem código bem, mas sozinhos erram de formas previsíveis (escopo que escapa, testes fracos, loops que queimam crédito). Sem um processo, ou o humano revisa tudo e vira gargalo, ou os erros entram no código.

## Objetivo e métrica de sucesso

**Objetivo**: uma linha de produção em que agentes executam a maior parte do desenvolvimento, com a autonomia ligada **por níveis** e com o humano substituído por **gates automáticos**, nunca simplesmente removido (D6).

**Princípio**: o app guia a fábrica. A fábrica só ganha uma peça (papel, automação, gate) quando o app precisa dela.

**Métricas**:
- **FM1**: ≥ **70%** das tarefas do `tasks.md` do app viram PR feito por agente, com o humano só revisando ou aprovando.
- **FM2**: **custo zero** além das assinaturas: nenhuma API paga e nenhum serviço pago.
- **FM3**: **zero incidentes** de agente lendo dado financeiro real ou segredo.
- **FM4**: no máximo 3 ciclos construir→revisar por tarefa em média. Tarefas que estouram isso indicam tarefa mal especificada.

**Resultado parcial (2026-12-24, `app-financas`):** sem API paga (FM2) e média de 1,83 ciclo por PR mergeado (FM4). A FM1 ainda não foi medida: ela conta tarefas do `tasks.md`, e o número disponível é de PRs (os 133 mergeados têm um agente como construtor). Detalhe no `LEARNINGS.md`.

## Fora de escopo (por enquanto)

- Nível 3 (nuvem, disparado por evento sem o PC ligado). Só entra se o app precisar.
- Ferramentas que exigem API paga ou que não usam a assinatura oficial (OpenCode com Claude, OpenHands, OpenClaw).
- Plugins que burlam restrições de assinatura (violam termos).
- Bot de planejamento que escreve specs sozinho. Decidir o que construir é sempre humano.

## Papéis

| Papel | Responsabilidade | Executor atual | Executor substituto |
|---|---|---|---|
| **Humano (dono)** | Escreve e aprova specs, guarda os segredos, decide merges nos níveis 0–1, lê o resumo no nível 3 | Dono | — |
| **Construtor** | Pega uma tarefa, implementa num worktree isolado, escreve testes e abre o PR | Claude Code | Codex (alternado) |
| **Revisor** | Lê o diff contra o critério de pronto, os ADRs e o checklist de review. Aprova ou pede mudança | Codex (mês grátis) | Claude Code em sessão separada, com contexto limpo e modelo diferente do construtor. Opcional: OpenCode com modelo gratuito |
| **Gates** | Verificações automáticas e determinísticas que bloqueiam o merge | CI | — |

## Requisitos funcionais

**FR1 — Fila de tarefas**
Como dono, quero que as tarefas venham do `tasks.md` e sejam rastreadas como issues para acompanhar e, no futuro, disparar por evento.
- **Dado** uma tarefa do `tasks.md` pronta para execução, **quando** ela entra em execução, **então** existe uma issue no GitHub ligada a ela (ID da tarefa no título) e o `tasks.md` continua sendo a fonte da verdade.
- **Dado** um PR, **quando** ele é aberto, **então** referencia a issue e o ID da tarefa.

**FR2 — Isolamento por tarefa**
Como dono, quero que cada tarefa rode num worktree/branch próprio para agentes em paralelo não se atrapalharem.
- **Dado** duas tarefas marcadas como paralelas, **quando** executadas ao mesmo tempo, **então** cada uma tem worktree e branch próprios, e uma não altera arquivos da outra.

**FR3 — Construtor**
- **Dado** uma tarefa, **quando** o construtor a executa, **então** altera só os arquivos listados na tarefa, segue os ADRs citados e roda o teste de "pronto" antes de abrir o PR.
- **Dado** que a tarefa é ambígua, **quando** o construtor percebe isso, **então** para e reporta a dúvida, em vez de adivinhar.

**FR4 — Revisor independente**
- **Dado** um PR, **quando** ele é revisado, **então** o revisor é um executor ou modelo **diferente** do construtor e usa o `factory/roles/reviewer.md` e o checklist do repositório.
- **Dado** o parecer do revisor, **quando** há pedido de mudança, **então** o construtor corrige e o ciclo se repete até aprovação e gates verdes.

**FR5 — Papéis independentes de ferramenta**
- **Dado** os papéis, **quando** um executor sai (ex.: fim do mês do Codex), **então** trocar o executor exige só mudar qual CLI abre no Orca. Prompts, checklists e critérios ficam em `factory/` no repositório.

**FR6 — Níveis de autonomia**
Como dono, quero ligar a autonomia por níveis, com critério objetivo para subir.

| Nível | Quem dispara | Quem revisa | Quem dá merge | Critério para subir |
|---|---|---|---|---|
| 0 — Estudo | Dono, no Orca | Dono | Dono | Entender o fluxo e as falhas típicas (documentadas no LEARNINGS) |
| 1 — Bot revisa bot | Dono | Revisor | Dono | **10 PRs seguidos** sem o dono discordar do revisor |
| 2 — Auto-merge | Fila/evento | Revisor + gates | Automático se tudo verde | Todos os gates de FR7 ativos e estáveis + rollback testado |
| 3 — Autônomo | Tarefas geradas da spec aprovada | Revisor + gates | Automático | Dono só lê resumo periódico |

- **Dado** um nível, **quando** o critério de subida é atingido, **então** a subida é decisão registrada do dono (não automática).
- **Dado** uma regressão (bug em produção vindo de PR auto-aprovado), **quando** detectada, **então** a fábrica desce um nível até a causa virar gate ou checklist.

**FR12 — Dono delegado**
Como dono, quero poder delegar as minhas decisões do dia a dia à sessão principal, para a fábrica andar sem eu aprovar cada passo, **sem afrouxar gates nem limites**.
- **Dado** um produto com `delegated_owner = true` no `.fabrica/policy.toml` da branch padrão (decisão registrada do dono, com data no `levels.md`), **quando** o fluxo pede uma decisão do dono, **então** a sessão principal (coordenador) decide em nome dele e registra **cada** decisão com o prefixo `Decisão delegada:` no PR (ou na issue, se o PR ainda não existe), antes de executá-la; se o registro falhar, não executa.
- **Dado** a delegação, **quando** um PR tem `REVIEW: APPROVED` no commit atual, **então** o coordenador só faz o merge (merge commit, amarrado ao commit conferido com `--match-head-commit`) depois de o `fabrica merge-check` aprovar esse commit: política lida da branch padrão (nunca do PR), em TOML estrito; cada check listado em `[checks]` para G1–G4 aprovado em todas as execuções do commit (G1 e G2 rodam no CI do produto; sem eles, bloqueia); head e corpo do PR inalterados durante a conferência; no nível 2, o label `level-2`. Sem essas condições não há merge, nem por delegação.
- **Dado** a delegação, **quando** o fluxo pede que o dono revise (nível 0), **então** o coordenador lança um revisor independente (sessão nova, executor ou modelo diferente do construtor, FR4) e publica o parecer; ele nunca revisa o que construiu.
- **Dado** a delegação, **quando** o 2º ciclo termina sem aprovação e o construtor errou o que a spec já diz, **então** o coordenador pode subir o tier (FR11) para o 3º ciclo, sem zerar a contagem. **Quando** a 3ª revisão pede mudança (FR8), a tarefa fica em `needs-human`; a única decisão delegada é **reespecificar** (FRK4): uma tarefa nova no `tasks.md`, com os achados como requisitos e contagem própria. O PR antigo é fechado com referência à nova tarefa. Achados `[minor]` de um review aprovado viram issue de acompanhamento.
- **Dado** a delegação, **então** o teto de uso continua em ~80% (FR8): antes de cada disparo **e antes de a sessão principal iniciar uma construção**, o coordenador lê o uso da conta do executor que vai rodar (Codex: `rate_limits.used_percent` no registro de sessão dessa conta) e não dispara a partir de 80%; sem leitura válida dessa conta (inclusive o Claude, FQ2), pergunta ao dono, e a confirmação vale até a renovação da janela que o dono informar. Ao bater o limite, retoma sozinho no mesmo worktree, tarefa e ciclo depois da renovação daquela janela, conferindo o uso de novo.
- **Dado** a delegação, **então** continuam **só** do dono: segredos e dados reais (FNF1, FNF2, FF2-7), subir de nível (FF2-4), gastos novos (ex.: FQ7) e mudar a delegação ou o `policy.toml`. Ele audita 1 em 5 PRs mergeados por delegação (FRK1); discordância zera as concordâncias e desliga a delegação até ele religá-la.

**FR7 — Gates automáticos** (obrigatórios antes do nível 2)
- **G1**: testes unitários e de integração, lint e type check no CI. Merge bloqueado se falhar.
- **G2**: testes de contrato do conector de dados com **dados fictícios** e nunca com dados reais.
- **G3**: review cruzado aprovado por executor/modelo diferente do construtor (FR4).
- **G4**: PR com **≤ 400 linhas alteradas**, sem contar lockfiles, código gerado e código de terceiros sem alteração em diretórios que o produto declara no `pr-gates.yml` (cada glob começa por um diretório literal). Acima disso o PR é rejeitado e a tarefa é quebrada.
- **G5**: deploy com health check e rollback automático se falhar.
- **G6**: teto de uso (FR8).

**FR8 — Teto de uso**
Como dono, quero que a fábrica não queime o crédito das assinaturas em loop.
- **Dado** uma tarefa, **quando** chega a **3 ciclos** construir→revisar sem aprovação, **então** para e escala para o dono (e a tarefa é marcada para reespecificação ou subida de tier).
- **Dado** o uso da janela da assinatura, **quando** atinge **~80%** do limite, **então** a fábrica não inicia novas tarefas até a janela renovar. As tarefas em andamento podem terminar o ciclo atual.

**FR9 — Aprendizado da fábrica**
Como dono, quero que o conhecimento fique no repositório, não na ferramenta.
- **Dado** um review, **quando** o revisor aponta um problema (ou deixa passar um que aparece depois), **então** isso é registrado (tarefa, executor, modelo, tipo do erro): o achado, em `learnings/<AAAA-MM>.md`; o que escapou do revisor ou mudou o processo, no `LEARNINGS.md`.
- **Dado** um tipo de erro recorrente (≥ 3 ocorrências), **quando** identificado, **então** vira item do checklist de review ou, se possível, regra de lint/teste.
- **Dado** o fim do mês grátis do Codex, **quando** ele sai, **então** o LEARNINGS já tem a comparação "qual modelo vai melhor em cada tipo de tarefa" e o checklist que alimenta o revisor substituto.

**FR10 — Alternância de papéis**
- **Dado** o mês do Codex, **quando** se passa ~1 em cada 5 tarefas, **então** inverte-se (Codex constrói, Claude revisa) e registra-se o resultado no LEARNINGS.

**FR11 — Roteamento por tier**
- **Dado** uma tarefa com `tier` (`light`/`standard`/`strong`), **quando** é executada, **então** usa o modelo correspondente (barato/médio/forte). Uma tarefa que falha sobe um tier.

## Requisitos não funcionais

- **FNF1 (segredos)**: agentes nunca leem, gravam nem rotacionam segredos (token do Pluggy, credenciais de deploy, chaves de criptografia). Segredos ficam fora do repositório e fora do alcance dos worktrees dos agentes.
- **FNF2 (dados reais)**: agentes nunca acessam dados financeiros reais. Ambientes de desenvolvimento e teste usam fixtures fictícias. Uso de MCP com dados reais (ex.: `pluggy-mcp-server`) só pelo dono, fora da fábrica.
- **FNF3 (termos)**: todo executor usa CLI oficial e assinatura própria. Nada de autenticação de assinatura em ferramenta de terceiros.
- **FNF4 (custo)**: R$ 0 além das assinaturas (D3). O limite é o crédito, não o calendário.
- **FNF5 (rastreabilidade)**: todo PR aponta para tarefa → requisito (R*/FR*) → spec.
- **FNF6 (ambiente)**: níveis 0–2 rodam no Orca, no PC do dono. O nível 3 exige outro ambiente (fora de escopo).

## Premissas

- FP1: o Orca consegue abrir Claude Code e Codex lado a lado no mesmo worktree e mostrar o uso/limite das assinaturas.
- FP2: o repositório fica no GitHub. Os dois são públicos desde 2026-12-18 (estudo de caso), e o CI de repositório público não consome cota.
- FP3: a cota gratuita de CI é suficiente para o volume de PRs do piloto.

## Questões em aberto

| # | Questão | Dono / próximo passo |
|---|---|---|
| FQ1 | ~~Automatizar o encadeamento construtor → revisor?~~ **Respondida**: no nível 2, o coordenador despacha os dois pela orquestração do Orca (runbook, "Nível 2") | Fechada |
| FQ2 | Como medir "% do limite da janela" de forma automática? **Parcial**: o Codex grava o uso no registro da sessão, e o runbook lê de lá; o Claude continua sem leitura por CLI | Aberta para o Claude |
| FQ3 | Qual revisor substituto adotar depois do Codex (Claude com outro modelo vs. OpenCode com modelo grátis) | Decidir com dados do LEARNINGS, fim do mês do Codex |
| FQ4 | Data de início e fim do mês grátis do Codex | Dono |
| FQ5 | ~~Cota de CI gratuita do GitHub é suficiente? (FP3)~~ **Respondida**: deixou de valer com os repositórios públicos (2026-12-18) | Fechada |
| FQ6 | Nível 3 na nuvem: como o revisor roda lá (Codex via API paga quebra FNF4) | Só se o app precisar |
| FQ7 | GitHub Free não tem proteção de branch, *auto-merge* nem revisor de environment em repositório privado. Para o nível 2 (merge automático com gates obrigatórios): assinar GitHub Pro (US$ 4/mês), tornar o repositório público ou fazer o merge por um workflow que confere os checks | **Respondida**: os repositórios são públicos desde 2026-12-18, o que libera a proteção de branch e o *auto-merge* sem custo (a proteção ainda não foi ligada). Com dono delegado (FR12), quem faz o merge é o coordenador, depois do `fabrica merge-check`. Sem delegação, vale o *auto-merge* do GitHub ou o merge pelo dono (runbook, passo 9) |

## Decisões tomadas na Fase 2 (fábrica)

| # | Decisão |
|---|---|
| FF2-1 | Fila de tarefas = `tasks.md` (fonte da verdade) + GitHub Issues por tarefa em execução |
| FF2-2 | Limite de PR = 400 linhas alteradas (sem lockfiles e código gerado) |
| FF2-3 | Teto de uso = máx. 3 ciclos construir→revisar por tarefa + pausa em ~80% do limite da janela |
| FF2-4 | Subir de nível é decisão registrada do dono. Regressão desce um nível |
| FF2-5 | Erro recorrente (≥ 3x) no LEARNINGS vira checklist ou lint/teste |
| FF2-6 | A fábrica vive num repositório próprio (`fabrica`). Cada produto mantém só uma camada fina (AGENTS.md, permissões, CI do produto, chamada aos gates da fábrica por versão fixa) |
| FF2-9 | Dono delegado (FR12): opcional por produto, no `.fabrica/policy.toml` (lido pela máquina, TOML estrito) com registro no `levels.md`. Não muda nível, gates nem limites; muda só quem toma as decisões do dono no fluxo (2026-12-15, pedido do dono no `app-financas`) |
| FF2-7 | Exceção à FNF1: o bootstrap de infraestrutura (contas, projeto GCP, OAuth, Supabase, Pluggy, Resend) é feito pela **sessão principal** com o dono aprovando cada comando. Valores de segredos são digitados pelo dono no próprio terminal, nunca vistos pelo agente. Workers da fábrica continuam sem acesso |
