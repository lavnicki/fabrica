"""Conferência do merge delegado (FR12): só libera o merge com G1-G4 provados no commit atual."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from fabrica_tools import review_gate
from fabrica_tools.review_gate import GateResult, GhRunner, default_runner

GATES = ("G1", "G2", "G3", "G4")
LOCAL = "check local"
_SHA = re.compile(r"^[0-9a-fA-F]{40}$")


@dataclass(frozen=True)
class Levels:
    """O que o merge delegado lê do `.fabrica/levels.md` do produto."""

    level: int
    delegated: bool
    required: dict[str, tuple[str, ...]]


@dataclass(frozen=True)
class LocalCheck:
    """Resultado do `scripts/check.py` rodado no worktree, no commit `sha`."""

    sha: str
    clean: bool
    returncode: int


def parse_levels(text: str) -> Levels:
    """Lê `Nível atual`, `Dono delegado` e `Checks obrigatórios: G1=a, b; G2=...`."""
    level = re.search(r"^Nível atual:\s*(\d+)\s*$", text, re.M)
    delegated = re.search(r"^Dono delegado:\s*(\S+)\s*$", text, re.M)
    checks = re.search(r"^Checks obrigatórios:(.*)$", text, re.M)
    required: dict[str, tuple[str, ...]] = {}
    for part in (checks.group(1) if checks else "").split(";"):
        gate, sep, names = part.partition("=")
        if sep:
            values = tuple(n.strip() for n in names.split(",") if n.strip())
            required[gate.strip().upper()] = values
    return Levels(
        int(level.group(1)) if level else 0,
        delegated is not None and delegated.group(1).lower() == "sim",
        required,
    )


def evaluate(
    levels: Levels,
    sha: str,
    labels: list[str],
    checks: list[tuple[str, bool]],
    review: GateResult,
    local: LocalCheck | None,
) -> GateResult:
    """Decide se o merge delegado pode acontecer no commit `sha`."""
    if not _SHA.fullmatch(sha):
        return GateResult(False, f"SHA inválido: {sha!r}")
    if not levels.delegated:
        return GateResult(False, "produto sem 'Dono delegado: sim'")
    if levels.level >= 2 and "level-2" not in labels:
        return GateResult(False, "nível 2 exige o label level-2")
    if not review.ok:
        return GateResult(False, f"G3: {review.reason}")
    for gate in GATES:
        names = levels.required.get(gate, ())
        if not names or any("<" in name for name in names):
            return GateResult(False, f"'Checks obrigatórios' sem {gate} configurado")
        for name in names:
            if name == LOCAL:
                if local is None or local.sha != sha or not local.clean or local.returncode:
                    return GateResult(False, f"{gate}: check local não passou limpo em {sha[:7]}")
                continue
            results = [ok for check_name, ok in checks if check_name == name]
            if not results or not all(results):
                return GateResult(False, f"{gate}: check '{name}' ausente ou não aprovado")
    return GateResult(True, f"merge liberado em {sha}")


def fetch_state(
    repo: str, pr: int, runner: GhRunner
) -> tuple[str, list[str], list[tuple[str, bool]]]:
    """Commit atual, labels do PR e os check runs **desse commit** (nome, aprovado)."""
    view = ["pr", "view", str(pr), "--repo", repo, "--json", "headRefOid,labels"]
    data = json.loads(runner(view))
    sha = str(data.get("headRefOid") or "")
    labels = [str(label["name"]) for label in data.get("labels", [])]
    if not _SHA.fullmatch(sha):
        return sha, labels, []
    pages = json.loads(
        runner(["api", "--paginate", "--slurp", f"repos/{repo}/commits/{sha}/check-runs"])
    )
    checks = [
        (str(run["name"]), run.get("status") == "completed" and run.get("conclusion") == "success")
        for page in pages
        for run in page.get("check_runs", [])
    ]
    return sha, labels, checks


def run_local_check(worktree: Path) -> LocalCheck:
    """Roda `scripts/check.py` no worktree e anota o commit e se a árvore estava limpa."""

    def git(*args: str) -> str:
        return subprocess.run(  # noqa: S603
            ["git", "-C", str(worktree), *args],  # noqa: S607
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    sha, clean = git("rev-parse", "HEAD"), git("status", "--porcelain") == ""
    done = subprocess.run([sys.executable, "scripts/check.py"], cwd=worktree, check=False)
    return LocalCheck(sha, clean and git("status", "--porcelain") == "", done.returncode)


def configure_parser(parser: argparse.ArgumentParser) -> None:
    """Registra os argumentos do subcomando `merge-check`."""
    parser.add_argument("--repo", required=True, help="repositório no formato OWNER/NAME")
    parser.add_argument("--pr", required=True, type=int, help="número do PR")
    parser.add_argument("--levels", type=Path, default=Path(".fabrica/levels.md"))
    parser.add_argument("--worktree", type=Path, default=Path.cwd(), help="para o check local")


def run(args: argparse.Namespace, runner: GhRunner = default_runner) -> int:
    """Imprime o SHA liberado e devolve 0; 1 se bloqueado; 2 se a consulta falhar."""
    try:
        levels = parse_levels(args.levels.read_text(encoding="utf-8"))
        sha, labels, checks = fetch_state(args.repo, args.pr, runner)
        pr_body, comments, head = review_gate.fetch(args.repo, args.pr, runner)
    except (OSError, subprocess.CalledProcessError, KeyError, ValueError) as error:
        print(f"merge-check: falha ao ler o estado: {error}", file=sys.stderr)
        return 2
    review = review_gate.evaluate(pr_body, comments, sha)
    if head != sha:
        review = GateResult(False, "o head mudou durante a conferência")
    needs_local = any(LOCAL in names for names in levels.required.values())
    local = run_local_check(args.worktree) if needs_local and _SHA.fullmatch(sha) else None
    result = evaluate(levels, sha, labels, checks, review, local)
    if not result.ok:
        print(f"merge-check: {result.reason}", file=sys.stderr)
        return 1
    print(sha)
    return 0
