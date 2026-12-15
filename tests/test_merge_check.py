import argparse
import json
from pathlib import Path

import pytest

from fabrica_tools import merge_check
from fabrica_tools.merge_check import LocalCheck, evaluate, parse_levels
from fabrica_tools.review_gate import GateResult

SHA = "a" * 40
OK = GateResult(True, "ok")
LEVELS = (
    "Nível atual: 1\n\nDono delegado: sim\n\n"
    "Checks obrigatórios: G1=check local; G2=unit tests, test.1; G3=review; G4=size\n"
)
CHECKS = [("unit tests", True), ("test.1", True), ("review", True), ("size", True)]
LOCAL = LocalCheck(SHA, True, 0)


def check(**kw: object) -> GateResult:
    args: dict[str, object] = {
        "levels": parse_levels(LEVELS),
        "sha": SHA,
        "labels": [],
        "checks": CHECKS,
        "review": OK,
        "local": LOCAL,
    }
    args.update(kw)
    return evaluate(**args)  # type: ignore[arg-type]


def test_parse_levels_mantem_nomes_com_espaco() -> None:
    levels = parse_levels(LEVELS)
    assert levels.level == 1
    assert levels.delegated
    assert levels.required["G2"] == ("unit tests", "test.1")


def test_tudo_certo_libera() -> None:
    assert check().ok


@pytest.mark.parametrize(
    ("kw", "motivo"),
    [
        ({"sha": "null"}, "SHA inválido"),
        ({"levels": parse_levels(LEVELS.replace("sim", "não"))}, "Dono delegado"),
        ({"levels": parse_levels(LEVELS.replace("Nível atual: 1", "Nível atual: 2"))}, "level-2"),
        ({"review": GateResult(False, "pede mudanças")}, "G3"),
        ({"checks": [c for c in CHECKS if c[0] != "test.1"] + [("testX1", True)]}, "test.1"),
        ({"checks": [*CHECKS[:3], ("size", False)]}, "size"),
        ({"checks": [*CHECKS, ("size", False)]}, "size"),
        ({"local": None}, "check local"),
        ({"local": LocalCheck("b" * 40, True, 0)}, "check local"),
        ({"local": LocalCheck(SHA, False, 0)}, "check local"),
        ({"local": LocalCheck(SHA, True, 1)}, "check local"),
        ({"levels": parse_levels(LEVELS.replace("G4=size", "G4=<nome>"))}, "G4"),
        ({"levels": parse_levels(LEVELS.replace("; G4=size", ""))}, "G4"),
    ],
)
def test_bloqueia(kw: dict[str, object], motivo: str) -> None:
    result = check(**kw)
    assert not result.ok
    assert motivo in result.reason


def test_nivel_2_com_label_libera() -> None:
    levels = parse_levels(LEVELS.replace("Nível atual: 1", "Nível atual: 2"))
    assert check(levels=levels, labels=["level-2"]).ok


def _runner(sha: str, conclusion: str = "success") -> merge_check.GhRunner:
    def runner(args: list[str]) -> str:
        if args[:2] == ["pr", "view"]:
            return json.dumps({"headRefOid": sha, "labels": [{"name": "x"}]})
        if "check-runs" in args[-1]:
            runs = [
                {"name": n, "status": "completed", "conclusion": conclusion}
                for n in ("unit tests", "test.1", "review", "size")
            ]
            return json.dumps([{"check_runs": runs}])
        if args[-1].endswith("/reviews"):
            body = "REVIEW: APPROVED\nReviewer: codex/gpt-6\nCycle: 1"
            item = {"user": {"login": "r"}, "submitted_at": "2026-12-15T10:00:00Z"}
            return json.dumps([[{**item, "body": body, "commit_id": sha}]])
        return json.dumps({"body": "Builder: claude/opus", "head": {"sha": sha}})

    return runner


def _args(tmp_path: Path) -> argparse.Namespace:
    levels = tmp_path / "levels.md"
    levels.write_text(LEVELS.replace("G1=check local", "G1=size"), encoding="utf-8")
    parser = argparse.ArgumentParser()
    merge_check.configure_parser(parser)
    return parser.parse_args(["--repo", "o/r", "--pr", "1", "--levels", str(levels)])


def test_run_imprime_sha(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert merge_check.run(_args(tmp_path), _runner(SHA)) == 0
    assert capsys.readouterr().out.strip() == SHA


def test_run_bloqueia_check_pendente(tmp_path: Path) -> None:
    assert merge_check.run(_args(tmp_path), _runner(SHA, conclusion="")) == 1


def test_run_falha_de_leitura(tmp_path: Path) -> None:
    args = _args(tmp_path)
    args.levels = tmp_path / "nao-existe.md"
    assert merge_check.run(args, _runner(SHA)) == 2
