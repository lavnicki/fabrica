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
BUILDER_BODY = "Descrição\nBuilder: claude/sonnet-5\n"


def review(
    status: str = "APPROVED",
    reviewer: str | None = "codex/gpt-5",
    extra: str = "",
    at: datetime = LATER,
) -> Comment:
    lines = [f"REVIEW: {status}"]
    if reviewer is not None:
        lines.append(f"Reviewer: {reviewer}")
    lines.append("Cycle: 1")
    if extra:
        lines.append(extra)
    return Comment("octo-dono", at, "\n".join(lines))


def test_approved_valid() -> None:
    result = evaluate(BUILDER_BODY, [review()], T0)
    assert result == GateResult(True, "review cruzado válido: codex/gpt-5 != claude/sonnet-5")


def test_approval_before_last_commit() -> None:
    result = evaluate(BUILDER_BODY, [review(at=T0 - timedelta(minutes=1))], T0)
    assert result == GateResult(False, "nenhum REVIEW depois do último commit")


def test_review_exactly_at_last_commit_not_counted() -> None:
    assert not evaluate(BUILDER_BODY, [review(at=T0)], T0).ok


def test_same_executor_and_model() -> None:
    result = evaluate(BUILDER_BODY, [review(reviewer="claude/sonnet-5")], T0)
    assert result == GateResult(False, "revisor igual ao construtor (F-ADR-02)")


def test_case_insensitive_equality() -> None:
    assert not evaluate(BUILDER_BODY, [review(reviewer="CLAUDE/Sonnet-5")], T0).ok


def test_different_model_same_executor_ok() -> None:
    assert evaluate(BUILDER_BODY, [review(reviewer="claude/opus-5")], T0).ok


def test_different_executor_same_model_ok() -> None:
    assert evaluate(BUILDER_BODY, [review(reviewer="codex/sonnet-5")], T0).ok


def test_blocker_present() -> None:
    result = evaluate(BUILDER_BODY, [review(extra="- [Blocker] a.py:1 — x — y")], T0)
    assert result == GateResult(False, "review aprovado com [blocker] aberto")


def test_marker_absent() -> None:
    comment = Comment("octo-dono", LATER, "Reviewer: codex/gpt-5\nlooks good")
    assert evaluate(BUILDER_BODY, [comment], T0).reason == "nenhum REVIEW depois do último commit"
    assert evaluate(BUILDER_BODY, [], T0).ok is False


def test_template_line_is_not_a_status() -> None:
    assert parse_status("REVIEW: APPROVED | CHANGES_REQUESTED") is None
    comment = Comment("octo-dono", LATER, "REVIEW: APPROVED | CHANGES_REQUESTED\nReviewer: a/b")
    assert not evaluate(BUILDER_BODY, [comment], T0).ok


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
    result = evaluate("Builder: <executor>/<modelo>", [review()], T0)
    assert result == GateResult(False, "PR sem 'Builder: <executor>/<modelo>' válido")


def test_reviewer_missing() -> None:
    result = evaluate(BUILDER_BODY, [review(reviewer=None)], T0)
    assert result == GateResult(False, "review sem 'Reviewer: <executor>/<modelo>' válido")


def test_later_changes_requested_fails() -> None:
    comments = [review(), review("CHANGES_REQUESTED", at=LATEST)]
    result = evaluate(BUILDER_BODY, comments, T0)
    assert result == GateResult(False, "o review mais recente pede mudanças")


def test_later_approval_after_changes_requested_ok() -> None:
    comments = [review("CHANGES_REQUESTED"), review(at=LATEST)]
    assert evaluate(BUILDER_BODY, comments, T0).ok


def test_latest_by_date_regardless_of_list_order() -> None:
    comments = [review("CHANGES_REQUESTED", at=LATEST), review()]
    assert not evaluate(BUILDER_BODY, comments, T0).ok


def test_tie_later_in_list_wins() -> None:
    assert not evaluate(BUILDER_BODY, [review(), review("CHANGES_REQUESTED")], T0).ok
    assert evaluate(BUILDER_BODY, [review("CHANGES_REQUESTED"), review()], T0).ok


def test_blocker_only_in_older_review_is_ignored() -> None:
    comments = [review(extra="[blocker]"), review(at=LATEST)]
    assert evaluate(BUILDER_BODY, comments, T0).ok


# --- gh ---------------------------------------------------------------------


def fake_runner(body: str | None = "Builder: claude/sonnet-5") -> review_gate.GhRunner:
    issue_comments = [
        [
            {
                "user": {"login": "octo-dono"},
                "created_at": "2026-12-13T11:00:00Z",
                "body": "REVIEW: APPROVED\nReviewer: codex/gpt-5",
            }
        ],
        [{"user": {"login": "octo-dono"}, "created_at": "2026-12-13T11:30:00Z", "body": None}],
    ]
    reviews = [
        [
            {"user": {"login": "octo-dono"}, "submitted_at": "2026-12-13T12:00:00Z", "body": "ok"},
            {"user": {"login": "octo-dono"}, "submitted_at": "2026-12-13T12:10:00Z", "body": ""},
            {"user": {"login": "octo-dono"}, "submitted_at": None, "body": "pendente"},
        ]
    ]
    commits = [
        [{"commit": {"committer": {"date": "2026-12-13T09:00:00Z"}}}],
        [{"commit": {"committer": {"date": "2026-12-13T10:00:00Z"}}}],
    ]

    def runner(args: list[str]) -> str:
        path = args[-1]
        if path.endswith("/pulls/7"):
            return json.dumps({"body": body})
        assert args[:3] == ["api", "--paginate", "--slurp"]
        if path.endswith("/issues/7/comments"):
            return json.dumps(issue_comments)
        if path.endswith("/pulls/7/reviews"):
            return json.dumps(reviews)
        assert path.endswith("/pulls/7/commits")
        return json.dumps(commits)

    return runner


def test_fetch_with_fake_runner() -> None:
    pr_body, comments, last_commit_at = fetch("octo/repo", 7, fake_runner())
    assert pr_body == "Builder: claude/sonnet-5"
    assert last_commit_at == T0
    assert [c.created_at.hour for c in comments] == [11, 11, 12]
    assert comments[1].body == ""
    assert comments[2].body == "ok"
    assert all(c.created_at.tzinfo is not None for c in comments)


def test_fetch_null_body_and_naive_timestamp() -> None:
    assert fetch("octo/repo", 7, fake_runner(None))[0] == ""
    assert review_gate._parse_time("2026-12-13T10:00:00").tzinfo == UTC


def test_review_body_counts_as_review() -> None:
    comments = [
        Comment("octo-dono", LATER, "REVIEW: APPROVED\nReviewer: codex/gpt-5"),
    ]
    assert evaluate(BUILDER_BODY, comments, T0).ok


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
