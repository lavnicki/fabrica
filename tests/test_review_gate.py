import argparse
import json
import subprocess
from datetime import UTC, datetime, timedelta

import pytest

from fabrica_tools import review_gate
from fabrica_tools.review_gate import (
    Comment,
    GateResult,
    Identity,
    configure_parser,
    default_runner,
    evaluate,
    fetch,
    parse_identity,
    parse_status,
    run,
)

T0 = datetime(2026, 12, 13, 10, 0, tzinfo=UTC)
LATER = T0 + timedelta(hours=1)
LATEST = T0 + timedelta(hours=2)
HEAD = "sha-do-head-atual"
BUILDER_BODY = "Descrição\nBuilder: claude/sonnet-5\n"


def review(
    status: str = "APPROVED",
    reviewer: str | None = "codex/gpt-5",
    extra: str = "",
    at: datetime = LATER,
    sha: str | None = HEAD,
) -> Comment:
    lines = [f"REVIEW: {status}"]
    if reviewer is not None:
        lines.append(f"Reviewer: {reviewer}")
    lines.append("Cycle: 1")
    if extra:
        lines.append(extra)
    return Comment("octo-dono", at, "\n".join(lines), sha)


def test_approved_valid() -> None:
    result = evaluate(BUILDER_BODY, [review()], HEAD)
    assert result == GateResult(True, "review cruzado válido: codex/gpt-5 != claude/sonnet-5")


def test_approval_on_older_commit_not_counted() -> None:
    result = evaluate(BUILDER_BODY, [review(sha="sha-antigo")], HEAD)
    assert result == GateResult(False, "nenhum REVIEW no commit atual do PR (sha-do-)")


def test_loose_comment_without_commit_not_counted() -> None:
    assert not evaluate(BUILDER_BODY, [review(sha=None)], HEAD).ok


def test_review_dated_before_commit_still_counts_if_on_head() -> None:
    # Relógio de quem comitou adiantado: a data não decide, o commit sim.
    assert evaluate(BUILDER_BODY, [review(at=T0 - timedelta(hours=5))], HEAD).ok


def test_old_changes_requested_on_previous_commit_is_ignored() -> None:
    comments = [review("CHANGES_REQUESTED", at=LATEST, sha="sha-antigo"), review()]
    assert evaluate(BUILDER_BODY, comments, HEAD).ok


def test_same_executor_and_model() -> None:
    result = evaluate(BUILDER_BODY, [review(reviewer="claude/sonnet-5")], HEAD)
    assert result == GateResult(False, "revisor igual ao construtor (F-ADR-02)")


def test_case_insensitive_equality() -> None:
    assert not evaluate(BUILDER_BODY, [review(reviewer="CLAUDE/Sonnet-5")], HEAD).ok


def test_different_model_same_executor_ok() -> None:
    assert evaluate(BUILDER_BODY, [review(reviewer="claude/opus-5")], HEAD).ok


def test_different_executor_same_model_ok() -> None:
    assert evaluate(BUILDER_BODY, [review(reviewer="codex/sonnet-5")], HEAD).ok


def test_blocker_present() -> None:
    result = evaluate(BUILDER_BODY, [review(extra="- [Blocker] a.py:1 — x — y")], HEAD)
    assert result == GateResult(False, "review aprovado com [blocker] aberto")


def test_marker_absent() -> None:
    comment = Comment("octo-dono", LATER, "Reviewer: codex/gpt-5\nlooks good", HEAD)
    assert evaluate(BUILDER_BODY, [comment], HEAD).reason.startswith("nenhum REVIEW")
    assert evaluate(BUILDER_BODY, [], HEAD).ok is False


def test_template_line_is_not_a_status() -> None:
    assert parse_status("REVIEW: APPROVED | CHANGES_REQUESTED") is None
    comment = Comment(
        "octo-dono", LATER, "REVIEW: APPROVED | CHANGES_REQUESTED\nReviewer: a/b", HEAD
    )
    assert not evaluate(BUILDER_BODY, [comment], HEAD).ok


def test_parse_status_variants() -> None:
    assert parse_status("  review: approved  ") == "APPROVED"
    assert parse_status("x\nREVIEW: changes_requested") == "CHANGES_REQUESTED"
    assert parse_status("sem marcador") is None


def test_parse_identity_variants() -> None:
    assert parse_identity("  builder: a/b  ", "Builder") == Identity("a", "b")
    assert str(Identity("a", "b")) == "a/b"
    assert parse_identity("Builder: <executor>/<modelo>", "Builder") is None
    assert parse_identity("Builder: sem-barra", "Builder") is None
    assert parse_identity("Builder: <x>/<y>\nBuilder: a/b", "Builder") == Identity("a", "b")


def test_placeholder_builder_rejected() -> None:
    result = evaluate("Builder: <executor>/<modelo>", [review()], HEAD)
    assert result == GateResult(False, "PR sem 'Builder: <executor>/<modelo>' válido")


def test_reviewer_missing() -> None:
    result = evaluate(BUILDER_BODY, [review(reviewer=None)], HEAD)
    assert result == GateResult(False, "review sem 'Reviewer: <executor>/<modelo>' válido")


def test_later_changes_requested_fails() -> None:
    comments = [review(), review("CHANGES_REQUESTED", at=LATEST)]
    result = evaluate(BUILDER_BODY, comments, HEAD)
    assert result == GateResult(False, "o review mais recente pede mudanças")


