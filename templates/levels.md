<!-- fabrica: vX.Y.Z -->
# Nível de autonomia deste produto

Nível atual: 0

Dono delegado: não

Checks obrigatórios: G1=<checks do CI de testes, ou check local>; G2=<check de dados fictícios/sensíveis, ou check local>; G3=review; G4=size

## Histórico

| Data | De | Para | Motivo |
|---|---|---|---|

## Concordâncias seguidas

Concordâncias seguidas: 0

Conta os PRs seguidos em que o dono concordou com o revisor. Zera a cada discordância. Chegando a 10, o dono pode decidir subir ao nível 2. Com `Dono delegado: sim` (FR12), a sessão principal toma as decisões do dono no fluxo e as registra como `Decisão delegada:`, sem afrouxar gates nem limites; `Checks obrigatórios` diz, por gate, os nomes exatos dos checks do CI (separados por vírgula) ou `check local` (o `scripts/check.py` no commit do PR), e o `fabrica merge-check` bloqueia enquanto houver `<...>`; subir de nível, segredos e gastos continuam com o dono. Regressão em produção vinda de PR auto-aprovado desce um nível, com uma linha no histórico.
