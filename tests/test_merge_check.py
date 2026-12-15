import pytest

from fabrica_tools.merge_check import evaluate, parse_levels
from fabrica_tools.review_gate import GateResult

SHA = "a" * 40
OK = GateResult(True, "ok")
LEVELS = (
    "Nível atual: 1\n\nDono delegado: sim\n\n"
    "Checks obrigatórios: G1=unit tests; G2=test.1; G3=review; G4=size\n"
)
CHECKS = [("unit tests", True), ("test.1", True), ("review", True), ("size", True)]


def decide(**kw: object) -> GateResult:
    args: dict[str, object] = {
        "levels": parse_levels(LEVELS),
        "sha": SHA,
        "labels": [],
        "checks": CHECKS,
        "review": OK,
    }
    args.update(kw)
    return evaluate(**args)  # type: ignore[arg-type]


def test_libera_e_nivel_2_com_label() -> None:
    assert decide().ok
    nivel2 = parse_levels(LEVELS.replace("Nível atual: 1", "Nível atual: 2"))
    assert decide(levels=nivel2, labels=["level-2"]).ok
    assert parse_levels(LEVELS).required["G1"] == ("unit tests",)
    nivel3 = parse_levels(LEVELS.replace("Nível atual: 1", "Nível atual: 3"))
    assert decide(levels=nivel3).ok


@pytest.mark.parametrize(
    ("levels", "motivo"),
    [
        (LEVELS.replace("sim", "não"), "Dono delegado: sim"),
        (
            LEVELS.replace("Dono delegado: sim", "Dono delegado: sim\nDono delegado: não"),
            "repetido",
        ),
        (LEVELS.replace("Dono delegado: sim", ""), "Dono delegado"),
        (LEVELS.replace("Dono delegado: sim", "Dono delegado: talvez"), "Dono delegado"),
        (LEVELS.replace("Nível atual: 1\n", ""), "Nível atual"),
        (LEVELS.replace("Nível atual: 1", "Nível atual: 1\nNível atual: 2"), "Nível atual"),
        (LEVELS.replace("Nível atual: 1", "Nível atual: 2"), "level-2"),
        (LEVELS.replace("G4=size", "G4=<nome>"), "G4"),
        (LEVELS.replace("; G4=size", ""), "G4"),
        (LEVELS.replace("G1=unit tests", "G1=check local"), "F-T16"),
        (LEVELS.replace("Nível atual: 1", "Nível atual: 99"), "Nível atual"),
        (LEVELS.replace("G1=unit tests;", "G1=check local; G1=unit tests;"), "malformado"),
        (LEVELS.replace("G1=unit tests;", "G1=unit tests; lixo;"), "malformado"),
        (LEVELS.replace("G1=unit tests;", "G1=unit tests; G9=x;"), "malformado"),
        (LEVELS.replace("G1=unit tests;", "G1=;"), "malformado"),
        (LEVELS.replace("G1=unit tests;", "G1=,unit tests;"), "malformado"),
        (LEVELS.replace("G1=unit tests;", "G1=unit tests,;"), "malformado"),
        (LEVELS.replace("G1=unit tests;", "G1=unit tests,,test.1;"), "malformado"),
        (LEVELS.replace("G1=unit tests", "g1=unit tests"), "malformado"),
        (
            LEVELS.replace("Dono delegado: sim\n", "Dono delegado: sim\n  Dono delegado: não\n"),
            "Dono",
        ),
        (
            LEVELS.replace("Dono delegado: sim\n", "Dono delegado: sim\n\tDono delegado: sim\n"),
            "Dono",
        ),
        (
            LEVELS.replace("Dono delegado: sim\n", "Dono delegado: sim\ndono delegado: não\n"),
            "Dono",
        ),
        (
            LEVELS.replace("Dono delegado: sim\n", "Dono delegado: sim\nDono delegado : não\n"),
            "Dono",
        ),
        (LEVELS.replace("Nível atual: 1\n", "Nível atual: 1\n  nível atual: 3\n"), "Nível"),
    ],
)
def test_politica_bloqueia(levels: str, motivo: str) -> None:
    result = decide(levels=parse_levels(levels))
    assert not result.ok
    assert motivo in result.reason


@pytest.mark.parametrize(
    ("kw", "motivo"),
    [
        ({"sha": "null"}, "SHA inválido"),
        ({"review": GateResult(False, "pede mudanças")}, "G3"),
        ({"checks": [*CHECKS[:1], ("testX1", True), *CHECKS[2:]]}, "test.1"),
        ({"checks": [*CHECKS[:3], ("size", False)]}, "size"),
        ({"checks": [*CHECKS, ("size", False)]}, "size"),
    ],
)
def test_estado_bloqueia(kw: dict[str, object], motivo: str) -> None:
    result = decide(**kw)
    assert not result.ok
    assert motivo in result.reason


def test_nivel_inexistente_bloqueia_mesmo_com_label() -> None:
    levels = parse_levels(LEVELS.replace("Nível atual: 1", "Nível atual: 99"))
    assert not decide(levels=levels, labels=["level-2"]).ok
