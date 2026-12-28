import re
import subprocess
import time
from pathlib import Path

import pytest

from fabrica_tools.cli import main
from fabrica_tools.scan_sensitive import (
    Finding,
    _emails,
    load_allowlist,
    luhn_valid,
    run_cli,
    scan,
)

# Montado por concatenação: o G2 roda neste repositório, e os endereços dos casos de borda
# não entram na allowlist (F-T24).
AT = "@"

# Dados FICTÍCIOS: listados em config/sensitive_allowlist.txt para o scanner ignorá-los.
CPF = "123.456.789-09"
CNPJ = "12.345.678/0001-95"
PAN = "4111 1111 1111 1111"
PAN_HYPHEN = "4111-1111-1111-1111"
EMAIL = "joao.silva@empresa.com.br"


def make_luhn(prefix: str, length: int) -> str:
    """Completa `prefix` com zeros e um dígito verificador para obter `length` dígitos válidos."""
    body = prefix + "0" * (length - len(prefix) - 1)
    for check in range(10):
        candidate = f"{body}{check}"
        if luhn_valid(candidate):
            return candidate
    raise AssertionError("inalcançável")


def kinds(text: str, allowlist: set[str] | None = None) -> list[str]:
    return [f.kind for f in scan({"a.txt": text}, allowlist or set())]


def test_detects_cpf() -> None:
    assert scan({"a.txt": f"cpf: {CPF}"}, set()) == [Finding("a.txt", 1, "cpf")]


def test_detects_cnpj() -> None:
    assert scan({"a.txt": f"x\n{CNPJ}"}, set()) == [Finding("a.txt", 2, "cnpj")]


def test_detects_email() -> None:
    assert kinds(f"contato {EMAIL}") == ["email"]


@pytest.mark.parametrize("card", [PAN, PAN_HYPHEN, "4111111111111111"])
def test_detects_card_with_separators(card: str) -> None:
    assert kinds(f"cartao {card} fim") == ["card"]


@pytest.mark.parametrize("length", [13, 16, 19])
def test_card_lengths_accepted(length: int) -> None:
    assert kinds(make_luhn("99", length)) == ["card"]


@pytest.mark.parametrize("length", [12, 20])
def test_digit_runs_out_of_range_not_flagged(length: int) -> None:
    assert kinds(make_luhn("4", length)) == []


def test_invalid_luhn_not_flagged() -> None:
    valid = make_luhn("4", 16)
    wrong = valid[:-1] + str((int(valid[-1]) + 1) % 10)
    assert not luhn_valid(wrong)
    assert kinds(wrong) == []


def test_cpf_and_cnpj_not_reported_as_card() -> None:
    assert kinds(CPF) == ["cpf"]
    assert kinds(CNPJ) == ["cnpj"]


@pytest.mark.parametrize(
    "email",
    [
        "a@example.com",
        "a@example.org",
        "a@mail.example.com",
        "a@sub.mail.example.org",
        "a@EXAMPLE.COM",
        "A.B+tag@Example.Org",
    ],
)
def test_example_emails_allowed(email: str) -> None:
    assert kinds(email) == []


@pytest.mark.parametrize(
    "email", [f"a{AT}notexample.com", f"a{AT}example.com.br", f"a{AT}example.net"]
)
def test_lookalike_domains_flagged(email: str) -> None:
    assert kinds(email) == ["email"]


@pytest.mark.parametrize(
    ("line", "flagged"),
    [
        (f"contato: joao.silva+x{AT}empresa.com.br", True),
        (f"xx-a.b{AT}exemplo.com", True),
        (f"(a{AT}b.co)", True),
        (f"a{AT}example.com e b{AT}example.org", False),
        (f"a{AT}example.org+b{AT}host.invalid", True),  # o 2º começa onde o 1º (permitido) acaba
        (
            f"a{AT}b{AT}empresa.com",
            True,
        ),  # o 1º `@` não casa (domínio sem ponto); o `finditer` retoma e acha o 2º
        (f"x{AT}nada a{AT}{AT}empresa.com", False),
        (f"x{AT}nada b{AT}empresa.com", True),
    ],
)
def test_email_starts_at_run_boundary(line: str, flagged: bool) -> None:
    assert [f.kind for f in scan({"f": line}, set())] == (["email"] if flagged else [])


