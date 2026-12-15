"""Conferência do merge delegado (FR12): só libera o merge com G1-G4 provados no commit atual."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import unicodedata
from dataclasses import dataclass
from datetime import datetime

from fabrica_tools import review_gate
from fabrica_tools.review_gate import Comment, GateResult, GhRunner, default_runner

GATES = ("G1", "G2", "G3", "G4")
LEVELS = ("0", "1", "2", "3")
LOCAL = "check local"
LEVELS_PATH = ".fabrica/levels.md"
_SHA = re.compile(r"^[0-9a-fA-F]{40}$")
_PLACEHOLDER = re.compile(r"<[^<>]*>")
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-](\d{2}):(\d{2}))$")


class ReadError(Exception):
    """Dado lido do GitHub fora do formato; a mensagem nunca traz o valor recebido."""


@dataclass(frozen=True)
class Levels:
    """Política vigente lida do `.fabrica/levels.md`; `error` diz por que ela não vale."""

    level: int
    delegated: bool
    required: dict[str, tuple[str, ...]]
    error: str | None = None


def _visible(text: str) -> str:
    """Texto em NFC e sem caracteres de formatação invisíveis (BOM, espaço de largura zero)."""
    normalized = unicodedata.normalize("NFC", text)
    return "".join(char for char in normalized if unicodedata.category(char) != "Cf")


def _fold(text: str) -> str:
    """Forma de comparação: compatibilidade (NFKD), sem acentos e sem caixa."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char)).casefold()


def _single(text: str, key: str) -> str | None:
    """Valor da única declaração `<key>: valor`; ausente, repetida ou fora do formato → None.

    Toda linha (qualquer quebra: LF, CRLF, CR isolado) que cite a chave seguida de `:`
    conta como declaração: em qualquer caixa, com ou sem acento, em largura total, com
    qualquer separador entre as palavras e qualquer recuo ou marcação (`-`, `**`). Só vale
    se houver exatamente uma e ela for a linha simples `<key>: valor`.
    """
    words = _fold(key).split()
    mention = re.compile(r"[\W_]+".join(map(re.escape, words)) + r"[\W_]*:")
    lines = [_visible(line).strip() for line in text.splitlines()]
    found = [line for line in lines if mention.search(_fold(line))]
    if len(found) != 1:
        return None
    name, _, value = found[0].partition(":")
    return value.strip() if name.strip() == key else None


def parse_levels(text: str) -> Levels:
    """Lê, sem ambiguidade, `Nível atual` (0-3, FR6), `Dono delegado` e `Checks obrigatórios`."""
    level, delegated = _single(text, "Nível atual"), _single(text, "Dono delegado")
    checks = _single(text, "Checks obrigatórios")
    if level not in LEVELS:
        return Levels(0, False, {}, "'Nível atual' ausente, repetido ou fora de 0-3")
    if delegated not in ("sim", "não"):
        return Levels(int(level), False, {}, "'Dono delegado' ausente, repetido ou inválido")
    if checks is None:
        return Levels(
            int(level), False, {}, "'Checks obrigatórios' ausente, repetido ou fora do formato"
        )
    required: dict[str, tuple[str, ...]] = {}
    for part in checks.split(";"):
        gate, sep, names = part.partition("=")
        gate = gate.strip()
        values = tuple(name.strip() for name in names.split(","))
        if not sep or gate not in GATES or gate in required or not all(values):
            return Levels(int(level), False, {}, "'Checks obrigatórios' malformado")
        required[gate] = values
    return Levels(int(level), delegated == "sim", required)


