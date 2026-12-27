"""Coleta de aprendizados (FR9): propõe linhas do LEARNINGS.md a partir dos reviews dos PRs."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from fabrica_tools.review_gate import GhRunner, default_runner, parse_identity, parse_status

Severity = Literal["blocker", "major", "minor"]
Status = Literal["APPROVED", "CHANGES_REQUESTED"]

HEADER = (
    "| Date | Project | Task | Tier | Builder | Reviewer "
    "| Finding | Severity | Caught by | Action |"
)
SEPARATOR = "|---|---|---|---|---|---|---|---|---|---|"


@dataclass(frozen=True)
class Finding:
    """Um achado do review: `severidade arquivo:linha — problema — como corrigir`."""

    severity: Severity
    location: str
    problem: str
    fix: str


@dataclass(frozen=True)
class Review:
    """Um review no formato fixo do revisor."""

    status: Status
    reviewer: str
    cycle: int | None
    findings: tuple[Finding, ...]


@dataclass(frozen=True)
class PrInfo:
    """Dados do PR que entram nas linhas do LEARNINGS."""

    number: int
    closed_at: date
    task: str
    tier: str
    builder: str


_CYCLE = re.compile(r"^[ \t]*Cycle:[ \t]*(\d+)", re.I | re.M)
_FINDING = re.compile(
    r"^[ \t]*-[ \t]*\[(blocker|major|minor)\][ \t]*"
    r"(.+?)[ \t]+—[ \t]+(.+?)[ \t]+—[ \t]+(.+?)[ \t]*$",
    re.I,
)
_LOOSE_FINDING = re.compile(r"^[ \t]*-[ \t]*\[(blocker|major|minor)\][ \t]*(.+?)[ \t]*$", re.I)
_TASK_BODY = re.compile(r"^[ \t]*Task:[ \t]*(\S+)", re.I | re.M)
_TASK_TITLE = re.compile(r"[A-Z]+-T\d+")


def _parse_finding(line: str) -> Finding | None:
    strict = _FINDING.match(line)
    if strict is not None:
        severity, location, problem, fix = strict.groups()
        return Finding(_severity(severity), location, problem, fix)
    loose = _LOOSE_FINDING.match(line)
    if loose is not None:
        return Finding(_severity(loose.group(1)), loose.group(2), "", "")
    return None


def _severity(value: str) -> Severity:
    lowered = value.lower()
    if lowered == "blocker":
        return "blocker"
    return "major" if lowered == "major" else "minor"


def parse_review(body: str) -> Review | None:
    """Extrai o review do formato fixo; `None` se o comentário não for um review."""
    status = parse_status(body)
    if status is None:
        return None
    identity = parse_identity(body, "Reviewer")
    cycle = _CYCLE.search(body)
    findings = tuple(
        finding for line in body.splitlines() if (finding := _parse_finding(line)) is not None
    )
    return Review(
        status=status,
        reviewer=str(identity) if identity is not None else "?",
        cycle=int(cycle.group(1)) if cycle is not None else None,
        findings=findings,
    )


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def to_rows(project: str, pr: PrInfo, reviews: list[Review]) -> list[str]:
    """Uma linha de tabela do LEARNINGS por achado, na ordem dos reviews."""
    rows: list[str] = []
    for review in reviews:
        for finding in review.findings:
            achado = (
                f"{finding.location} — {finding.problem}" if finding.problem else finding.location
            )
            cells = [
                pr.closed_at.isoformat(),
                project,
                pr.task,
                pr.tier,
                pr.builder,
                review.reviewer,
                achado,
                finding.severity,
                "reviewer",
                "—",
            ]
            rows.append("| " + " | ".join(_cell(cell) for cell in cells) + " |")
    return rows


def pr_info(pr_json: dict[str, Any]) -> PrInfo:
    """Monta `PrInfo` a partir do JSON do PR na API do GitHub."""
    body = str(pr_json.get("body") or "")
    title = str(pr_json.get("title") or "")
    task = "?"
    from_body = _TASK_BODY.search(body)
    first = title.split(maxsplit=1)[0].rstrip(":") if title.split() else ""
    if from_body is not None:
        task = from_body.group(1)
    elif _TASK_TITLE.fullmatch(first):
        task = first
    tier = "?"
    for label in pr_json.get("labels") or []:
        name = str(label.get("name", ""))
        if name.startswith("tier:"):
            tier = name.removeprefix("tier:")
            break
    builder = parse_identity(body, "Builder")
    return PrInfo(
        number=int(pr_json["number"]),
        closed_at=date.fromisoformat(str(pr_json["closed_at"])[:10]),
        task=task,
        tier=tier,
        builder=str(builder) if builder is not None else "?",
    )


def _paginated(runner: GhRunner, path: str) -> list[dict[str, Any]]:
    pages: list[list[dict[str, Any]]] = json.loads(runner(["api", "--paginate", "--slurp", path]))
    return [item for page in pages for item in page]


def fetch_merged_prs(repo: str, since: date, runner: GhRunner = default_runner) -> list[PrInfo]:
    """PRs fechados com merge e `closed_at` a partir de `since`."""
    closed = _paginated(runner, f"repos/{repo}/pulls?state=closed&per_page=100")
    infos = [pr_info(item) for item in closed if item.get("merged_at")]
    return [info for info in infos if info.closed_at >= since]


def fetch_reviews(repo: str, number: int, runner: GhRunner = default_runner) -> list[Review]:
    """Reviews formais e comentários do PR que seguem o formato fixo, na ordem da API."""
    items = _paginated(runner, f"repos/{repo}/pulls/{number}/reviews")
    items += _paginated(runner, f"repos/{repo}/issues/{number}/comments")
    parsed = (parse_review(str(item.get("body") or "")) for item in items)
    return [review for review in parsed if review is not None]


def configure_parser(parser: argparse.ArgumentParser) -> None:
    """Registra os argumentos do subcomando `collect-learnings`."""
    parser.add_argument("--repo", required=True, help="repositório no formato OWNER/NAME")
    parser.add_argument(
        "--since",
        required=True,
        type=date.fromisoformat,
        help="data mínima de fechamento do PR (YYYY-MM-DD)",
    )


def run(args: argparse.Namespace, runner: GhRunner = default_runner) -> int:
    """Imprime as linhas propostas; 0 em sucesso, 2 se a consulta ao GitHub falhar."""
    project = str(args.repo).split("/", 1)[-1]
    try:
        rows: list[str] = []
        for pr in fetch_merged_prs(args.repo, args.since, runner):
            rows.extend(to_rows(project, pr, fetch_reviews(args.repo, pr.number, runner)))
    except subprocess.CalledProcessError:
        print("collect-learnings: falha ao consultar o GitHub", file=sys.stderr)
        return 2
    if not rows:
        print(f"collect-learnings: nenhum achado desde {args.since.isoformat()}")
        return 0
    print("\n".join([HEADER, SEPARATOR, *rows]))
    return 0
