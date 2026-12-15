import argparse
import json
import subprocess
import sys

import pytest

from fabrica_tools import merge_check

SHA = "a" * 40
LEVELS = """level = 1
delegated_owner = true

[checks]
G1 = ["unit tests"]
G2 = ["test.1"]
G3 = ["review"]
G4 = ["size"]
"""
NAMES = ["unit tests", "test.1", "review", "size"]
OK = [{"name": n, "status": "completed", "conclusion": "success"} for n in NAMES]
APROVADO = "REVIEW: APPROVED\nReviewer: codex/gpt-6\nCycle: 1"
PEDE = "REVIEW: CHANGES_REQUESTED\nReviewer: codex/gpt-6\nCycle: 1"
REVIEW = {"user": {"login": "r"}, "submitted_at": "2026-12-15T10:00:00Z", "body": APROVADO}
REVIEW["commit_id"] = SHA
PULL = {"body": "Builder: claude/opus", "head": {"sha": SHA}}
MARCA = "MARCADOR-FICTICIO-7"
POLICY_CALL = [
    "api",
    "-H",
    "Accept: application/vnd.github.raw",
    "repos/o/r/contents/.fabrica/policy.toml",
]


def _runner(**over: object):  # type: ignore[no-untyped-def]
    """Simulador do `gh`; páginas seguintes só com `--paginate --slurp`."""
    state: dict[str, object] = {
        "view": {"headRefOid": SHA, "labels": []},
        "levels": LEVELS,
        "runs": [{"check_runs": OK}],
        "reviews": [[REVIEW]],
        "pull": PULL,
    }
    state.update(over)
    calls: list[list[str]] = []

    def runner(args: list[str]) -> str:
        calls.append(args)
        todas = "--paginate" in args and "--slurp" in args
        if args[:2] == ["pr", "view"]:
            return json.dumps(state["view"])
        if args == POLICY_CALL:
            if isinstance(state["levels"], Exception):
                raise state["levels"]
            return str(state["levels"])
        for key, mark in (("runs", "/check-runs"), ("reviews", "/reviews")):
            if mark in args[-1]:
                pages = state[key]
                if isinstance(pages, str):  # resposta bruta, como o `gh` devolveria
                    return pages
                return json.dumps(pages if todas else pages[:1])  # type: ignore[index]
        pull = state["pull"]
        return json.dumps(pull(calls) if callable(pull) else pull)

    runner.calls = calls  # type: ignore[attr-defined]
    return runner


def _args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    merge_check.configure_parser(parser)
    return parser.parse_args(["--repo", "o/r", "--pr", "1"])


def _run(capsys: pytest.CaptureFixture[str], **over: object) -> tuple[int, str, str]:
    code = merge_check.run(_args(), _runner(**over))
    saida = capsys.readouterr()
    return code, saida.out, saida.err


def test_run_imprime_so_o_sha(capsys: pytest.CaptureFixture[str]) -> None:
    runner = _runner()
    assert merge_check.run(_args(), runner) == 0
    assert capsys.readouterr().out == f"{SHA}\n"
    assert any("filter=all" in call[-1] for call in runner.calls)
    assert POLICY_CALL in runner.calls  # branch padrão: caminho exato, sem `ref`
    pendente = {"user": None, "body": None, "state": "PENDING"}
    assert _run(capsys, reviews=[[REVIEW, pendente]])[:2] == (0, f"{SHA}\n")
    alto = {"head": {"sha": SHA.upper()}}
    assert _run(
        capsys, view={**alto, "labels": [], "headRefOid": SHA.upper()}, pull={**PULL, **alto}
    )[:2] == (0, f"{SHA}\n")