def evaluate(
    levels: Levels,
    sha: str,
    labels: list[str],
    checks: list[tuple[str, bool]],
    review: GateResult,
) -> GateResult:
    """Decide se o merge delegado pode acontecer no commit `sha`.

    Os motivos são textos fixos: nunca repetem valor recebido (SHA, nome de check, trecho
    da política ou motivo do G3), para que a CLI possa imprimi-los sem vazar dados.
    """
    if not _SHA.fullmatch(sha):
        return GateResult(False, "SHA inválido")
    if levels.error:
        return GateResult(False, f"política inválida: {levels.error}")
    if not levels.delegated:
        return GateResult(False, "política vigente sem 'Dono delegado: sim'")
    if levels.level == 2 and "level-2" not in labels:
        return GateResult(False, "nível 2 exige o label level-2")
    if not review.ok:
        return GateResult(False, "G3: sem review cruzado aprovado no commit atual")
    for gate in GATES:
        names = levels.required.get(gate, ())
        if not names or any(_PLACEHOLDER.search(name) for name in names):
            return GateResult(False, f"'Checks obrigatórios' sem {gate} configurado")
        if LOCAL in names:
            return GateResult(False, f"{gate}: 'check local' ainda não é suportado (F-T16)")
        for name in names:
            results = [ok for check_name, ok in checks if check_name == name]
            if not results or not all(results):
                return GateResult(False, f"{gate}: check obrigatório ausente ou não aprovado")
    return GateResult(True, "merge liberado")


def fetch_levels(repo: str, runner: GhRunner) -> Levels:
    """Política vigente: o `.fabrica/levels.md` da branch padrão, nunca o do PR."""
    path = f"repos/{repo}/contents/{LEVELS_PATH}"
    return parse_levels(runner(["api", "-H", "Accept: application/vnd.github.raw", path]))


def _pages(runner: GhRunner, path: str) -> list[object]:
    """Todas as páginas (`--paginate --slurp`) de um endpoint; tem de ser uma lista."""
    pages = json.loads(runner(["api", "--paginate", "--slurp", path]))
    if not isinstance(pages, list):
        raise ReadError("resposta paginada que não é lista")
    return pages


def fetch_state(
    repo: str, pr: int, runner: GhRunner
) -> tuple[str, list[str], list[tuple[str, bool]]]:
    """Commit atual, labels e **todas** as execuções de check desse commit (nome, aprovado).

    `filter=all` traz também as execuções antigas: uma reexecução verde não esconde uma
    falha anterior do mesmo check no mesmo commit.
    """
    view = ["pr", "view", str(pr), "--repo", repo, "--json", "headRefOid,labels"]
    data = json.loads(runner(view))
    if not isinstance(data, dict):
        raise ReadError("resposta de 'pr view' que não é objeto")
    raw_sha, raw_labels = data.get("headRefOid"), data.get("labels")
    if not isinstance(raw_sha, str):
        raise ReadError("PR sem 'headRefOid' textual")
    if not isinstance(raw_labels, list) or not all(
        isinstance(label, dict) and isinstance(label.get("name"), str) for label in raw_labels
    ):
        raise ReadError("PR com 'labels[].name' ausente ou inválido")
    sha, labels = raw_sha, [label["name"] for label in raw_labels]
    if not _SHA.fullmatch(sha):
        return sha, labels, []
    path = f"repos/{repo}/commits/{sha}/check-runs?filter=all&per_page=100"
    checks: list[tuple[str, bool]] = []
    for page in _pages(runner, path):
        runs = page.get("check_runs") if isinstance(page, dict) else None
        if not isinstance(runs, list):
            raise ReadError("página de check-runs sem a lista 'check_runs'")
        for item in runs:
            if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                raise ReadError("check-run sem 'name' textual")
            ok = item.get("status") == "completed" and item.get("conclusion") == "success"
            checks.append((item["name"], ok))
    return sha, labels, checks


