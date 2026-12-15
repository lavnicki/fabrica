import argparse
import json
import subprocess

import pytest

from fabrica_tools import merge_check

SHA = "a" * 40
LEVELS = (
    "Nível atual: 1\n\nDono delegado: sim\n\n"
    "Checks obrigatórios: G1=unit tests; G2=test.1; G3=review; G4=size\n"
)
CHECKS = [("unit tests", True), ("test.1", True), ("review", True), ("size", True)]
APROVADO = "REVIEW: APPROVED\nReviewer: codex/gpt-6\nCycle: 1"
PEDE = "REVIEW: CHANGES_REQUESTED\nReviewer: codex/gpt-6\nCycle: 1"
REVIEW = {
    "user": {"login": "r"},
    "submitted_at": "2026-12-15T10:00:00Z",
    "body": APROVADO,
    "commit_id": SHA,
}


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
            return json.dumps([[{**REVIEW, "commit_id": sha}]])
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


def _com_reviews(pages: list[list[dict[str, object]]]):  # type: ignore[no-untyped-def]
    """Simulador cujos reviews só trazem as páginas seguintes com `--paginate --slurp`."""
    base = _runner(SHA)

    def runner(args: list[str]) -> str:
        if args[-1].endswith("/reviews"):
            todas = "--paginate" in args and "--slurp" in args
            return json.dumps(pages if todas else pages[:1])
        return base(args)

    return runner


@pytest.mark.parametrize(
    "review",
    [
        {**REVIEW, "user": None},
        {**REVIEW, "user": {"login": None}},
        {**REVIEW, "user": {"login": "  "}},
        {**REVIEW, "user": {}},
        {**REVIEW, "submitted_at": 123},
        {**REVIEW, "submitted_at": "ontem"},
        {**REVIEW, "submitted_at": "2026-12-15T10:00:00+00:90"},
        {**REVIEW, "submitted_at": "2026-12-15T10:00:00+24:00"},
        {**REVIEW, "submitted_at": "2026-12-15T10:00:00"},
        {**REVIEW, "body": 7},
        {**REVIEW, "body": None},
        {**REVIEW, "body": "", "user": None},
        {**REVIEW, "commit_id": 5},
        {**REVIEW, "commit_id": None},
        {k: v for k, v in REVIEW.items() if k != "commit_id"},
        {**REVIEW, "commit_id": "abc1234"},
        {**REVIEW, "commit_id": "z" * 40},
        None,
    ],
)
def test_review_invalido_da_2(
    review: dict[str, object], capsys: pytest.CaptureFixture[str]
) -> None:
    assert merge_check.run(_args(), _com_reviews([[REVIEW, review]])) == 2
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("commit", [None, "ausente"])
def test_pedido_de_mudancas_sem_commit_na_segunda_pagina_da_2(
    commit: str | None, capsys: pytest.CaptureFixture[str]
) -> None:
    pede = {**REVIEW, "body": PEDE, "submitted_at": "2026-12-15T11:00:00Z", "commit_id": commit}
    if commit == "ausente":
        del pede["commit_id"]
    assert merge_check.run(_args(), _com_reviews([[REVIEW], [pede]])) == 2
    assert capsys.readouterr().out == ""


def test_review_nao_enviado_e_ignorado(capsys: pytest.CaptureFixture[str]) -> None:
    pendente = {"user": None, "body": None, "state": "PENDING"}
    assert merge_check.run(_args(), _com_reviews([[REVIEW, pendente]])) == 0
    assert capsys.readouterr().out == f"{SHA}\n"


def test_stderr_nao_traz_o_valor_recebido(capsys: pytest.CaptureFixture[str]) -> None:
    marcador = "MARCADOR-FICTICIO-123"
    review = {**REVIEW, "submitted_at": marcador}
    assert merge_check.run(_args(), _com_reviews([[review]])) == 2
    saida = capsys.readouterr()
    assert saida.out == ""
    assert "submitted_at" in saida.err
    assert marcador not in saida.err


def test_check_run_sem_nome_textual_da_2(capsys: pytest.CaptureFixture[str]) -> None:
    ok = [{"name": n, "status": "completed", "conclusion": "success"} for n, _ in CHECKS]
    sem_nome = [{"name": None, "status": "completed", "conclusion": "success"}]
    assert merge_check.run(_args(), _runner(SHA, runs=[ok, sem_nome])) == 2
    assert capsys.readouterr().out == ""


def test_pagina_de_reviews_que_nao_e_lista_da_2(capsys: pytest.CaptureFixture[str]) -> None:
    assert merge_check.run(_args(), _com_reviews([[REVIEW], {}])) == 2  # type: ignore[list-item]
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    ("pr_view", "pull", "campo"),
    [
        ({"headRefOid": SHA, "labels": [{}]}, None, "labels"),
        ({"headRefOid": SHA, "labels": [{"name": 1}]}, None, "labels"),
        ({"headRefOid": SHA}, None, "labels"),
        ({"headRefOid": None, "labels": []}, None, "headRefOid"),
        (None, {"body": "Builder: claude/opus"}, "head.sha"),
        (None, {"body": "Builder: claude/opus", "head": {}}, "head.sha"),
        (None, {"body": 3, "head": {"sha": SHA}}, "body"),
    ],
)
def test_campo_do_pr_invalido_da_2_e_nomeia_o_campo(
    pr_view: object, pull: object, campo: str, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _runner(SHA)

    def runner(args: list[str]) -> str:
        if pr_view is not None and args[:2] == ["pr", "view"]:
            return json.dumps(pr_view)
        if pull is not None and args[-1].endswith("/pulls/1"):
            return json.dumps(pull)
        return base(args)

    assert merge_check.run(_args(), runner) == 2
    saida = capsys.readouterr()
    assert saida.out == ""
    assert campo in saida.err
    assert "Error" not in saida.err


def test_bloqueio_nao_imprime_valores_recebidos(capsys: pytest.CaptureFixture[str]) -> None:
    marca = "MARCADOR-FICTICIO-7"
    base = _runner(SHA)

    def sha_marcado(args: list[str]) -> str:
        if args[:2] == ["pr", "view"]:
            return json.dumps({"headRefOid": marca, "labels": []})
        return base(args)

    assert merge_check.run(_args(), sha_marcado) == 1
    politica = LEVELS.replace("G1=unit tests;", f"G1=unit tests; {marca};")
    assert merge_check.run(_args(), _runner(SHA, politica)) == 1
    saida = capsys.readouterr()
    assert saida.out == ""
    assert marca not in saida.err
