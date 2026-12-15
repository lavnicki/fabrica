<!-- fabrica: vX.Y.Z -->
# Nível de autonomia deste produto

Nível atual: 0

## Histórico

| Data | De | Para | Motivo |
|---|---|---|---|

## Concordâncias seguidas

Concordâncias seguidas: 0

Conta os PRs seguidos em que o dono concordou com o revisor. Zera a cada discordância. Chegando a 10, o dono pode decidir subir ao nível 2. Regressão em produção vinda de PR auto-aprovado desce um nível, com uma linha no histórico.

O `.fabrica/policy.toml` (modelo em `templates/policy.toml` da fábrica) é a parte que a máquina lê: nível, dono delegado (FR12) e os checks que provam G1–G4. Ele muda junto com este arquivo, por decisão do dono. Com `delegated_owner = true`, um PR mergeado por delegação em que o coordenador seguiu o revisor soma 1 em `Concordâncias seguidas`; se o dono discordar na auditoria (1 em 5 PRs), o contador volta a 0 e a delegação é desligada.
