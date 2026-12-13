"""Gate de tamanho de PR (G4): soma as linhas alteradas e falha acima do limite (F-ADR-04)."""

from __future__ import annotations

import argparse
import fnmatch
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

DEFAULT_MAX = 400
DEFAULT_EXCLUDES: list[str] = [
    "*.lock",
    "uv.lock",
    "tests/fixtures/**",
    "**/*.svg",
    "**/migrations/*_snapshot*",
]

_BRACES = re.compile(r"\{([^{}]*) => ([^{}]*)\}")


def matches(path: str, pattern: str) -> bool:
    """Casa `path` com o glob; um prefixo `**/` também casa arquivos na raiz."""
    if fnmatch.fnmatchcase(path, pattern):
        return True
    return pattern.startswith("**/") and fnmatch.fnmatchcase(path, pattern[3:])


def _new_path(raw: str) -> str:
    """Resolve renomeações do numstat (`{a => b}` ou `a => b`) para o caminho novo."""
    resolved = _BRACES.sub(r"\2", raw).replace("//", "/")
    if " => " in resolved:
        resolved = resolved.split(" => ", 1)[1]
    return resolved


def count_lines(numstat: str, excludes: list[str]) -> int:
    """Soma adições + remoções de um `git diff --numstat`, sem binários nem excluídos."""
    total = 0
    for line in numstat.splitlines():
        if not line.strip():
            continue
        fields = line.split("\t")
        if len(fields) != 3:
            raise ValueError(f"linha numstat malformada: {line!r}")
        adds, dels, raw_path = fields
        if adds == "-" or dels == "-":
            continue
        try:
            changed = int(adds) + int(dels)
        except ValueError as exc:
            raise ValueError(f"contagem não numérica na linha numstat: {line!r}") from exc
        path = _new_path(raw_path)
        if any(matches(path, pattern) for pattern in excludes):
            continue
        total += changed
    return total


def git_numstat(base: str, cwd: Path) -> str:
    """Roda `git diff --numstat BASE...HEAD` em `cwd` e devolve a saída."""
    result = subprocess.run(  # noqa: S603
        ["git", "diff", "--numstat", f"{base}...HEAD"],  # noqa: S607
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return result.stdout


def configure_parser(parser: argparse.ArgumentParser) -> None:
    """Registra os argumentos do subcomando `pr-size`."""
    parser.add_argument("--base", required=True, help="Ref base da comparação.")
    parser.add_argument("--max", type=int, default=DEFAULT_MAX, help="Máximo de linhas.")
    parser.add_argument(
        "--exclude",
        action="append",
        default=None,
        help="Glob extra a ignorar (somado aos padrões); pode repetir.",
    )


def run(
    args: argparse.Namespace,
    cwd: Path | None = None,
    numstat_fn: Callable[[str, Path], str] = git_numstat,
) -> int:
    """Calcula o tamanho do PR; devolve 1 se passar do máximo, senão 0."""
    excludes = [*DEFAULT_EXCLUDES, *(args.exclude or [])]
    numstat = numstat_fn(args.base, cwd or Path.cwd())
    total = count_lines(numstat, excludes)
    print(f"pr_size: {total} linhas (máx {args.max})")
    if total > args.max:
        print("PR grande demais: quebre a tarefa (F-ADR-04)", file=sys.stderr)
        return 1
    return 0
