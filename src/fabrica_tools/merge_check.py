"""Conferência do merge delegado (FR12): só libera o merge com G1-G4 provados no commit atual."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime

from fabrica_tools import review_gate
from fabrica_tools.review_gate import Comment, GateResult, GhRunner, default_runner

GATES = ("G1", "G2", "G3", "G4")
LEVELS = ("0", "1", "2", "3")
LOCAL = "check local"
LEVELS_PATH = ".fabrica/levels.md"
_SHA = re.compile(r"^[0-9a-fA-F]{40}$")


@dataclass(frozen=True)
class Levels:
    """Política vigente lida do `.fabrica/levels.md`; `error` diz por que ela não vale."""

    level: int
    delegated: bool
    required: dict[str, tuple[str, ...]]
    error: str | None = None


def _single(text: str, key: str) -> str | None:
    """Valor da única linha `<key>: valor`; ausente ou repetida → None.

    Conta também linhas com recuo e com outra caixa: uma segunda declaração, mesmo
    indentada, torna a política ambígua.
    """
    found = re.findall(rf"^[ \t]*{key}[ \t]*:(.*)$", text, re.M | re.I)
    return found[0].strip() if len(found) == 1 else None


def parse_levels(text: str) -> Levels:
    """Lê, sem ambiguidade, `Nível atual` (0-3, FR6), `Dono delegado` e `Checks obrigatórios`."""
    level, delegated = _single(text, "Nível atual"), _single(text, "Dono delegado")
    checks = _single(text, "Checks obrigatórios")
    if level not in LEVELS:
        return Levels(0, False, {}, "'Nível atual' ausente, repetido ou fora de 0-3")
    if delegated not in ("sim", "não"):
        return Levels(int(level), False, {}, "'Dono delegado' ausente, repetido ou inválido")
    required: dict[str, tuple[str, ...]] = {}
    for part in (checks or "").split(";"):
        gate, sep, names = part.partition("=")
        gate = gate.strip()
        values = tuple(name.strip() for name in names.split(","))
        if not sep or gate not in GATES or gate in required or not all(values):
            return Levels(int(level), False, {}, f"'Checks obrigatórios' malformado: {part!r}")
        required[gate] = values
    return Levels(int(level), delegated == "sim", required)


def evaluate(
    levels: Levels,
    sha: str,
    labels: list[str],
    checks: list[tuple[str, bool]],
    review: GateResult,
) -> GateResult:
    """Decide se o merge delegado pode acontecer no commit `sha`."""
    if not _SHA.fullmatch(sha):
        return GateResult(False, f"SHA inválido: {sha!r}")
    if levels.error:
        return GateResult(False, f"política inválida: {levels.error}")
    if not levels.delegated:
        return GateResult(False, "política vigente sem 'Dono delegado: sim'")
    if levels.level == 2 and "level-2" not in labels:
        return GateResult(False, "nível 2 exige o label level-2")
    if not review.ok:
        return GateResult(False, f"G3: {review.reason}")
    for gate in GATES:
        names = levels.required.get(gate, ())
        if not names or any("<" in name for name in names):
            return GateResult(False, f"'Checks obrigatórios' sem {gate} configurado")
        if LOCAL in names:
            return GateResult(False, f"{gate}: 'check local' ainda não é suportado (F-T16)")
        for name in names:
            results = [ok for check_name, ok in checks if check_name == name]
            if not results or not all(results):
                return GateResult(False, f"{gate}: check '{name}' ausente ou não aprovado")
    return GateResult(True, f"merge liberado em {sha}")


def fetch_levels(repo: str, runner: GhRunner) -> Levels:
    """Política vigente: o `.fabrica/levels.md` da branch padrão, nunca o do PR."""
    path = f"repos/{repo}/contents/{LEVELS_PATH}"
    return parse_levels(runner(["api", "-H", "Accept: application/vnd.github.raw", path]))


def fetch_state(
    repo: str, pr: int, runner: GhRunner
) -> tuple[str, list[str], list[tuple[str, bool]]]:
    """Commit atual, labels e **todas** as execuções de check desse commit (nome, aprovado).

    `filter=all` traz também as execuções antigas: uma reexecução verde não esconde uma
    falha anterior do mesmo check no mesmo commit.
    """
    view = ["pr", "view", str(pr), "--repo", repo, "--json", "headRefOid,labels"]
    data = json.loads(runner(view))
    sha = str(data.get("headRefOid") or "")
    labels = [str(label["name"]) for label in data.get("labels", [])]
    if not _SHA.fullmatch(sha):
        return sha, labels, []
    path = f"repos/{repo}/commits/{sha}/check-runs?filter=all&per_page=100"
    pages = json.loads(runner(["api", "--paginate", "--slurp", path]))
    if not isinstance(pages, list) or not all(
        isinstance(page, dict) and isinstance(page.get("check_runs"), list) for page in pages
    ):
        raise ValueError("resposta de check-runs sem a lista 'check_runs' em alguma página")
    checks = [
        (str(run["name"]), run.get("status") == "completed" and run.get("conclusion") == "success")
        for page in pages
        for run in page["check_runs"]
    ]
    return sha, labels, checks


def fetch_reviews(repo: str, pr: int, runner: GhRunner) -> list[Comment]:
    """Reviews enviados do PR, validados campo a campo; qualquer dado inválido é ValueError.

    Ignora só os reviews sem corpo ou ainda não enviados (`submitted_at` nulo), como o G3.
    """
    path = f"repos/{repo}/pulls/{pr}/reviews"
    pages = json.loads(runner(["api", "--paginate", "--slurp", path]))
    if not isinstance(pages, list) or not all(isinstance(page, list) for page in pages):
        raise ValueError("resposta de reviews sem lista de páginas")
    comments: list[Comment] = []
    for item in (item for page in pages for item in page):
        if not isinstance(item, dict):
            raise ValueError("review que não é objeto")
        body, submitted, commit = item.get("body"), item.get("submitted_at"), item.get("commit_id")
        if body is None or body == "" or submitted is None:
            continue
        user = item.get("user")
        login = user.get("login") if isinstance(user, dict) else None
        if not isinstance(body, str) or not isinstance(submitted, str):
            raise ValueError("review com corpo ou data que não é texto")
        if not isinstance(login, str) or not login.strip():
            raise ValueError("review sem login do autor")
        if commit is not None and not isinstance(commit, str):
            raise ValueError("review com commit_id inválido")
        when = datetime.fromisoformat(submitted.replace("Z", "+00:00"))
        when = when if when.tzinfo else when.replace(tzinfo=UTC)
        comments.append(Comment(login, when, body, commit))
    return comments


def configure_parser(parser: argparse.ArgumentParser) -> None:
    """Registra os argumentos do subcomando `merge-check`."""
    parser.add_argument("--repo", required=True, help="repositório no formato OWNER/NAME")
    parser.add_argument("--pr", required=True, type=int, help="número do PR")


def run(args: argparse.Namespace, runner: GhRunner = default_runner) -> int:
    """Imprime só o SHA liberado e devolve 0; 1 se bloqueado; 2 se uma leitura falhar."""
    try:
        levels = fetch_levels(args.repo, runner)
        sha, labels, checks = fetch_state(args.repo, args.pr, runner)
        pr_body, head = review_gate.fetch_pr(args.repo, args.pr, runner)
        comments = fetch_reviews(args.repo, args.pr, runner)
        _, head_after = review_gate.fetch_pr(args.repo, args.pr, runner)
    except (
        OSError,
        subprocess.CalledProcessError,
        KeyError,
        TypeError,
        AttributeError,
        ValueError,
    ) as error:
        print(f"merge-check: falha ao ler o estado: {error}", file=sys.stderr)
        return 2
    review = review_gate.evaluate(pr_body, comments, sha)
    if not sha == head == head_after:
        review = GateResult(False, "o head mudou durante a conferência")
    result = evaluate(levels, sha, labels, checks, review)
    if not result.ok:
        print(f"merge-check: {result.reason}", file=sys.stderr)
        return 1
    print(sha)
    return 0
