"""Conferência do merge delegado (FR12): só libera o merge com G1-G4 provados no commit atual."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from fabrica_tools.review_gate import GateResult

GATES = ("G1", "G2", "G3", "G4")
LEVELS = ("0", "1", "2", "3")
LOCAL = "check local"
_SHA = re.compile(r"^[0-9a-fA-F]{40}$")
_PLACEHOLDER = re.compile(r"<[^<>]*>")


@dataclass(frozen=True)
class Levels:
    """Política vigente lida do `.fabrica/levels.md`; `error` diz por que ela não vale."""

    level: int
    delegated: bool
    required: dict[str, tuple[str, ...]]
    error: str | None = None


def _visible(text: str) -> str:
    """Texto em NFC e sem caracteres de formatação invisíveis (BOM, espaço de largura zero)."""
    normalized = unicodedata.normalize("NFC", text)
    return "".join(char for char in normalized if unicodedata.category(char) != "Cf")


def _fold(text: str) -> str:
    """Forma de comparação: compatibilidade (NFKD), sem acentos e sem caixa."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char)).casefold()


def _single(text: str, key: str) -> str | None:
    """Valor da única declaração `<key>: valor`; ausente, repetida ou fora do formato → None.

    Toda linha (qualquer quebra: LF, CRLF, CR isolado) que cite a chave seguida de `:`
    conta como declaração: em qualquer caixa, com ou sem acento, em largura total, com
    qualquer separador entre as palavras e qualquer recuo ou marcação (`-`, `**`). Só vale
    se houver exatamente uma e ela for a linha simples `<key>: valor`.
    """
    words = _fold(key).split()
    mention = re.compile(r"[\W_]+".join(map(re.escape, words)) + r"[\W_]*:")
    lines = [_visible(line).strip() for line in text.splitlines()]
    found = [line for line in lines if mention.search(_fold(line))]
    if len(found) != 1:
        return None
    name, _, value = found[0].partition(":")
    return value.strip() if name.strip() == key else None


def parse_levels(text: str) -> Levels:
    """Lê, sem ambiguidade, `Nível atual` (0-3, FR6), `Dono delegado` e `Checks obrigatórios`."""
    level, delegated = _single(text, "Nível atual"), _single(text, "Dono delegado")
    checks = _single(text, "Checks obrigatórios")
    if level not in LEVELS:
        return Levels(0, False, {}, "'Nível atual' ausente, repetido ou fora de 0-3")
    if delegated not in ("sim", "não"):
        return Levels(int(level), False, {}, "'Dono delegado' ausente, repetido ou inválido")
    if checks is None:
        return Levels(
            int(level), False, {}, "'Checks obrigatórios' ausente, repetido ou fora do formato"
        )
    required: dict[str, tuple[str, ...]] = {}
    for part in checks.split(";"):
        gate, sep, names = part.partition("=")
        gate = gate.strip()
        values = tuple(name.strip() for name in names.split(","))
        if not sep or gate not in GATES or gate in required or not all(values):
            return Levels(int(level), False, {}, "'Checks obrigatórios' malformado")
        required[gate] = values
    return Levels(int(level), delegated == "sim", required)


def evaluate(
    levels: Levels,
    sha: str,
    labels: list[str],
    checks: list[tuple[str, bool]],
    review: GateResult,
) -> GateResult:
    """Decide se o merge delegado pode acontecer no commit `sha`.

    Os motivos são textos fixos: nunca repetem valor recebido (SHA, nome de check, trecho
    da política ou motivo do G3), para que a CLI possa imprimi-los sem vazar dados.
    """
    if not _SHA.fullmatch(sha):
        return GateResult(False, "SHA inválido")
    if levels.error:
        return GateResult(False, f"política inválida: {levels.error}")
    if not levels.delegated:
        return GateResult(False, "política vigente sem 'Dono delegado: sim'")
    if levels.level == 2 and "level-2" not in labels:
        return GateResult(False, "nível 2 exige o label level-2")
    if not review.ok:
        return GateResult(False, "G3: sem review cruzado aprovado no commit atual")
    for gate in GATES:
        names = levels.required.get(gate, ())
        if not names or any(_PLACEHOLDER.search(name) for name in names):
            return GateResult(False, f"'Checks obrigatórios' sem {gate} configurado")
        if LOCAL in names:
            return GateResult(False, f"{gate}: 'check local' ainda não é suportado (F-T16)")
        for name in names:
            results = [ok for check_name, ok in checks if check_name == name]
            if not results or not all(results):
                return GateResult(False, f"{gate}: check obrigatório ausente ou não aprovado")
    return GateResult(True, "merge liberado")
