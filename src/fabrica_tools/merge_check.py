"""Conferência do merge delegado (FR12): só libera o merge com G1-G4 provados no commit atual."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass

from fabrica_tools.review_gate import GateResult

GATES = ("G1", "G2", "G3", "G4")
KEYS = frozenset({"level", "delegated_owner", "checks"})
LOCAL = "check local"
_SHA = re.compile(r"^[0-9a-fA-F]{40}$")
_PLACEHOLDER = re.compile(r"<[^<>]*>")


@dataclass(frozen=True)
class Policy:
    """Política vigente lida do `.fabrica/policy.toml`; `error` diz por que ela não vale."""

    level: int
    delegated: bool
    required: dict[str, tuple[str, ...]]
    error: str | None = None


def _invalid(reason: str) -> Policy:
    return Policy(0, False, {}, reason)


def parse_policy(text: str) -> Policy:
    """Lê o TOML estrito: só `level` (0-3), `delegated_owner` (booleano) e `[checks]` G1-G4.

    O `tomllib` já recusa chave duplicada e sintaxe inválida; número gigante
    (`ValueError`) e aninhamento profundo (`RecursionError`) também invalidam a política.
    Aqui se recusa chave desconhecida ou ausente e tipo diferente do exato
    (`level = true` não é nível).
    Os motivos são textos fixos e nunca repetem valor lido.
    """
    try:
        data = tomllib.loads(text)
    except (ValueError, RecursionError):  # ValueError inclui TOMLDecodeError
        return _invalid("policy.toml não é TOML válido (ou repete chave)")
    if set(data) != KEYS:
        return _invalid("policy.toml precisa ter exatamente level, delegated_owner e [checks]")
    level, delegated, checks = data["level"], data["delegated_owner"], data["checks"]
    if type(level) is not int or not 0 <= level <= 3:
        return _invalid("'level' tem de ser um inteiro de 0 a 3")
    if type(delegated) is not bool:
        return _invalid("'delegated_owner' tem de ser true ou false")
    if not isinstance(checks, dict) or set(checks) != set(GATES):
        return _invalid("'[checks]' precisa ter exatamente G1, G2, G3 e G4")
    required: dict[str, tuple[str, ...]] = {}
    for gate in GATES:
        names = checks[gate]
        if not isinstance(names, list) or not names:
            return _invalid(f"'checks.{gate}' tem de ser uma lista não vazia")
        if not all(isinstance(name, str) and name and name == name.strip() for name in names):
            return _invalid(f"'checks.{gate}' tem nome vazio, não textual ou com espaço nas pontas")
        required[gate] = tuple(names)
    return Policy(level, delegated, required)


def evaluate(
    policy: Policy,
    sha: str,
    labels: list[str],
    checks: list[tuple[str, bool]],
    review: GateResult,
) -> GateResult:
    """Decide se o merge delegado pode acontecer no commit `sha`.

    Os motivos são textos fixos: nunca repetem valor recebido (SHA, nome de check ou
    motivo do G3), para que a CLI possa imprimi-los sem vazar dados.
    """
    if not _SHA.fullmatch(sha):
        return GateResult(False, "SHA inválido")
    if policy.error:
        return GateResult(False, f"política inválida: {policy.error}")
    if not policy.delegated:
        return GateResult(False, "política vigente sem delegated_owner = true")
    if policy.level == 2 and "level-2" not in labels:
        return GateResult(False, "nível 2 exige o label level-2")
    if not review.ok:
        return GateResult(False, "G3: sem review cruzado aprovado no commit atual")
    for gate in GATES:
        names = policy.required.get(gate, ())
        if not names or any(_PLACEHOLDER.search(name) for name in names):
            return GateResult(False, f"política sem {gate} configurado")
        if LOCAL in names:
            return GateResult(False, f"{gate}: 'check local' ainda não é suportado (F-T16)")
        for name in names:
            results = [ok for check_name, ok in checks if check_name == name]
            if not results or not all(results):
                return GateResult(False, f"{gate}: check obrigatório ausente ou não aprovado")
    return GateResult(True, "merge liberado")