@pytest.mark.parametrize(
    "line",
    [
        f"a{AT}example.org+b{AT}host.invalid",
        f"a{AT}b{AT}empresa.com x.y{AT}z.co",
        f"{AT}{AT}a{AT}{AT}b.cc{AT}d.ee",
        f"u{AT}d.c u{AT}d.cc.c-v{AT}e.ff",
        f"a{AT}b.cc.dd{AT}e.ff",
        f"--{AT}--.aa+{AT}b.cc",
    ],
)
def test_email_domains_match_direct_regex(line: str) -> None:
    direct = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
    assert list(_emails(line)) == [(m.group(), m.group(1)) for m in direct.finditer(line)]


@pytest.mark.parametrize(("unit", "times"), [("A", 300_000), ("a.", 150_000), ("9-", 150_000)])
def test_long_line_without_at_is_linear(unit: str, times: int) -> None:
    line = f"//# sourceMappingURL=data:;base64,{unit * times}"
    started = time.perf_counter()
    assert scan({"bundle.js": line}, set()) == []
    assert time.perf_counter() - started < 3


def test_long_line_with_real_email_at_end() -> None:
    line = "x" * 300_000 + f" fulano{AT}empresa.com"
    started = time.perf_counter()
    assert [f.kind for f in scan({"f": line}, set())] == ["email"]
    assert time.perf_counter() - started < 3


def test_email_mix_flags_only_real_one() -> None:
    assert kinds(f"a@example.com e {EMAIL}") == ["email"]


OTHER_CPF = "987.654.321" + "-00"


def test_allowlist_covers_only_the_listed_string() -> None:
    text = f"{CPF} ok\n{CPF} e {OTHER_CPF}"
    assert scan({"a.txt": text}, {CPF}) == [Finding("a.txt", 2, "cpf")]
    assert kinds(f"{CPF} ok", {"ok"}) == ["cpf"]  # a word next to the value does not free it


@pytest.mark.parametrize(
    ("address", "flagged"),
    [
        ("teste{AT}exemplo.test", False),
        ("teste{AT}exemplo.test.invalid", True),
        ("teste{AT}sub.exemplo.test", True),
        ("teste{AT}Exemplo.test", True),  # another letter case is another entry
        ("teste{AT}exemplo.test e fulano{AT}empresa.com", True),
        ("fulano{AT}empresa.com e teste{AT}exemplo.test", True),
        ("um{AT}exemplo.test, dois{AT}exemplo.test", False),
    ],
)
def test_allowed_domain_is_exact_and_the_rest_of_the_line_is_scanned(
    address: str, flagged: bool
) -> None:
    line = address.format(AT=AT)
    assert kinds(line, {f"{AT}exemplo.test"}) == (["email"] if flagged else [])


def test_removing_one_entry_does_not_create_a_match_for_another() -> None:
    filler = "x" * 30
    assert kinds(f"{CPF}({filler})", {filler, f"{CPF}( )"}) == ["cpf"]


def test_overlapping_entries_are_removed_and_the_rest_is_scanned() -> None:
    assert kinds(f"a b c {CPF}", {"a b", "b c"}) == ["cpf"]
    assert kinds(f"a {CPF} b", {f"a {CPF}", f"{CPF} b"}) == []
    twice = f"{CPF} / {CPF} / {CPF}"  # the same entry, overlapping itself
    assert kinds(twice, {f"{CPF} / {CPF}"}) == []


def test_allowed_address_is_exact() -> None:
    allowed = {f"joao{AT}empresa.com"}
    assert kinds(f"joao{AT}empresa.com", allowed) == []
    assert kinds(f"ana.joao{AT}empresa.com", allowed) == ["email"]
    assert kinds(f"joao{AT}empresa.com.br", allowed) == ["email"]