def test_later_approval_after_changes_requested_ok() -> None:
    comments = [review("CHANGES_REQUESTED"), review(at=LATEST)]
    assert evaluate(BUILDER_BODY, comments, HEAD).ok


def test_latest_by_date_regardless_of_list_order() -> None:
    comments = [review("CHANGES_REQUESTED", at=LATEST), review()]
    assert not evaluate(BUILDER_BODY, comments, HEAD).ok


def test_tie_later_in_list_wins() -> None:
    assert not evaluate(BUILDER_BODY, [review(), review("CHANGES_REQUESTED")], HEAD).ok
    assert evaluate(BUILDER_BODY, [review("CHANGES_REQUESTED"), review()], HEAD).ok


def test_blocker_only_in_older_review_is_ignored() -> None:
    comments = [review(extra="[blocker]"), review(at=LATEST)]
    assert evaluate(BUILDER_BODY, comments, HEAD).ok


# --- gh ---------------------------------------------------------------------


def fake_runner(body: str | None = "Builder: claude/sonnet-5") -> review_gate.GhRunner:
    user = {"login": "octo-dono"}
    reviews = [
        [
            {
                "user": user,
                "submitted_at": "2026-12-13T11:00:00Z",
                "body": "REVIEW: APPROVED\nReviewer: codex/gpt-5",
                "commit_id": HEAD,
            },
            {"user": user, "submitted_at": "2026-12-13T12:10:00Z", "body": "", "commit_id": HEAD},
        ],
        [
            {"user": user, "submitted_at": None, "body": "pendente", "commit_id": HEAD},
            {"user": user, "submitted_at": "2026-12-13T12:00:00Z", "body": "ok"},
        ],
    ]

    def runner(args: list[str]) -> str:
        path = args[-1]
        if path.endswith("/pulls/7"):
            return json.dumps({"body": body, "head": {"sha": HEAD}})
        assert args[:3] == ["api", "--paginate", "--slurp"]
        assert path.endswith("/pulls/7/reviews")
        return json.dumps(reviews)

    return runner


def test_fetch_with_fake_runner() -> None:
    pr_body, comments, head_sha = fetch("octo/repo", 7, fake_runner())
    assert pr_body == "Builder: claude/sonnet-5"
    assert head_sha == HEAD
    assert [c.created_at.hour for c in comments] == [11, 12]
    assert [c.commit_id for c in comments] == [HEAD, None]
    assert comments[1].body == "ok"
    assert all(c.created_at.tzinfo is not None for c in comments)


def test_fetch_null_body_and_naive_timestamp() -> None:
    assert fetch("octo/repo", 7, fake_runner(None))[0] == ""
    assert review_gate._parse_time("2026-12-13T10:00:00").tzinfo == UTC


def test_review_body_counts_as_review() -> None:
    comments = [
        Comment("octo-dono", LATER, "REVIEW: APPROVED\nReviewer: codex/gpt-5", HEAD),
    ]
    assert evaluate(BUILDER_BODY, comments, HEAD).ok


def test_default_runner(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        assert kwargs["check"] is True
        return subprocess.CompletedProcess(cmd, 0, stdout="saida", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert default_runner(["api", "x"]) == "saida"
    assert calls == [["gh", "api", "x"]]


# --- CLI --------------------------------------------------------------------


def parse(*argv: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    configure_parser(parser)
    return parser.parse_args(argv)


def test_configure_parser_requires_args() -> None:
    args = parse("--repo", "octo/repo", "--pr", "7")
    assert (args.repo, args.pr) == ("octo/repo", 7)
    with pytest.raises(SystemExit):
        parse("--repo", "octo/repo")


def test_run_ok(capsys: pytest.CaptureFixture[str]) -> None:
    runner = fake_runner()
    assert run(parse("--repo", "octo/repo", "--pr", "7"), runner) == 0
    out = capsys.readouterr()
    assert "review cruzado válido" in out.out
    assert out.err == ""


def test_run_rejected(capsys: pytest.CaptureFixture[str]) -> None:
    runner = fake_runner("sem builder")
    assert run(parse("--repo", "octo/repo", "--pr", "7"), runner) == 1
    assert capsys.readouterr().err.startswith("review-gate: PR sem 'Builder")


def test_run_gh_failure(capsys: pytest.CaptureFixture[str]) -> None:
    def failing(args: list[str]) -> str:
        raise subprocess.CalledProcessError(1, ["gh", *args], output="segredo", stderr="token")

    assert run(parse("--repo", "octo/repo", "--pr", "7"), failing) == 2
    out = capsys.readouterr()
    assert out.err == "review-gate: falha ao consultar o GitHub\n"
    assert "segredo" not in out.out + out.err


def test_crlf_review_is_recognized() -> None:
    # Achado real (app-financas#2): o Codex no Windows gravou o parecer com CRLF.
    body = "REVIEW: APPROVED\r\nReviewer: codex/gpt-5\r\nCycle: 2\r\nFindings:\r\n"
    assert parse_status(body) == "APPROVED"
    assert parse_identity(body, "Reviewer") == Identity("codex", "gpt-5")
    comments = [
        review("CHANGES_REQUESTED"),
        Comment("octo-dono", LATEST, body, HEAD),
    ]
    assert evaluate("Builder: claude/sonnet-5\r\n", comments, HEAD).ok


def test_bare_cr_line_endings() -> None:
    assert parse_status("x\rREVIEW: CHANGES_REQUESTED\r") == "CHANGES_REQUESTED"