@pytest.mark.parametrize(
    "over",
    [
        {"runs": [{"check_runs": OK}, {"check_runs": [{**OK[3], "conclusion": "failure"}]}]},
        {"runs": [{"check_runs": OK}, {"check_runs": [{**OK[2], "status": "in_progress"}]}]},
        {"levels": LEVELS.replace("true", "false")},
        {"pull": lambda calls: {**PULL, "head": {"sha": "b" * 40}}},
        {"pull": lambda calls: PULL if len(calls) < 6 else {**PULL, "head": {"sha": "b" * 40}}},
        {"view": {"headRefOid": MARCA, "labels": []}},
        {"levels": LEVELS.replace('G1 = ["unit tests"]', f'G1 = ["{MARCA}"]')},
        {"levels": LEVELS + f"{MARCA}\n"},
    ],
)
def test_bloqueia_sem_sha_e_sem_valores_recebidos(
    over: dict[str, object], capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, err = _run(capsys, **over)
    assert (code, out) == (1, "")
    assert MARCA not in err


def _review(**kw: object) -> list[list[object]]:
    return [[REVIEW, {**REVIEW, **kw}]]


@pytest.mark.parametrize(
    ("over", "campo"),
    [
        ({"levels": subprocess.CalledProcessError(1, "gh")}, "política"),
        ({"runs": [{"check_runs": OK}, {}]}, "check_runs"),
        ({"runs": [{"check_runs": OK}, {"check_runs": None}]}, "check_runs"),
        ({"runs": [{"check_runs": OK}, []]}, "check_runs"),
        ({"runs": [{"check_runs": [{**OK[0], "name": None}]}]}, "name"),
        ({"view": {"headRefOid": SHA, "labels": [{}]}}, "labels"),
        ({"view": {"headRefOid": SHA, "labels": [{"name": 1}]}}, "labels"),
        ({"view": {"headRefOid": SHA}}, "labels"),
        ({"view": {"headRefOid": None, "labels": []}}, "headRefOid"),
        ({"pull": {"body": "Builder: claude/opus"}}, "head.sha"),
        ({"pull": {**PULL, "head": {}}}, "head.sha"),
        ({"pull": {**PULL, "head": {"sha": "abc1234"}}}, "head.sha"),
        ({"pull": {**PULL, "head": {"sha": "z" * 40}}}, "head.sha"),
        ({"reviews": "[" * 5000 + "]" * 5000}, "reviews"),
        ({"pull": {**PULL, "body": 3}}, "body"),
        ({"pull": {"head": {"sha": SHA}}}, "body"),
        ({"pull": lambda calls: PULL if len(calls) < 6 else {"head": {"sha": SHA}}}, "body"),
        ({"reviews": [[REVIEW], {}]}, "página"),
        ({"reviews": [[REVIEW, None]]}, "objeto"),
        ({"reviews": _review(user=None)}, "user.login"),
        ({"reviews": _review(user={"login": None})}, "user.login"),
        ({"reviews": _review(user={"login": "  "})}, "user.login"),
        ({"reviews": _review(user={})}, "user.login"),
        ({"reviews": _review(submitted_at=123)}, "submitted_at"),
        ({"reviews": _review(submitted_at=MARCA)}, "submitted_at"),
        ({"reviews": _review(submitted_at="2026-12-15T10:00:00+00:90")}, "submitted_at"),
        ({"reviews": _review(submitted_at="2026-12-15T10:00:00+24:00")}, "submitted_at"),
        ({"reviews": _review(submitted_at="2026-12-15T10:00:00")}, "submitted_at"),
        ({"reviews": _review(body=7)}, "body"),
        ({"reviews": _review(body=None)}, "body"),
        ({"reviews": _review(body="", user=None)}, "user.login"),
        ({"reviews": _review(commit_id=5)}, "commit_id"),
        ({"reviews": _review(commit_id="abc1234")}, "commit_id"),
        ({"reviews": _review(commit_id="z" * 40)}, "commit_id"),
        ({"reviews": [[REVIEW], [{**REVIEW, "body": PEDE, "commit_id": None}]]}, "commit_id"),
        (
            {"reviews": [[REVIEW], [{k: v for k, v in REVIEW.items() if k != "commit_id"}]]},
            "commit_id",
        ),
    ],
)
def test_falha_de_leitura_da_2_e_nomeia_so_o_campo(
    over: dict[str, object], campo: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, err = _run(capsys, **over)
    assert (code, out) == (2, "")
    assert campo in err
    assert MARCA not in err
    assert "Error" not in err


def _pede(commit: str) -> list[list[object]]:
    return [
        [REVIEW],
        [{**REVIEW, "body": PEDE, "submitted_at": "2026-12-15T11:00:00Z", "commit_id": commit}],
    ]


REVISOR = {**PULL, "body": "Builder: codex/gpt-6"}


@pytest.mark.parametrize(
    "over",
    [
        {"reviews": _pede(SHA)},
        {"reviews": _pede(SHA.upper())},
        {"pull": lambda calls: PULL if len(calls) < 6 else REVISOR},
    ],
)
def test_revogacao_ou_builder_trocado_bloqueia_pelo_g3(
    over: dict[str, object], capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, err = _run(capsys, **over)
    assert (code, out) == (1, "")
    assert "G3: sem review cruzado aprovado no commit atual" in err


def test_utf8_invalido_do_gh_da_2_so_com_a_mensagem_fixa(
    monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    script = "import sys; sys.stdout.buffer.write(b'MARCA\\xff')"
    monkeypatch.setattr(merge_check, "GH", (sys.executable, "-c", script))
    assert merge_check.run(_args()) == 2
    assert capfd.readouterr() == ("", "merge-check: falha ao ler política\n")