def test_allowed_domain_does_not_free_other_kinds() -> None:
    assert kinds(f"a{AT}exemplo.test {CPF}", {f"{AT}exemplo.test"}) == ["cpf"]


def test_allowed_digits_inside_a_longer_number_stay() -> None:
    longer = make_luhn("4111111111111111", 19)
    assert kinds(longer, {"4111111111111111"}) == ["card"]


def test_multiple_kinds_on_one_line_reported_once_each() -> None:
    line = f"{CPF} {CPF} {CNPJ} | {PAN} | {EMAIL} {EMAIL}"
    assert kinds(line) == ["card", "cnpj", "cpf", "email"]


def test_results_sorted_by_path_line_kind() -> None:
    files = {"b.txt": f"{CPF}", "a.txt": f"x\n{EMAIL} {CPF}\n{CNPJ}"}
    assert scan(files, set()) == [
        Finding("a.txt", 2, "cpf"),
        Finding("a.txt", 2, "email"),
        Finding("a.txt", 3, "cnpj"),
        Finding("b.txt", 1, "cpf"),
    ]


def test_clean_text_has_no_findings() -> None:
    assert scan({"a.txt": "nada aqui\n\n123 456"}, set()) == []


def test_load_allowlist_parses_comments_and_blanks(tmp_path: Path) -> None:
    path = tmp_path / "allow.txt"
    path.write_text("# comentário\n\n  um  \ndois\n   \n#tres\n", encoding="utf-8")
    assert load_allowlist(path) == {"um", "dois"}


def test_load_allowlist_missing_file_is_empty(tmp_path: Path) -> None:
    assert load_allowlist(tmp_path / "nao-existe.txt") == set()


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def make_repo(tmp_path: Path, files: dict[str, bytes]) -> Path:
    git(tmp_path, "init", "-q")
    for name, data in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(data)
    git(tmp_path, "add", "-A")
    return tmp_path


def test_cli_clean_repo_returns_0(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = make_repo(tmp_path, {"a.txt": b"tudo limpo\n"})
    assert run_cli(None, repo) == 0
    assert "nenhum dado sensível encontrado" in capsys.readouterr().out


def test_cli_finding_returns_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = make_repo(tmp_path, {"a.txt": b"ok\n", "d.txt": f"x\n{CPF}\n".encode()})
    assert run_cli(None, repo) == 1
    captured = capsys.readouterr()
    assert "d.txt:2 cpf" in captured.out
    assert "scan-sensitive: 1 achado(s)" in captured.err


def test_cli_default_allowlist_in_cwd(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path,
        {"d.txt": f"{CPF}\n".encode(), "config/sensitive_allowlist.txt": f"{CPF}\n".encode()},
    )
    assert run_cli(None, repo) == 0


def test_cli_explicit_allowlist(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, {"d.txt": f"{CPF}\n".encode()})
    allow = tmp_path / "outside.txt"
    allow.write_text(CPF, encoding="utf-8")
    assert run_cli(allow, repo) == 0


def test_cli_skips_binary_and_non_utf8(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path,
        {
            "bin.dat": b"\x00\x01" + CPF.encode(),
            "latin.txt": b"\xe9\xe8 " + CPF.encode(),
        },
    )
    assert run_cli(None, repo) == 0


def test_cli_skips_tracked_file_missing_on_disk(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, {"gone.txt": f"{CPF}\n".encode()})
    (repo / "gone.txt").unlink()
    assert run_cli(None, repo) == 0


def test_main_wires_scan_sensitive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = make_repo(tmp_path, {"d.txt": f"{CPF}\n".encode()})
    monkeypatch.chdir(repo)
    assert main(["scan-sensitive"]) == 1
    assert "d.txt:1 cpf" in capsys.readouterr().out
    allow = repo / "allow.txt"
    allow.write_text(CPF, encoding="utf-8")
    assert main(["scan-sensitive", "--allowlist", str(allow)]) == 0
