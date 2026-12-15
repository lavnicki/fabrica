"""Conferência do merge delegado (FR12): só libera o merge com G1-G4 provados no commit atual."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from fabrica_tools import review_gate
from fabrica_tools.review_gate import GateResult, GhRunner, default_runner

GATES = ("G1", "G2", "G3", "G4")
LOCAL = "check local"
LEVELS_PATH = ".fabrica/levels.md"
_SHA = re.compile(r"^[0-9a-fA-F]{40}$")


@dataclass(frozen=True)
class Levels:
    """O que o merge delegado lê do `.fabrica/levels.md` vigente (branch padrão)."""

    level: int
    delegated: bool
    required: dict[str, tuple[str, ...]]


@dataclass(frozen=True)
class LocalCheck:
    """`scripts/check.py` no worktree: HEAD e limpeza antes e depois, e o código de saída."""

    sha_before: str
    sha_after: str
    clean_before: bool
    clean_after: bool
    returncode: int


LocalRunner = Callable[[Path], LocalCheck]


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


def needs_local(levels: Levels) -> bool:
    """Algum gate é provado pelo `check local`."""
    return any(LOCAL in names for names in levels.required.values())


def evaluate_remote(
    levels: Levels,
    sha: str,
    labels: list[str],
    checks: list[tuple[str, bool]],
    review: GateResult,
) -> GateResult:
    """Tudo que não depende do check local; só se passar o check local pode rodar."""
    if not _SHA.fullmatch(sha):
        return GateResult(False, f"SHA inválido: {sha!r}")
    if not levels.delegated:
        return GateResult(False, "política vigente sem 'Dono delegado: sim'")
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
                continue
            results = [ok for check_name, ok in checks if check_name == name]
            if not results or not all(results):
                return GateResult(False, f"{gate}: check '{name}' ausente ou não aprovado")
    return GateResult(True, f"merge liberado em {sha}")


def evaluate_local(local: LocalCheck, sha: str) -> GateResult:
    """O check local só vale no commit do PR, com a árvore limpa antes e depois."""
    if local.sha_before != sha or local.sha_after != sha:
        return GateResult(False, f"check local fora do commit {sha[:7]}")
    if not (local.clean_before and local.clean_after):
        return GateResult(False, "check local com a árvore suja")
    if local.returncode:
        return GateResult(False, f"check local falhou (código {local.returncode})")
    return GateResult(True, f"check local passou em {sha}")


def fetch_levels(repo: str, runner: GhRunner) -> Levels:
    """Política vigente: o `.fabrica/levels.md` da branch padrão, não o do PR."""
    path = f"repos/{repo}/contents/{LEVELS_PATH}"
    return parse_levels(runner(["api", "-H", "Accept: application/vnd.github.raw", path]))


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
    """Roda `scripts/check.py` com a saída no stderr (o stdout da CLI é só o SHA)."""

    def git(*args: str) -> str:
        return subprocess.run(  # noqa: S603
            ["git", "-C", str(worktree), *args],  # noqa: S607
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    sha_before, clean_before = git("rev-parse", "HEAD"), git("status", "--porcelain") == ""
    done = subprocess.run(
        [sys.executable, "scripts/check.py"],
        cwd=worktree,
        check=False,
        capture_output=True,
        text=True,
    )
    sys.stderr.write(done.stdout + done.stderr)
    sha_after, clean_after = git("rev-parse", "HEAD"), git("status", "--porcelain") == ""
    return LocalCheck(sha_before, sha_after, clean_before, clean_after, done.returncode)


def configure_parser(parser: argparse.ArgumentParser) -> None:
    """Registra os argumentos do subcomando `merge-check`."""
    parser.add_argument("--repo", required=True, help="repositório no formato OWNER/NAME")
    parser.add_argument("--pr", required=True, type=int, help="número do PR")
    parser.add_argument(
        "--worktree", type=Path, default=Path.cwd(), help="worktree do PR, para o check local"
    )


def run(
    args: argparse.Namespace,
    runner: GhRunner = default_runner,
    local_runner: LocalRunner = run_local_check,
) -> int:
    """Imprime só o SHA liberado e devolve 0; 1 se bloqueado; 2 se uma leitura falhar."""
    try:
        levels = fetch_levels(args.repo, runner)
        sha, labels, checks = fetch_state(args.repo, args.pr, runner)
        pr_body, comments, head = review_gate.fetch(args.repo, args.pr, runner)
    except (OSError, subprocess.CalledProcessError, KeyError, ValueError) as error:
        print(f"merge-check: falha ao ler o estado: {error}", file=sys.stderr)
        return 2
    review = review_gate.evaluate(pr_body, comments, sha)
    if head != sha:
        review = GateResult(False, "o head mudou durante a conferência")
    result = evaluate_remote(levels, sha, labels, checks, review)
    if result.ok and needs_local(levels):
        try:
            local = local_runner(args.worktree)
        except (OSError, subprocess.CalledProcessError) as error:
            print(f"merge-check: falha no check local: {error}", file=sys.stderr)
            return 2
        result = evaluate_local(local, sha)
    if not result.ok:
        print(f"merge-check: {result.reason}", file=sys.stderr)
        return 1
    print(sha)
    return 0
