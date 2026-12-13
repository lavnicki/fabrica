"""Converte uma tarefa do `tasks.md` em issue do GitHub (`gh issue create`)."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

GhRunner = Callable[[list[str]], str]

_TASK_START = r"^- \[[ xX]\] \*\*"
_NEXT_BLOCK = re.compile(rf"{_TASK_START}|^#{{1,6}} ")
_TIER = re.compile(r"tier:\s*(light|standard|strong|human)\b")
_COVERS = re.compile(r"covers\s*\[([^\]]*)\]")


@dataclass(frozen=True)
class Task:
    """Uma tarefa do `tasks.md`."""

    id: str
    title: str
    tier: str
    covers: list[str]
    body: str


def parse_task(markdown: str, task_id: str) -> Task:
    """Extrai a tarefa `task_id`; `KeyError` se não existir, `ValueError` se faltar o tier."""
    start = re.compile(rf"{_TASK_START}{re.escape(task_id)} (.*?)\*\*")
    lines = markdown.splitlines()
    found = next(
        ((i, m) for i, line in enumerate(lines) if (m := start.match(line))),
        None,
    )
    if found is None:
        raise KeyError(task_id)
    index, match = found
    line = lines[index]

    end = len(lines)
    for offset, other in enumerate(lines[index + 1 :], start=index + 1):
        if _NEXT_BLOCK.match(other):
            end = offset
            break
    body = "\n".join(lines[index:end]).rstrip()

    tier = _TIER.search(line)
    if tier is None:
        raise ValueError(f"tarefa {task_id} sem tier")
    covers = _COVERS.search(line)
    items = [item.strip() for item in covers.group(1).split(",")] if covers else []
    return Task(
        id=task_id,
        title=match.group(1).strip(),
        tier=tier.group(1),
        covers=[item for item in items if item],
        body=body,
    )


def default_runner(args: list[str]) -> str:
    """Roda `gh <args>` e devolve o stdout; falha com `CalledProcessError`."""
    result = subprocess.run(  # noqa: S603
        ["gh", *args],  # noqa: S607
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return result.stdout


def configure_parser(parser: argparse.ArgumentParser) -> None:
    """Registra os argumentos do subcomando `task-to-issue`."""
    parser.add_argument("tasks_md", type=Path, help="caminho do tasks.md")
    parser.add_argument("task_id", help="id da tarefa (ex.: F-T5)")
    parser.add_argument("--repo", help="repositório no formato OWNER/NAME")
    parser.add_argument(
        "--dry-run", action="store_true", help="imprime os argumentos do gh sem criar a issue"
    )


def run(args: argparse.Namespace, runner: GhRunner = default_runner) -> int:
    """Cria a issue da tarefa; devolve 0, 1 (tarefa não encontrada) ou 2 (falha do gh)."""
    markdown = Path(args.tasks_md).read_text(encoding="utf-8")
    try:
        task = parse_task(markdown, args.task_id)
    except KeyError:
        print(f"task-to-issue: tarefa {args.task_id} não encontrada", file=sys.stderr)
        return 1
    gh_args = [
        "issue",
        "create",
        "--title",
        f"{task.id} {task.title}",
        "--label",
        f"tier:{task.tier}",
        "--label",
        "cycle:0",
        "--body",
        task.body,
    ]
    if args.repo:
        gh_args += ["--repo", args.repo]
    if args.dry_run:
        print(json.dumps(gh_args, ensure_ascii=False))
        return 0
    try:
        output = runner(gh_args)
    except subprocess.CalledProcessError:
        print("task-to-issue: falha ao criar a issue", file=sys.stderr)
        return 2
    print(output, end="")
    return 0
