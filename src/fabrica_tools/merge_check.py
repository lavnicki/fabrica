"""Conferência do merge delegado (FR12): só libera o merge com G1-G4 provados no commit atual."""

from __future__ import annotations

import re
from dataclasses import dataclass

from fabrica_tools.review_gate import GateResult

GATES = ("G1", "G2", "G3", "G4")
LEVELS = ("0", "1", "2", "3")
LOCAL = "check local"
_SHA = re.compile(r"^[0-9a-fA-F]{40}$")


@dataclass(frozen=True)
class Levels:
    """Política vigente lida do `.fabrica/levels.md`; `error` diz por que ela não vale."""

    level: int
    delegated: bool
    required: dict[str, tuple[str, ...]]
    error: str | None = None


def _single(text: str, key: str) -> str | None:
    """Valor da única linha `<key>: valor`; ausente ou repetida → None.

    Conta também linhas com recuo e com outra caixa: uma segunda declaração, mesmo
    indentada, torna a política ambígua.
    """
    found = re.findall(rf"^[ \t]*{key}[ \t]*:(.*)$", text, re.M | re.I)
    return found[0].strip() if len(found) == 1 else None


def parse_levels(text: str) -> Levels:
    """Lê, sem ambiguidade, `Nível atual` (0-3, FR6), `Dono delegado` e `Checks obrigatórios`."""
    level, delegated = _single(text, "Nível atual"), _single(text, "Dono delegado")
    checks = _single(text, "Checks obrigatórios")
    if level not in LEVELS:
        return Levels(0, False, {}, "'Nível atual' ausente, repetido ou fora de 0-3")
    if delegated not in ("sim", "não"):
        return Levels(int(level), False, {}, "'Dono delegado' ausente, repetido ou inválido")
    required: dict[str, tuple[str, ...]] = {}
    for part in (checks or "").split(";"):
        gate, sep, names = part.partition("=")
        gate = gate.strip()
        values = tuple(name.strip() for name in names.split(","))
        if not sep or gate not in GATES or gate in required or not all(values):
            return Levels(int(level), False, {}, f"'Checks obrigatórios' malformado: {part!r}")
        required[gate] = values
    return Levels(int(level), delegated == "sim", required)


def evaluate(
    levels: Levels,
    sha: str,
    labels: list[str],
    checks: list[tuple[str, bool]],
    review: GateResult,
) -> GateResult:
    """Decide se o merge delegado pode acontecer no commit `sha`."""
    if not _SHA.fullmatch(sha):
        return GateResult(False, f"SHA inválido: {sha!r}")
    if levels.error:
        return GateResult(False, f"política inválida: {levels.error}")
    if not levels.delegated:
        return GateResult(False, "política vigente sem 'Dono delegado: sim'")
    if levels.level == 2 and "level-2" not in labels:
        return GateResult(False, "nível 2 exige o label level-2")
    if not review.ok:
        return GateResult(False, f"G3: {review.reason}")
    for gate in GATES:
        names = levels.required.get(gate, ())
        if not names or any("<" in name for name in names):
            return GateResult(False, f"'Checks obrigatórios' sem {gate} configurado")
        if LOCAL in names:
            return GateResult(False, f"{gate}: 'check local' ainda não é suportado (F-T16)")
        for name in names:
            results = [ok for check_name, ok in checks if check_name == name]
            if not results or not all(results):
                return GateResult(False, f"{gate}: check '{name}' ausente ou não aprovado")
    return GateResult(True, f"merge liberado em {sha}")
