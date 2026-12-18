from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import pytest

from fabrica_tools import pr_size
from fabrica_tools.pr_size import DEFAULT_EXCLUDES, configure_parser, count_lines, matches, run


def _args(*argv: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    configure_parser(parser)
    return parser.parse_args(argv)


def _fake(numstat: str) -> pr_size.Callable[[str, Path], str]:
    return lambda _base, _cwd: numstat


def test_exatamente_400_passa(capsys: pytest.CaptureFixture[str]) -> None:
    code = run(_args("--base", "main"), numstat_fn=_fake("300\t100\tsrc/a.py\n"))
    captured = capsys.readouterr()
    assert code == 0
    assert "pr_size: 400 linhas (máx 400)" in captured.out
    assert captured.err == ""


def test_401_falha(capsys: pytest.CaptureFixture[str]) -> None:
    code = run(_args("--base", "main"), numstat_fn=_fake("300\t101\tsrc/a.py\n"))
    captured = capsys.readouterr()
    assert code == 1
    assert "pr_size: 401 linhas (máx 400)" in captured.out
    assert "PR grande demais: quebre a tarefa (F-ADR-04)" in captured.err


def test_max_customizado(capsys: pytest.CaptureFixture[str]) -> None:
    code = run(_args("--base", "main", "--max", "5"), numstat_fn=_fake("3\t3\tx.py\n"))
    assert code == 1
    assert "(máx 5)" in capsys.readouterr().out


@pytest.mark.parametrize(
    "path",
    [
        "poetry.lock",
        "sub/dir/poetry.lock",
        "uv.lock",
        "tests/fixtures/x/y.json",
        "logo.svg",
        "a/b/icon.svg",
        "db/migrations/0001_snapshot.sql",
    ],
)
def test_exclusoes_padrao(path: str) -> None:
    assert count_lines(f"10\t5\t{path}\n", DEFAULT_EXCLUDES) == 0


def test_nao_excluido_conta() -> None:
    assert count_lines("10\t5\tsrc/app.py\n", DEFAULT_EXCLUDES) == 15


def test_matches_sem_prefixo_globstar() -> None:
    assert not matches("logo.svg", "src/*.svg")


def test_exclude_adiciona_aos_padroes(capsys: pytest.CaptureFixture[str]) -> None:
    numstat = "10\t0\tdocs/a.md\n10\t0\tuv.lock\n10\t0\tsrc/a.py\n"
    args = _args(
        "--base", "main", "--max", "10", "--exclude", "docs/*", "--exclude", "src/vendor/**"
    )
    assert args.exclude == ["docs/*", "src/vendor/**"]
    assert run(args, numstat_fn=_fake(numstat)) == 0
    out = capsys.readouterr().out
    assert "pr_size: exclusões do produto: docs/*, src/vendor/**" in out
    assert "pr_size: 10 linhas (máx 10)" in out
    assert count_lines(numstat, [*DEFAULT_EXCLUDES, "docs/*"]) == 10


def test_exclude_vendor_tira_so_o_diretorio() -> None:
    numstat = "5000\t0\tsrc/app/static/vendor/w.js\n30\t0\tsrc/app/static/c.js\n"
    args = _args("--base", "main", "--max", "40", "--exclude", "src/app/static/vendor/**")
    assert run(args, numstat_fn=_fake(numstat)) == 0


@pytest.mark.parametrize(
    "pattern",
    [
        "",
        " src/x/**",
        "src/x/** ",
        "**",
        "**/*.js",
        "*.py",
        "*/vendor/**",
        "src",
        "/x/**",
        "./x/**",
        "../x/**",
        "s?c/x/**",
        "[s]rc/x/**",
    ],
)
def test_exclude_amplo_recusado(pattern: str, capsys: pytest.CaptureFixture[str]) -> None:
    calls: list[str] = []

    def fake(base: str, _cwd: Path) -> str:
        calls.append(base)
        return "1\t0\tsrc/a.py\n"

    assert run(_args("--base", "main", "--exclude", pattern), numstat_fn=fake) == 2
    assert calls == []
    err = capsys.readouterr().err
    assert "exclusão inválida" in err
    assert "(F-ADR-04)" in err


def test_exclude_invalido_entre_validos(capsys: pytest.CaptureFixture[str]) -> None:
    calls: list[str] = []

    def fake(base: str, _cwd: Path) -> str:
        calls.append(base)
        return ""

    args = _args(
        "--base",
        "main",
        "--exclude",
        "src/vendor/**",
        "--exclude",
        "**/*.js",
        "--exclude",
        "lib/vendor/**",
    )
    assert run(args, numstat_fn=fake) == 2
    assert calls == []
    assert "'**/*.js'" in capsys.readouterr().err


def test_exclude_com_hifen_e_so_espacos_pelo_formato_da_action() -> None:
    parser = argparse.ArgumentParser()
    configure_parser(parser)
    args = parser.parse_args(["--base", "main", "--exclude=-x/vendor/**", "--exclude=   "])
    assert args.exclude == ["-x/vendor/**", "   "]
    assert run(args, numstat_fn=_fake("")) == 2


def test_exclude_padrao_none() -> None:
    assert _args("--base", "main").exclude is None


def test_binarios_ignorados() -> None:
    assert count_lines("-\t-\timg.png\n7\t3\ta.py\n", []) == 10


def test_linhas_vazias_ignoradas() -> None:
    assert count_lines("\n1\t1\ta.py\n\n", []) == 2


def test_renomeacao_com_chaves_usa_caminho_novo() -> None:
    assert count_lines("4\t4\tsrc/{a.py => b.svg}\n", DEFAULT_EXCLUDES) == 0
    assert count_lines("4\t4\tsrc/{a.svg => b.py}\n", DEFAULT_EXCLUDES) == 8
    assert count_lines("1\t1\tsrc/{ => sub}/f.lock\n", DEFAULT_EXCLUDES) == 0
    assert count_lines("1\t1\tsrc/{old => }/f.py\n", DEFAULT_EXCLUDES) == 2


def test_renomeacao_simples_usa_caminho_novo() -> None:
    assert count_lines("2\t2\told.py => new.lock\n", DEFAULT_EXCLUDES) == 0
    assert count_lines("2\t2\told.lock => new.py\n", DEFAULT_EXCLUDES) == 4


@pytest.mark.parametrize("line", ["1\t2", "1\t2\ta\tb", "abc"])
def test_linha_malformada(line: str) -> None:
    with pytest.raises(ValueError, match="malformada"):
        count_lines(line, [])


def test_contagem_nao_numerica() -> None:
    with pytest.raises(ValueError, match="não numérica"):
        count_lines("x\t1\ta.py", [])


def _git(cwd: Path, *argv: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *argv],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


def test_git_numstat_em_repo_real(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q", "-b", "base")
    (tmp_path / "a.txt").write_text("um\n", encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "base")
    _git(tmp_path, "checkout", "-q", "-b", "feature")
    (tmp_path / "a.txt").write_text("um\ndois\ntres\n", encoding="utf-8")
    (tmp_path / "uv.lock").write_text("x\ny\n", encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "feature")

    numstat = pr_size.git_numstat("base", tmp_path)
    assert "2\t0\ta.txt" in numstat
    assert count_lines(numstat, DEFAULT_EXCLUDES) == 2
    assert run(_args("--base", "base"), cwd=tmp_path) == 0


def test_run_cwd_padrao(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    seen: list[Path] = []

    def fake(_base: str, cwd: Path) -> str:
        seen.append(cwd)
        return ""

    assert run(_args("--base", "main"), numstat_fn=fake) == 0
    assert seen == [Path.cwd()]
