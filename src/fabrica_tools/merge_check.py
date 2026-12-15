"""Conferência do merge delegado (FR12): só libera o merge com G1-G4 provados no commit atual."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from datetime import datetime

from fabrica_tools import review_gate
from fabrica_tools.review_gate import Comment, GateResult, GhRunner, default_runner

GATES = ("G1", "G2", "G3", "G4")
KEYS = frozenset({"level", "delegated_owner", "checks"})
LOCAL = "check local"
POLICY_PATH = ".fabrica/policy.toml"
_SHA = re.compile(r"^[0-9a-fA-F]{40}$")
_PLACEHOLDER = re.compile(r"<[^<>]*>")
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-](\d{2}):(\d{2}))$")


class ReadError(Exception):
    """Dado lido do GitHub fora do formato; a mensagem nunca traz o valor recebido."""


@dataclass(frozen=True)
class Policy:
    """Política vigente lida do `.fabrica/policy.toml`; `error` diz por que ela não vale."""

    level: int
    delegated: bool
    required: dict[str, tuple[str, ...]]
    error: str | None = None


def _invalid(reason: str) -> Policy:
    return Policy(0, False, {}, reason)


def parse_policy(text: str) -> Policy:
    """Lê o TOML estrito: só `level` (0-3), `delegated_owner` (booleano) e `[checks]` G1-G4.

    O `tomllib` já recusa chave duplicada e sintaxe inválida. Aqui se recusa chave
    desconhecida ou ausente e tipo diferente do exato (`level = true` não é nível).
    Os motivos são textos fixos e nunca repetem valor lido.
    """
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return _invalid("policy.toml não é TOML válido (ou repete chave)")
    if set(data) != KEYS:
        return _invalid("policy.toml precisa ter exatamente level, delegated_owner e [checks]")
    level, delegated, checks = data["level"], data["delegated_owner"], data["checks"]
    if type(level) is not int or not 0 <= level <= 3:
        return _invalid("'level' tem de ser um inteiro de 0 a 3")
    if type(delegated) is not bool:
        return _invalid("'delegated_owner' tem de ser true ou false")
    if not isinstance(checks, dict) or set(checks) != set(GATES):
        return _invalid("'[checks]' precisa ter exatamente G1, G2, G3 e G4")
    required: dict[str, tuple[str, ...]] = {}
    for gate in GATES:
        names = checks[gate]
        if not isinstance(names, list) or not names:
            return _invalid(f"'checks.{gate}' tem de ser uma lista não vazia")
        if not all(isinstance(name, str) and name and name == name.strip() for name in names):
            return _invalid(f"'checks.{gate}' tem nome vazio, não textual ou com espaço nas pontas")
        required[gate] = tuple(names)
    return Policy(level, delegated, required)


def evaluate(
    policy: Policy,
    sha: str,
    labels: list[str],
    checks: list[tuple[str, bool]],
    review: GateResult,
) -> GateResult:
    """Decide se o merge delegado pode acontecer no commit `sha`.

    Os motivos são textos fixos: nunca repetem valor recebido (SHA, nome de check ou
    motivo do G3), para que a CLI possa imprimi-los sem vazar dados.
    """
    if not _SHA.fullmatch(sha):
        return GateResult(False, "SHA inválido")
    if policy.error:
        return GateResult(False, f"política inválida: {policy.error}")
    if not policy.delegated:
        return GateResult(False, "política vigente sem delegated_owner = true")
    if policy.level == 2 and "level-2" not in labels:
        return GateResult(False, "nível 2 exige o label level-2")
    if not review.ok:
        return GateResult(False, "G3: sem review cruzado aprovado no commit atual")
    for gate in GATES:
        names = policy.required.get(gate, ())
        if not names or any(_PLACEHOLDER.search(name) for name in names):
            return GateResult(False, f"política sem {gate} configurado")
        if LOCAL in names:
            return GateResult(False, f"{gate}: 'check local' ainda não é suportado (F-T16)")
        for name in names:
            results = [ok for check_name, ok in checks if check_name == name]
            if not results or not all(results):
                return GateResult(False, f"{gate}: check obrigatório ausente ou não aprovado")
    return GateResult(True, "merge liberado")


def _lower_sha(value: str) -> str:
    """SHA válido em minúsculas: o G3 compara `commit_id` e head como texto."""
    return value.lower() if _SHA.fullmatch(value) else value


def fetch_policy(repo: str, runner: GhRunner) -> Policy:
    """Política vigente: o `.fabrica/policy.toml` da branch padrão, nunca o do PR."""
    path = f"repos/{repo}/contents/{POLICY_PATH}"
    return parse_policy(runner(["api", "-H", "Accept: application/vnd.github.raw", path]))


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
    sha, labels = _lower_sha(raw_sha), [label["name"] for label in raw_labels]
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
    if "body" not in data:
        raise ReadError("PR sem o campo 'body'")
    body, head = data["body"], data.get("head")
    sha = head.get("sha") if isinstance(head, dict) else None
    if body is not None and not isinstance(body, str):
        raise ReadError("PR com 'body' que não é texto")
    if not isinstance(sha, str) or not _SHA.fullmatch(sha):
        raise ReadError("PR sem 'head.sha' válido")
    return body or "", sha.lower()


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
                comments.append(Comment(login, when, body, commit.lower()))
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
        policy = fetch_policy(args.repo, runner)
        stage = "PR e checks"
        sha, labels, checks = fetch_state(args.repo, args.pr, runner)
        stage = "PR"
        pr_body, head = fetch_pr(args.repo, args.pr, runner)
        stage = "reviews"
        comments = fetch_reviews(args.repo, args.pr, runner)
        stage = "PR (releitura do head)"
        body_after, head_after = fetch_pr(args.repo, args.pr, runner)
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
        RecursionError,
        ArithmeticError,
    ):
        print(f"merge-check: falha ao ler {stage}", file=sys.stderr)
        return 2
    review = review_gate.evaluate(pr_body, comments, sha)
    if not sha == head == head_after or pr_body != body_after:
        review = GateResult(False, "o head ou o corpo do PR mudou durante a conferência")
    result = evaluate(policy, sha, labels, checks, review)
    if not result.ok:
        print(f"merge-check: {result.reason}", file=sys.stderr)
        return 1
    print(sha)
    return 0
