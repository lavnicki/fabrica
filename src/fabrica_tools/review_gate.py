"""Gate de review cruzado (G3): exige um review aprovado de outro executor ou modelo."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

Status = Literal["APPROVED", "CHANGES_REQUESTED"]
GhRunner = Callable[[list[str]], str]


@dataclass(frozen=True)
class Comment:
    """Um review do PR; `author` serve só para log, não entra na decisão.

    `commit_id` é o commit em que o review foi feito (reviews formais do GitHub). Comentário
    solto não tem commit e nunca vale para o gate.
    """

    author: str
    created_at: datetime
    body: str
    commit_id: str | None = None


@dataclass(frozen=True)
class GateResult:
    """Resultado do gate: aprovado ou não, e o motivo."""

    ok: bool
    reason: str


@dataclass(frozen=True)
class Identity:
    """Executor e modelo declarados em `Builder:` ou `Reviewer:`."""

    executor: str
    model: str

    def key(self) -> tuple[str, str]:
        return (self.executor.lower(), self.model.lower())

    def __str__(self) -> str:
        return f"{self.executor}/{self.model}"


_STATUS = re.compile(r"^[ \t]*REVIEW:[ \t]*(APPROVED|CHANGES_REQUESTED)[ \t]*$", re.I | re.M)


def _lf(text: str) -> str:
    """Normaliza quebras de linha: pareceres escritos no Windows chegam com CRLF."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def parse_identity(text: str, key: Literal["Builder", "Reviewer"]) -> Identity | None:
    """Lê a linha `<key>: <executor>/<modelo>`; placeholders `<...>` não valem."""
    pattern = re.compile(rf"^[ \t]*{key}:[ \t]*(\S+?)/(\S+)[ \t]*$", re.I | re.M)
    for match in pattern.finditer(_lf(text)):
        executor, model = match.group(1), match.group(2)
        if not any(char in executor + model for char in "<>"):
            return Identity(executor, model)
    return None


def parse_status(body: str) -> Status | None:
    """Lê a linha `REVIEW: APPROVED` ou `REVIEW: CHANGES_REQUESTED`."""
    match = _STATUS.search(_lf(body))
    if match is None:
        return None
    return "APPROVED" if match.group(1).upper() == "APPROVED" else "CHANGES_REQUESTED"


def evaluate(pr_body: str, comments: list[Comment], head_sha: str) -> GateResult:
    """Decide o gate G3 a partir do corpo do PR, dos reviews e do commit atual do PR.

    Só valem reviews feitos no commit atual (`commit_id == head_sha`). Comparar pelo commit,
    e não pela data, evita depender do relógio de quem fez o commit.
    """
    builder = parse_identity(pr_body, "Builder")
    if builder is None:
        return GateResult(False, "PR sem 'Builder: <executor>/<modelo>' válido")
    reviews = [
        (comment, status)
        for comment in comments
        if comment.commit_id == head_sha and (status := parse_status(comment.body)) is not None
    ]
    if not reviews:
        return GateResult(False, f"nenhum REVIEW no commit atual do PR ({head_sha[:7]})")
    latest, status = max(enumerate(reviews), key=lambda item: (item[1][0].created_at, item[0]))[1]
    if status == "CHANGES_REQUESTED":
        return GateResult(False, "o review mais recente pede mudanças")
    reviewer = parse_identity(latest.body, "Reviewer")
    if reviewer is None:
        return GateResult(False, "review sem 'Reviewer: <executor>/<modelo>' válido")
    if reviewer.key() == builder.key():
        return GateResult(False, "revisor igual ao construtor (F-ADR-02)")
    if "[blocker]" in latest.body.lower():
        return GateResult(False, "review aprovado com [blocker] aberto")
    return GateResult(True, f"review cruzado válido: {reviewer} != {builder}")


def default_runner(args: list[str]) -> str:
    """Executa `gh <args>` e devolve o stdout."""
    result = subprocess.run(  # noqa: S603
        ["gh", *args],  # noqa: S607
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return result.stdout


def _parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _paginated(runner: GhRunner, path: str) -> list[dict[str, Any]]:
    """Busca todas as páginas de um endpoint de lista e achata o resultado."""
    pages: list[list[dict[str, Any]]] = json.loads(runner(["api", "--paginate", "--slurp", path]))
    return [item for page in pages for item in page]


def fetch_pr(repo: str, pr: int, runner: GhRunner = default_runner) -> tuple[str, str]:
    """Corpo do PR (vazio se nulo) e o SHA do commit atual (`head.sha`)."""
    data = json.loads(runner(["api", f"repos/{repo}/pulls/{pr}"]))
    return str(data.get("body") or ""), str(data["head"]["sha"])


def fetch_reviews(repo: str, pr: int, runner: GhRunner = default_runner) -> list[Comment]:
    """Reviews formais enviados (com corpo), cada um com o commit em que foi feito."""
    return [
        Comment(
            item["user"]["login"],
            _parse_time(item["submitted_at"]),
            item["body"],
            item.get("commit_id"),
        )
        for item in _paginated(runner, f"repos/{repo}/pulls/{pr}/reviews")
        if item.get("body") and item.get("submitted_at")
    ]


def fetch(repo: str, pr: int, runner: GhRunner = default_runner) -> tuple[str, list[Comment], str]:
    """Corpo do PR, reviews e SHA do commit atual."""
    pr_body, head_sha = fetch_pr(repo, pr, runner)
    return pr_body, fetch_reviews(repo, pr, runner), head_sha


def configure_parser(parser: argparse.ArgumentParser) -> None:
    """Registra os argumentos do subcomando `review-gate`."""
    parser.add_argument("--repo", required=True, help="repositório no formato OWNER/NAME")
    parser.add_argument("--pr", required=True, type=int, help="número do PR")


def run(args: argparse.Namespace, runner: GhRunner = default_runner) -> int:
    """Roda o gate: 0 se válido, 1 se reprovado, 2 se a consulta ao GitHub falhar."""
    try:
        pr_body, comments, head_sha = fetch(args.repo, args.pr, runner)
    except subprocess.CalledProcessError:
        print("review-gate: falha ao consultar o GitHub", file=sys.stderr)
        return 2
    result = evaluate(pr_body, comments, head_sha)
    if result.ok:
        print(result.reason)
        return 0
    print(f"review-gate: {result.reason}", file=sys.stderr)
    return 1
