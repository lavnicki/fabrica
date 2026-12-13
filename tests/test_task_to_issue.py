from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import pytest

from fabrica_tools import task_to_issue
from fabrica_tools.task_to_issue import Task, configure_parser, default_runner, parse_task, run

TASKS_MD = Path(__file__).parents[1] / "specs" / "fabrica" / "tasks.md"


@pytest.fixture(scope="module")
def real_tasks() -> str:
    return TASKS_MD.read_text(encoding="utf-8")


def test_parse_f_t1_do_arquivo_real(real_tasks: str) -> None:
    task = parse_task(real_tasks, "F-T1")
    assert task.id == "F-T1"
    assert task.title == "Esqueleto do repositório `fabrica`"
    assert task.tier == "light"
    assert task.covers == ["FR5", "F-ADR-07"]
    assert task.body.startswith("- [x] **F-T1 ")
    assert "F-T2" not in task.body.splitlines()[0]
    assert "**F-T2 " not in task.body
    assert not task.body.endswith("\n")


def test_parse_f_t5_do_arquivo_real(real_tasks: str) -> None:
    task = parse_task(real_tasks, "F-T5")
    assert task.id == "F-T5"
    assert task.title == "Gate de tamanho de PR (G4)"
    assert task.tier == "standard"
    assert task.covers == ["FR7 G4", "F-ADR-04"]
    assert task.body.startswith("- [x] **F-T5 ")
    assert "**F-T6 " not in task.body


def test_task_e_imutavel() -> None:
    task = Task("A", "t", "light", [], "b")
    with pytest.raises(AttributeError):
        task.id = "B"  # type: ignore[misc]


@pytest.mark.parametrize("mark", [" ", "x", "X"])
def test_marcadores_da_tarefa(mark: str) -> None:
    md = f"- [{mark}] **A-T1 Titulo** — covers [FR1] — tier: light\n  - files: x\n"
    task = parse_task(md, "A-T1")
    assert task.title == "Titulo"
    assert task.body == md.rstrip()


def test_id_exato() -> None:
    md = (
        "- [ ] **F-T10 Dez** — covers [FR1] — tier: strong\n"
        "- [ ] **F-T11 Onze** — covers [FR2] — tier: light\n"
        "- [ ] **F-T1 Um** — covers [FR3] — tier: standard\n"
    )
    assert parse_task(md, "F-T1").title == "Um"
    assert parse_task(md, "F-T10").title == "Dez"
    with pytest.raises(KeyError):
        parse_task(md.replace("F-T1 Um", "F-T12 Um"), "F-T1")


def test_titulo_termina_no_primeiro_fechamento() -> None:
    md = "- [ ] **A-T1 Gate (G4)** — covers [FR1] — tier: light\n"
    assert parse_task(md, "A-T1").title == "Gate (G4)"


def test_heading_encerra_o_bloco() -> None:
    md = (
        "- [ ] **A-T1 Um** — covers [FR1] — tier: light\n"
        "  - files: x\n"
        "\n"
        "## Próxima seção\n"
        "texto solto\n"
    )
    assert parse_task(md, "A-T1").body == (
        "- [ ] **A-T1 Um** — covers [FR1] — tier: light\n  - files: x"
    )


def test_ultimo_bloco_vai_ate_o_fim() -> None:
    md = (
        "- [ ] **A-T1 Um** — covers [FR1] — tier: light\n"
        "- [ ] **A-T2 Dois** — covers [FR2] — tier: light\n"
        "  - files: y\n"
        "  - done when: z\n\n\n"
    )
    assert parse_task(md, "A-T2").body.splitlines()[-1] == "  - done when: z"


def test_tier_human_com_parenteses() -> None:
    md = "- [ ] **A-T13 Humano** — covers [FR1] — tier: human (dono + sessão principal)\n"
    assert parse_task(md, "A-T13").tier == "human"


def test_sem_tier_levanta_value_error() -> None:
    with pytest.raises(ValueError, match="A-T1"):
        parse_task("- [ ] **A-T1 Um** — covers [FR1]\n", "A-T1")


def test_sem_covers_devolve_lista_vazia() -> None:
    assert parse_task("- [ ] **A-T1 Um** — tier: light\n", "A-T1").covers == []


def test_tarefa_inexistente() -> None:
    with pytest.raises(KeyError):
        parse_task("- [ ] **A-T1 Um** — tier: light\n", "A-T2")


def _args(tmp_path: Path, **kwargs: object) -> argparse.Namespace:
    md = tmp_path / "tasks.md"
    md.write_text(
        "- [ ] **A-T1 Um título** — covers [FR1] — tier: standard\n  - files: x\n",
        encoding="utf-8",
    )
    values: dict[str, object] = {"tasks_md": md, "task_id": "A-T1", "repo": None, "dry_run": False}
    values.update(kwargs)
    return argparse.Namespace(**values)


EXPECTED = [
    "issue",
    "create",
    "--title",
    "A-T1 Um título",
    "--label",
    "tier:standard",
    "--label",
    "cycle:0",
    "--body",
    "- [ ] **A-T1 Um título** — covers [FR1] — tier: standard\n  - files: x",
]


def test_configure_parser() -> None:
    parser = argparse.ArgumentParser()
    configure_parser(parser)
    ns = parser.parse_args(["tasks.md", "F-T5", "--repo", "o/n", "--dry-run"])
    assert ns.tasks_md == Path("tasks.md")
    assert ns.task_id == "F-T5"
    assert ns.repo == "o/n"
    assert ns.dry_run is True
    assert parser.parse_args(["t.md", "F-T1"]).repo is None


def test_run_dry_run(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    def runner(_: list[str]) -> str:
        raise AssertionError("não deve chamar o gh")

    assert run(_args(tmp_path, dry_run=True), runner) == 0
    assert json.loads(capsys.readouterr().out) == EXPECTED


def test_run_com_runner_e_repo(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    calls: list[list[str]] = []

    def runner(args: list[str]) -> str:
        calls.append(args)
        return "https://github.com/o/n/issues/1\n"

    assert run(_args(tmp_path, repo="o/n"), runner) == 0
    assert calls == [[*EXPECTED, "--repo", "o/n"]]
    assert capsys.readouterr().out == "https://github.com/o/n/issues/1\n"


def test_run_sem_repo_nao_passa_flag(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def runner(args: list[str]) -> str:
        calls.append(args)
        return ""

    assert run(_args(tmp_path), runner) == 0
    assert "--repo" not in calls[0]


def test_run_tarefa_nao_encontrada(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(_args(tmp_path, task_id="Z-T9"), lambda _: "") == 1
    assert capsys.readouterr().err == "task-to-issue: tarefa Z-T9 não encontrada\n"


def test_run_falha_do_gh(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    def runner(_: list[str]) -> str:
        raise subprocess.CalledProcessError(1, ["gh"])

    assert run(_args(tmp_path), runner) == 2
    assert capsys.readouterr().err == "task-to-issue: falha ao criar a issue\n"


def test_default_runner(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen["cmd"] = cmd
        seen["kwargs"] = kwargs
        return subprocess.CompletedProcess(cmd, 0, stdout="saida", stderr="")

    monkeypatch.setattr(task_to_issue.subprocess, "run", fake_run)
    assert default_runner(["issue", "list"]) == "saida"
    assert seen["cmd"] == ["gh", "issue", "list"]
    assert seen["kwargs"] == {
        "check": True,
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
    }
