import argparse
import json
import subprocess
from pathlib import Path

import pytest

from fabrica_tools import merge_check
from fabrica_tools.merge_check import (
    LocalCheck,
    evaluate_local,
    evaluate_remote,
    parse_levels,
    run_local_check,
)
from fabrica_tools.review_gate import GateResult

SHA = "a" * 40
OK = GateResult(True, "ok")
LEVELS = (
    "Nível atual: 1\n\nDono delegado: sim\n\n"
    "Checks obrigatórios: G1=check local; G2=unit tests, test.1; G3=review; G4=size\n"
)
CHECKS = [("unit tests", True), ("test.1", True), ("review", True), ("size", True)]


def remote(**kw: object) -> GateResult:
    args: dict[str, object] = {
        "levels": parse_levels(LEVELS),
        "sha": SHA,
        "labels": [],
        "checks": CHECKS,
        "review": OK,
    }
    args.update(kw)
    return evaluate_remote(**args)  # type: ignore[arg-type]


def test_parse_levels_mantem_nomes_com_espaco() -> None:
    levels = parse_levels(LEVELS)
    assert (levels.level, levels.delegated) == (1, True)
    assert levels.required["G2"] == ("unit tests", "test.1")


def test_remoto_libera_e_nivel_2_com_label() -> None:
    assert remote().ok
    nivel2 = parse_levels(LEVELS.replace("Nível atual: 1", "Nível atual: 2"))
    assert remote(levels=nivel2, labels=["level-2"]).ok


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
        ({"levels": parse_levels(LEVELS.replace("G4=size", "G4=<nome>"))}, "G4"),
        ({"levels": parse_levels(LEVELS.replace("; G4=size", ""))}, "G4"),
    ],
)
def test_remoto_bloqueia(kw: dict[str, object], motivo: str) -> None:
    result = remote(**kw)
    assert not result.ok
    assert motivo in result.reason


@pytest.mark.parametrize(
    ("local", "motivo"),
    [
        (LocalCheck("b" * 40, "b" * 40, True, True, 0), "fora do commit"),
        (LocalCheck(SHA, "b" * 40, True, True, 0), "fora do commit"),
        (LocalCheck(SHA, SHA, False, True, 0), "suja"),
        (LocalCheck(SHA, SHA, True, False, 0), "suja"),
        (LocalCheck(SHA, SHA, True, True, 1), "falhou"),
    ],
)
def test_local_bloqueia(local: LocalCheck, motivo: str) -> None:
    result = evaluate_local(local, SHA)
    assert not result.ok
    assert motivo in result.reason


def _repo(tmp_path: Path, script: str) -> tuple[Path, str]:
    """Repositório git com um `scripts/check.py` e o SHA do commit."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "check.py").write_text(script, encoding="utf-8")
    git = ["git", "-C", str(tmp_path), "-c", "user.email=t@t", "-c", "user.name=t"]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "commit", "-qm", "c"], check=True)
    sha = subprocess.run([*git, "rev-parse", "HEAD"], check=True, capture_output=True, text=True)
    return tmp_path, sha.stdout.strip()


def _runner(sha: str, levels: str = LEVELS) -> merge_check.GhRunner:
    def runner(args: list[str]) -> str:
        if args[:2] == ["pr", "view"]:
            return json.dumps({"headRefOid": sha, "labels": []})
        if args[-1].endswith("levels.md"):
            return levels
        if args[-1].endswith("/check-runs"):
            runs = [{"name": n, "status": "completed", "conclusion": "success"} for n, _ in CHECKS]
            return json.dumps([{"check_runs": runs}])
        if args[-1].endswith("/reviews"):
            body = "REVIEW: APPROVED\nReviewer: codex/gpt-6\nCycle: 1"
            item = {"user": {"login": "r"}, "submitted_at": "2026-12-15T10:00:00Z"}
            return json.dumps([[{**item, "body": body, "commit_id": sha}]])
        return json.dumps({"body": "Builder: claude/opus", "head": {"sha": sha}})

    return runner


def _args(worktree: Path) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    merge_check.configure_parser(parser)
    return parser.parse_args(["--repo", "o/r", "--pr", "1", "--worktree", str(worktree)])


def test_stdout_so_tem_o_sha(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    worktree, sha = _repo(tmp_path, "print('saida do check')\n")
    assert merge_check.run(_args(worktree), _runner(sha)) == 0
    out = capsys.readouterr()
    assert out.out == f"{sha}\n"
    assert "saida do check" in out.err


def test_head_trocado_durante_o_check_bloqueia(tmp_path: Path) -> None:
    script = (
        "import subprocess\nsubprocess.run(['git', '-c', 'user.email=t@t', '-c', 'user.name=t',"
        " 'commit', '-q', '--allow-empty', '-m', 'outro'], check=True)\n"
    )
    worktree, sha = _repo(tmp_path, script)
    assert run_local_check(worktree).sha_after != sha
    assert merge_check.run(_args(worktree), _runner(sha)) == 1


def _nao_roda(_: Path) -> LocalCheck:
    raise AssertionError("o check local não deveria rodar")


def test_delegacao_revogada_na_branch_padrao_bloqueia_sem_rodar_check() -> None:
    revogada = LEVELS.replace("sim", "não")
    assert merge_check.run(_args(Path(".")), _runner(SHA, revogada), _nao_roda) == 1


def test_review_reprovado_nao_roda_check() -> None:
    def runner(args: list[str]) -> str:
        out = _runner(SHA)(args)
        return out.replace("APPROVED", "CHANGES_REQUESTED") if "/reviews" in args[-1] else out

    assert merge_check.run(_args(Path(".")), runner, _nao_roda) == 1


def test_worktree_invalido_da_2(tmp_path: Path) -> None:
    assert merge_check.run(_args(tmp_path / "nao-existe"), _runner(SHA)) == 2


def test_falha_ao_ler_a_politica_da_2() -> None:
    def runner(args: list[str]) -> str:
        if args[-1].endswith("levels.md"):
            raise subprocess.CalledProcessError(1, "gh")
        return _runner(SHA)(args)

    assert merge_check.run(_args(Path(".")), runner, _nao_roda) == 2