def fetch_pr(repo: str, pr: int, runner: GhRunner) -> tuple[str, str]:
    """Corpo do PR (vazio se nulo) e `head.sha`, validados campo a campo."""
    data = json.loads(runner(["api", f"repos/{repo}/pulls/{pr}"]))
    if not isinstance(data, dict):
        raise ReadError("resposta do PR que não é objeto")
    body, head = data.get("body"), data.get("head")
    sha = head.get("sha") if isinstance(head, dict) else None
    if body is not None and not isinstance(body, str):
        raise ReadError("PR com 'body' que não é texto")
    if not isinstance(sha, str) or not _SHA.fullmatch(sha):
        raise ReadError("PR sem 'head.sha' válido")
    return body or "", sha


def _time(value: str) -> datetime:
    """Data ISO 8601 estrita (fuso de até 23:59); o valor nunca vai para a mensagem."""
    match = _ISO.fullmatch(value)
    if match is None or (match.group(1) and (int(match.group(1)) > 23 or int(match.group(2)) > 59)):
        raise ReadError("review com 'submitted_at' fora de ISO 8601")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ReadError("review com 'submitted_at' fora de ISO 8601") from None
    if parsed.tzinfo is None:
        raise ReadError("review com 'submitted_at' sem fuso")
    return parsed


def fetch_reviews(repo: str, pr: int, runner: GhRunner) -> list[Comment]:
    """Reviews enviados do PR, todos validados campo a campo antes de qualquer descarte.

    Só os ainda não enviados (`submitted_at` ausente ou nulo) são ignorados de saída; um
    review enviado com corpo vazio é validado e só então deixado de fora, como no G3.
    """
    comments: list[Comment] = []
    for page in _pages(runner, f"repos/{repo}/pulls/{pr}/reviews"):
        if not isinstance(page, list):
            raise ReadError("página de reviews que não é lista")
        for item in page:
            if not isinstance(item, dict):
                raise ReadError("review que não é objeto")
            submitted = item.get("submitted_at")
            if submitted is None:
                continue
            body, user, commit = item.get("body"), item.get("user"), item.get("commit_id")
            login = user.get("login") if isinstance(user, dict) else None
            if not isinstance(body, str):
                raise ReadError("review com 'body' que não é texto")
            if not isinstance(login, str) or not login.strip():
                raise ReadError("review sem 'user.login'")
            if not isinstance(commit, str) or not _SHA.fullmatch(commit):
                raise ReadError("review sem 'commit_id' válido")
            if not isinstance(submitted, str):
                raise ReadError("review com 'submitted_at' que não é texto")
            when = _time(submitted)
            if body:
                comments.append(Comment(login, when, body, commit))
    return comments


def configure_parser(parser: argparse.ArgumentParser) -> None:
    """Registra os argumentos do subcomando `merge-check`."""
    parser.add_argument("--repo", required=True, help="repositório no formato OWNER/NAME")
    parser.add_argument("--pr", required=True, type=int, help="número do PR")


def run(args: argparse.Namespace, runner: GhRunner = default_runner) -> int:
    """Imprime só o SHA liberado e devolve 0; 1 se bloqueado; 2 se uma leitura falhar.

    Em falha de leitura, o stderr diz só a etapa e o campo, nunca o valor recebido.
    """
    stage = "política"
    try:
        levels = fetch_levels(args.repo, runner)
        stage = "PR e checks"
        sha, labels, checks = fetch_state(args.repo, args.pr, runner)
        stage = "PR"
        pr_body, head = fetch_pr(args.repo, args.pr, runner)
        stage = "reviews"
        comments = fetch_reviews(args.repo, args.pr, runner)
        stage = "PR (releitura do head)"
        _, head_after = fetch_pr(args.repo, args.pr, runner)
    except ReadError as error:
        print(f"merge-check: falha ao ler {stage}: {error}", file=sys.stderr)
        return 2
    except (
        OSError,
        subprocess.CalledProcessError,
        LookupError,
        TypeError,
        AttributeError,
        ValueError,
    ) as error:
        print(f"merge-check: falha ao ler {stage} ({type(error).__name__})", file=sys.stderr)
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
