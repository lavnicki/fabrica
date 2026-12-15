import argparse

import pytest

import fabrica_tools
from fabrica_tools import cli, collect_learnings, pr_size, review_gate, task_to_issue
from fabrica_tools.cli import main

# Lista explícita (F-T1): não derivar do código, senão um subcomando removido passaria.
EXPECTED_SUBCOMMANDS = [
    "pr-size",
    "review-gate",
    "scan-sensitive",
    "task-to-issue",
    "collect-learnings",
    "merge-check",
]


def test_package_imports_with_version() -> None:
    assert fabrica_tools.__version__ == "0.1.0"


def test_no_subcommand_returns_2() -> None:
    assert main([]) == 2


def test_all_subcommands_registered() -> None:
    parser = cli._build_parser()
    subparsers = next(
        action for action in parser._actions if isinstance(action, argparse._SubParsersAction)
    )
    assert sorted(subparsers.choices) == sorted(EXPECTED_SUBCOMMANDS)


def test_pr_size_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[argparse.Namespace] = []

    def fake_run(args: argparse.Namespace) -> int:
        seen.append(args)
        return 1

    monkeypatch.setitem(cli._COMMANDS, "pr-size", ("ajuda", pr_size.configure_parser, fake_run))
    assert main(["pr-size", "--base", "origin/main", "--max", "10"]) == 1
    assert seen[0].base == "origin/main"
    assert seen[0].max == 10


def test_review_gate_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[argparse.Namespace] = []

    def fake_run(args: argparse.Namespace) -> int:
        seen.append(args)
        return 0

    monkeypatch.setitem(
        cli._COMMANDS, "review-gate", ("ajuda", review_gate.configure_parser, fake_run)
    )
    assert main(["review-gate", "--repo", "octo/app", "--pr", "7"]) == 0
    assert seen[0].repo == "octo/app"
    assert seen[0].pr == 7


def test_task_to_issue_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[argparse.Namespace] = []

    def fake_run(args: argparse.Namespace) -> int:
        seen.append(args)
        return 0

    monkeypatch.setitem(
        cli._COMMANDS, "task-to-issue", ("ajuda", task_to_issue.configure_parser, fake_run)
    )
    assert main(["task-to-issue", "specs/x/tasks.md", "A-T1", "--dry-run"]) == 0
    assert seen[0].task_id == "A-T1"
    assert seen[0].dry_run is True


def test_collect_learnings_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[argparse.Namespace] = []

    def fake_run(args: argparse.Namespace) -> int:
        seen.append(args)
        return 0

    monkeypatch.setitem(
        cli._COMMANDS,
        "collect-learnings",
        ("ajuda", collect_learnings.configure_parser, fake_run),
    )
    assert main(["collect-learnings", "--repo", "octo/app", "--since", "2026-12-01"]) == 0
    assert seen[0].repo == "octo/app"
    assert str(seen[0].since) == "2026-12-01"


@pytest.mark.parametrize("name", ["pr-size", "review-gate", "task-to-issue", "collect-learnings"])
def test_required_args(name: str) -> None:
    with pytest.raises(SystemExit) as exc:
        main([name])
    assert exc.value.code == 2
