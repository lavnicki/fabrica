"""Ponto de entrada da linha de comando `fabrica`."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from pathlib import Path

from fabrica_tools import collect_learnings, merge_check, pr_size, review_gate, task_to_issue
from fabrica_tools.scan_sensitive import run_cli as run_scan_sensitive

SUBCOMMANDS: tuple[str, ...] = (
    "pr-size",
    "review-gate",
    "scan-sensitive",
    "task-to-issue",
    "collect-learnings",
    "merge-check",
)


def _configure_scan(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--allowlist", type=Path, default=None, help="arquivo de allowlist")


def _run_scan(args: argparse.Namespace) -> int:
    allowlist: Path | None = args.allowlist
    return run_scan_sensitive(allowlist, Path.cwd())


# Subcomandos: (ajuda, configura argumentos, executa).
_COMMANDS: dict[
    str,
    tuple[str, Callable[[argparse.ArgumentParser], None], Callable[[argparse.Namespace], int]],
] = {
    "pr-size": (
        "falha se o PR passar do limite de linhas (G4)",
        pr_size.configure_parser,
        pr_size.run,
    ),
    "review-gate": (
        "exige review cruzado aprovado depois do último commit (G3)",
        review_gate.configure_parser,
        review_gate.run,
    ),
    "scan-sensitive": (
        "procura dados sensíveis nos arquivos versionados (G2)",
        _configure_scan,
        _run_scan,
    ),
    "task-to-issue": (
        "cria a issue do GitHub a partir de uma tarefa do tasks.md",
        task_to_issue.configure_parser,
        task_to_issue.run,
    ),
    "collect-learnings": (
        "propõe linhas do LEARNINGS.md a partir dos reviews dos PRs",
        collect_learnings.configure_parser,
        collect_learnings.run,
    ),
    "merge-check": (
        "confere G1-G4 e o review no commit atual antes do merge delegado (FR12)",
        merge_check.configure_parser,
        merge_check.run,
    ),
}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fabrica")
    subparsers = parser.add_subparsers(dest="command")
    for name in SUBCOMMANDS:
        help_text, configure, _ = _COMMANDS[name]
        configure(subparsers.add_parser(name, help=help_text))
    return parser


def main(argv: list[str] | None = None) -> int:
    """Executa a CLI e devolve o código de saída."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    command: str | None = args.command
    if command is None:
        parser.print_help()
        return 2
    return _COMMANDS[command][2](args)


if __name__ == "__main__":
    raise SystemExit(main())
