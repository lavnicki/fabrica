import argparse
import json
import subprocess

import pytest

from fabrica_tools import merge_check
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


def _runner(sha: str, levels: str = LEVELS, runs: list[list[dict[str, str]]] | None = None):  # type: ignore[no-untyped-def]
    pages = runs or [
        [{"name": n, "status": "completed", "conclusion": "success"} for n, _ in CHECKS]
    ]
    calls: list[list[str]] = []

    def runner(args: list[str]) -> str:
        calls.append(args)
        if args[:2] == ["pr", "view"]:
            return json.dumps({"headRefOid": sha, "labels": []})
        if args[-1].endswith("levels.md"):
            return levels
        if "/check-runs" in args[-1]:
            todas = "--paginate" in args and "--slurp" in args
            return json.dumps([{"check_runs": page} for page in (pages if todas else pages[:1])])
        if args[-1].endswith("/reviews"):
            body = "REVIEW: APPROVED\nReviewer: codex/gpt-6\nCycle: 1"
            item = {"user": {"login": "r"}, "submitted_at": "2026-12-15T10:00:00Z"}
            return json.dumps([[{**item, "body": body, "commit_id": sha}]])
        return json.dumps({"body": "Builder: claude/opus", "head": {"sha": sha}})

    runner.calls = calls  # type: ignore[attr-defined]
    return runner


def _args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    merge_check.configure_parser(parser)
    return parser.parse_args(["--repo", "o/r", "--pr", "1"])


def test_run_imprime_so_o_sha(capsys: pytest.CaptureFixture[str]) -> None:
    runner = _runner(SHA)
    assert merge_check.run(_args(), runner) == 0
    assert capsys.readouterr().out == f"{SHA}\n"
    assert any("filter=all" in call[-1] for call in runner.calls)


def test_reexecucao_verde_nao_esconde_falha_nem_pendente() -> None:
    ok = [{"name": n, "status": "completed", "conclusion": "success"} for n, _ in CHECKS]
    falha = [{"name": "size", "status": "completed", "conclusion": "failure"}]
    pendente = [{"name": "review", "status": "in_progress", "conclusion": ""}]
    assert merge_check.run(_args(), _runner(SHA, runs=[ok, falha])) == 1
    assert merge_check.run(_args(), _runner(SHA, runs=[ok, pendente])) == 1


def test_delegacao_revogada_na_branch_padrao_bloqueia() -> None:
    assert merge_check.run(_args(), _runner(SHA, LEVELS.replace("sim", "não"))) == 1


def test_falha_ao_ler_a_politica_da_2() -> None:
    base = _runner(SHA)

    def runner(args: list[str]) -> str:
        if args[-1].endswith("levels.md"):
            raise subprocess.CalledProcessError(1, "gh")
        return base(args)

    assert merge_check.run(_args(), runner) == 2


def test_nivel_inexistente_bloqueia_mesmo_com_label() -> None:
    levels = parse_levels(LEVELS.replace("Nível atual: 1", "Nível atual: 99"))
    assert not decide(levels=levels, labels=["level-2"]).ok


@pytest.mark.parametrize("quando", ["antes", "durante"])
def test_head_mudou_na_leitura_dos_reviews_bloqueia(
    quando: str, capsys: pytest.CaptureFixture[str]
) -> None:
    base, novo = _runner(SHA), "b" * 40
    leu_reviews = False

    def runner(args: list[str]) -> str:
        nonlocal leu_reviews
        if args[-1].endswith("/reviews"):
            leu_reviews = True
        mudou = quando == "antes" or leu_reviews
        if args[-1].endswith("/pulls/1") and mudou:
            return json.dumps({"body": "Builder: claude/opus", "head": {"sha": novo}})
        return base(args)

    assert merge_check.run(_args(), runner) == 1
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("trecho", ["G1=,unit tests;", "G1=unit tests,;", "G1=unit tests,,test.1;"])
def test_nome_vazio_na_lista_bloqueia_sem_sha(
    trecho: str, capsys: pytest.CaptureFixture[str]
) -> None:
    levels = LEVELS.replace("G1=unit tests;", trecho)
    assert merge_check.run(_args(), _runner(SHA, levels)) == 1
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("pagina", [{}, {"check_runs": None}, {"check_runs": {}}, []])
def test_pagina_de_checks_invalida_da_2(pagina: object, capsys: pytest.CaptureFixture[str]) -> None:
    base = _runner(SHA)
    ok = [{"name": n, "status": "completed", "conclusion": "success"} for n, _ in CHECKS]

    def runner(args: list[str]) -> str:
        if "/check-runs" in args[-1]:
            return json.dumps([{"check_runs": ok}, pagina])
        return base(args)

    assert merge_check.run(_args(), runner) == 2
    assert capsys.readouterr().out == ""


_APROVADO = "REVIEW: APPROVED\nReviewer: codex/gpt-6\nCycle: 1"
_REVIEW = {"user": {"login": "r"}, "submitted_at": "2026-12-15T10:00:00Z", "body": _APROVADO}


@pytest.mark.parametrize(
    "review",
    [
        {**_REVIEW, "user": None},
        {**_REVIEW, "user": {"login": None}},
        {**_REVIEW, "user": {"login": "  "}},
        {**_REVIEW, "user": {}},
        {**_REVIEW, "submitted_at": 123},
        {**_REVIEW, "submitted_at": "ontem"},
        {**_REVIEW, "body": 7},
        {**_REVIEW, "commit_id": 5},
    ],
)
def test_review_invalido_da_2(
    review: dict[str, object], capsys: pytest.CaptureFixture[str]
) -> None:
    base = _runner(SHA)

    def runner(args: list[str]) -> str:
        if args[-1].endswith("/reviews"):
            return json.dumps([[{"commit_id": SHA, **review}]])
        return base(args)

    assert merge_check.run(_args(), runner) == 2
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "extra",
    ["  Dono delegado: não", "\tDono delegado: sim", "dono delegado: não", "Dono delegado : não"],
)
def test_declaracao_repetida_com_recuo_ou_caixa_bloqueia(
    extra: str, capsys: pytest.CaptureFixture[str]
) -> None:
    levels = LEVELS.replace("Dono delegado: sim\n", f"Dono delegado: sim\n{extra}\n")
    assert merge_check.run(_args(), _runner(SHA, levels)) == 1
    assert capsys.readouterr().out == ""


def test_chave_de_gate_minuscula_bloqueia(capsys: pytest.CaptureFixture[str]) -> None:
    levels = LEVELS.replace("G1=unit tests", "g1=unit tests")
    assert merge_check.run(_args(), _runner(SHA, levels)) == 1
    assert capsys.readouterr().out == ""
