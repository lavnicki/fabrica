import pytest

from fabrica_tools.merge_check import evaluate, parse_policy
from fabrica_tools.review_gate import GateResult

SHA = "a" * 40
OK = GateResult(True, "ok")
POLICY = """level = 1
delegated_owner = true

[checks]
G1 = ["unit tests"]
G2 = ["test.1"]
G3 = ["review"]
G4 = ["size"]
"""
CHECKS = [("unit tests", True), ("test.1", True), ("review", True), ("size", True)]
MARCA = "MARCADOR-FICTICIO-9"


def decide(text: str = POLICY, **kw: object) -> GateResult:
    args: dict[str, object] = {
        "policy": parse_policy(text),
        "sha": SHA,
        "labels": [],
        "checks": CHECKS,
        "review": OK,
    }
    args.update(kw)
    return evaluate(**args)  # type: ignore[arg-type]


def test_libera() -> None:
    assert decide().ok
    assert decide(POLICY.replace("level = 1", "level = 2"), labels=["level-2"]).ok
    assert decide(POLICY.replace("level = 1", "level = 3")).ok
    menor = POLICY.replace('G1 = ["unit tests"]', 'G1 = ["Python < 3.13"]')
    assert decide(menor, checks=[*CHECKS, ("Python < 3.13", True)]).ok
    assert parse_policy(POLICY).required["G1"] == ("unit tests",)


@pytest.mark.parametrize(
    ("text", "motivo"),
    [
        (POLICY.replace("true", "false"), "delegated_owner = true"),
        (POLICY.replace("[checks]", "delegated_owner = false\n[checks]"), "TOML"),
        (POLICY + "delegated_owner = false\n", "exatamente G1"),
        (POLICY.replace("level = 1\n", "level = 1\nlevel = 1\n"), "TOML"),
        (POLICY.replace("delegated_owner = true", 'delegated_owner = "sim"'), "delegated_owner"),
        (POLICY.replace("delegated_owner = true", "delegated_owner = 1"), "delegated_owner"),
        (POLICY.replace("delegated_owner = true\n", ""), "exatamente"),
        (POLICY.replace("level = 1\n", ""), "exatamente"),
        (POLICY.replace("level = 1\n", "level = 1\nextra = 1\n"), "exatamente"),
        (POLICY.replace("level = 1", "level = 99"), "level"),
        (POLICY.replace("level = 1", "level = true"), "level"),
        (POLICY.replace("level = 1", 'level = "1"'), "level"),
        (POLICY.replace("level = 1", "level = 2"), "level-2"),
        (POLICY.replace('G4 = ["size"]\n', ""), "exatamente G1"),
        (POLICY.replace('G4 = ["size"]', 'G4 = ["size"]\ng1 = ["x"]'), "exatamente G1"),
        (POLICY.replace('G4 = ["size"]', 'G4 = ["size"]\nG4 = ["y"]'), "TOML"),
        (POLICY.replace('G4 = ["size"]', 'G4 = ["<nome>"]'), "G4"),
        (POLICY.replace('G4 = ["size"]', "G4 = []"), "G4"),
        (POLICY.replace('G4 = ["size"]', 'G4 = "size"'), "G4"),
        (POLICY.replace('G4 = ["size"]', 'G4 = ["size", ""]'), "G4"),
        (POLICY.replace('G4 = ["size"]', 'G4 = [" size"]'), "G4"),
        (POLICY.replace('G4 = ["size"]', 'G4 = ["size", 1]'), "G4"),
        (POLICY.replace('G1 = ["unit tests"]', 'G1 = ["check local"]'), "F-T16"),
        (POLICY.split("[checks]")[0] + "checks = 1\n", "'[checks]' precisa"),
        (POLICY.replace("level = 1", "level = " + "9" * 5000), "TOML"),
        (POLICY.replace('G4 = ["size"]', "G4 = " + "[" * 600 + "]" * 600), "TOML"),
        ("Dono delegado: sim\n", "TOML"),
        ("﻿" + POLICY, "TOML"),
        ("", "exatamente"),
    ],
)
def test_politica_bloqueia(text: str, motivo: str) -> None:
    # Com execuções aprovadas chamadas `<nome>` e ` size`: o bloqueio vem da política.
    result = decide(text, checks=[*CHECKS, ("<nome>", True), (" size", True)])
    assert not result.ok
    assert motivo in result.reason


@pytest.mark.parametrize(
    ("kw", "motivo"),
    [
        ({"sha": "null"}, "SHA inválido"),
        ({"review": GateResult(False, "pede mudanças")}, "G3"),
        ({"checks": [*CHECKS[:1], ("testX1", True), *CHECKS[2:]]}, "G2"),
        ({"checks": [*CHECKS[:3], ("size", False)]}, "G4"),
        ({"checks": [*CHECKS, ("size", False)]}, "G4"),
    ],
)
def test_estado_bloqueia(kw: dict[str, object], motivo: str) -> None:
    result = decide(**kw)
    assert not result.ok
    assert motivo in result.reason


def test_motivos_nao_repetem_valores_recebidos() -> None:
    casos = [
        decide(sha=MARCA),
        decide(review=GateResult(False, MARCA)),
        decide(POLICY.replace('G1 = ["unit tests"]', f'G1 = ["{MARCA}"]')),
        decide(POLICY.replace("level = 1", f'level = "{MARCA}"')),
        decide(POLICY + f"{MARCA} = 1\n"),
        decide(f"{MARCA}\n"),
    ]
    for result in casos:
        assert not result.ok
        assert MARCA not in result.reason
