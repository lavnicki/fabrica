import argparse
import json
import subprocess
from datetime import date
from typing import Any

import pytest

from fabrica_tools.collect_learnings import (
    Finding,
    PrInfo,
    Review,
    configure_parser,
    parse_review,
    pr_info,
    run,
    to_rows,
)

APPROVED = "REVIEW: APPROVED\nReviewer: codex/gpt-5\nCycle: 1\nFindings:\n"
CHANGES = (
    "REVIEW: CHANGES_REQUESTED\n"
    "Reviewer: codex/gpt-5\n"
    "Cycle: 2\n"
    "Findings:\n"
    "- [blocker] src/app.py:10 — falta validar entrada — validar com pydantic\n"
    "- [Minor] src/app.py:20 — nome confuso — renomear\n"
)
OFF_FORMAT = "Parece bom para mim, pode mergear."
PR = PrInfo(7, date(2026, 12, 10), "X-T1", "standard", "claude/sonnet-5")


def test_approved_without_findings() -> None:
    review = parse_review(APPROVED)
    assert review == Review("APPROVED", "codex/gpt-5", 1, ())
    assert to_rows("proj", PR, [review]) == []


def test_changes_requested_rows() -> None:
    review = parse_review(CHANGES)
    assert review is not None
    assert review.status == "CHANGES_REQUESTED"
    assert review.cycle == 2
    assert review.findings == (
        Finding("blocker", "src/app.py:10", "falta validar entrada", "validar com pydantic"),
        Finding("minor", "src/app.py:20", "nome confuso", "renomear"),
    )
    assert to_rows("proj", PR, [review]) == [
        "| 2026-12-10 | proj | X-T1 | standard | claude/sonnet-5 | codex/gpt-5 "
        "| src/app.py:10 — falta validar entrada | blocker | reviewer | — |",
        "| 2026-12-10 | proj | X-T1 | standard | claude/sonnet-5 | codex/gpt-5 "
        "| src/app.py:20 — nome confuso | minor | reviewer | — |",
    ]


def test_off_format_comment() -> None:
    assert parse_review(OFF_FORMAT) is None


def test_template_line_is_not_a_finding() -> None:
    body = "REVIEW: APPROVED\n- [blocker|major|minor] arquivo:linha — problema — como corrigir\n"
    review = parse_review(body)
    assert review is not None
    assert review.findings == ()


def test_finding_without_three_parts_is_kept() -> None:
    review = parse_review("REVIEW: CHANGES_REQUESTED\n- [major] só um texto solto\n")
    assert review is not None
    assert review.findings == (Finding("major", "só um texto solto", "", ""),)
    assert to_rows("p", PR, [review])[0].split(" | ")[6] == "só um texto solto"


def test_pipe_and_newline_escaping() -> None:
    finding = Finding("major", "a.py:1", "usa a | b\ncomo OU", "x")
    review = Review("CHANGES_REQUESTED", "c/m", None, (finding,))
    assert "a.py:1 — usa a \\| b como OU" in to_rows("p", PR, [review])[0]


def test_cycle_absent_and_reviewer_missing() -> None:
    review = parse_review("REVIEW: APPROVED\n")
    assert review == Review("APPROVED", "?", None, ())


def body_pr(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "number": 3,
        "title": "Algo sem task",
        "body": "Builder: claude/sonnet-5\n",
        "labels": [],
        "closed_at": "2026-12-10T12:00:00Z",
        "merged_at": "2026-12-10T12:00:00Z",
    }
    data.update(overrides)
    return data


def test_pr_info_task_in_body_and_tier_label() -> None:
    info = pr_info(
        body_pr(
            body="Task: F-T9\nBuilder: claude/sonnet-5",
            title="Y-T2 titulo",
            labels=[{"name": "bug"}, {"name": "tier:light"}],
        )
    )
    assert info == PrInfo(3, date(2026, 12, 10), "F-T9", "light", "claude/sonnet-5")


def test_pr_info_task_from_title() -> None:
    assert pr_info(body_pr(title="F-T11: coletor")).task == "F-T11"


def test_pr_info_defaults() -> None:
    info = pr_info(body_pr(title="", body=None, labels=None))
    assert (info.task, info.tier, info.builder) == ("?", "?", "?")


def test_pr_info_no_tier_label_and_placeholder_builder() -> None:
    info = pr_info(body_pr(body="Builder: <executor>/<modelo>", labels=[{"name": "bug"}]))
    assert (info.tier, info.builder) == ("?", "?")


def make_runner(
    prs: list[dict[str, Any]], reviews: dict[int, list[dict[str, Any]]], comments: dict[int, Any]
) -> Any:
    def runner(args: list[str]) -> str:
        assert args[:3] == ["api", "--paginate", "--slurp"]
        path = args[3]
        if path == "repos/o/proj/pulls?state=closed&per_page=100":
            return json.dumps([prs[:1], prs[1:]])
        number = int(path.split("/")[4])
        if path.endswith("/reviews"):
            return json.dumps([reviews.get(number, [])])
        assert path.endswith("/comments")
        return json.dumps([comments.get(number, [])])

    return runner


def sample_runner() -> Any:
    prs = [
        body_pr(number=1, title="F-T1 ok", labels=[{"name": "tier:standard"}]),
        body_pr(number=2, merged_at=None),
        body_pr(number=3, closed_at="2026-11-01T00:00:00Z"),
    ]
    return make_runner(
        prs,
        {1: [{"body": CHANGES}, {"body": None}]},
        {1: [{"body": OFF_FORMAT}, {"body": APPROVED}], 2: [{"body": CHANGES}]},
    )


def args_for(since: str = "2026-12-01") -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    configure_parser(parser)
    return parser.parse_args(["--repo", "o/proj", "--since", since])


def test_run_prints_rows(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(args_for(), sample_runner()) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("| Data | Projeto | Task |")
    assert lines[1].startswith("|---|")
    assert len(lines) == 4
    assert lines[2].startswith("| 2026-12-10 | proj | F-T1 | standard | claude/sonnet-5 |")


def test_run_no_rows(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(args_for("2026-12-11"), sample_runner()) == 0
    assert capsys.readouterr().out == "collect-learnings: nenhum achado desde 2026-12-11\n"


def test_run_gh_failure(capsys: pytest.CaptureFixture[str]) -> None:
    def failing(args: list[str]) -> str:
        raise subprocess.CalledProcessError(1, ["gh", *args])

    assert run(args_for(), failing) == 2
    assert "falha ao consultar o GitHub" in capsys.readouterr().err


def test_since_invalid() -> None:
    parser = argparse.ArgumentParser()
    configure_parser(parser)
    with pytest.raises(SystemExit):
        parser.parse_args(["--repo", "o/p", "--since", "ontem"])
