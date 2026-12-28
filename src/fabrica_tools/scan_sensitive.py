"""Scanner de dados sensíveis (gate G2): CPF, CNPJ, cartão de crédito e e-mail real."""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

Kind = Literal["cpf", "cnpj", "card", "email"]

DEFAULT_ALLOWLIST = "config/sensitive_allowlist.txt"
_BINARY_PROBE_BYTES = 8192
_ALLOWED_EMAIL_DOMAINS = ("example.com", "example.org")

_CPF = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")
_CNPJ = re.compile(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}")
_CARD = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
_EMAIL_LOCAL = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._%+-")
_EMAIL_DOMAIN = re.compile(r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


@dataclass(frozen=True)
class Finding:
    """Um achado: arquivo, linha (a partir de 1) e tipo de dado."""

    path: str
    line: int
    kind: Kind


def luhn_valid(digits: str) -> bool:
    """Valida a soma de verificação de Luhn de uma string só com dígitos."""
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char)
        if index % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def _has_card(line: str) -> bool:
    for match in _CARD.finditer(line):
        digits = re.sub(r"[ -]", "", match.group())
        if 13 <= len(digits) <= 19 and luhn_valid(digits):
            return True
    return False


def _email_is_real(domain: str) -> bool:
    lowered = domain.lower()
    return not any(
        lowered == allowed or lowered.endswith(f".{allowed}") for allowed in _ALLOWED_EMAIL_DOMAINS
    )


def _emails(line: str) -> Iterator[tuple[str, str]]:
    """(address, domain) of each e-mail in the line.

    The same ones `[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\\.[A-Za-z]{2,})` would find with `finditer`.

    The direct regex restarts at each position of a sequence without `@` and rereads the whole
    sequence: quadratic time on a long line (e.g. a base64 sourcemap of 600 thousand characters,
    F-T23). Here each `@` is visited once: the local part is the sequence of allowed characters
    right before it, cut at the end of the previous finding (`finditer` resumes there, so an
    address glued to the end of an allowed one is also found), and the domain matches from the `@`.
    """
    resume = 0
    at = line.find("@")
    while at != -1:
        start = at
        while start > resume and line[start - 1] in _EMAIL_LOCAL:
            start -= 1
        domain = _EMAIL_DOMAIN.match(line, at + 1) if start < at else None
        if domain is not None:
            yield line[start : domain.end()], domain.group()
            resume = domain.end()
            at = line.find("@", resume)
        else:
            at = line.find("@", at + 1)


def _has_real_email(line: str, allowlist: set[str]) -> bool:
    """An `@domain` entry only covers that exact domain; one with a local part, that address."""
    return any(
        _email_is_real(domain) and address not in allowlist and f"@{domain}" not in allowlist
        for address, domain in _emails(line)
    )


def _without_allowed(line: str, allowlist: set[str]) -> str:
    """The line without the allowed strings; a space in their place keeps the neighbors apart.

    Every entry is looked up in the original line, so removing one never creates a match for
    another; the lookahead also finds occurrences that overlap. An entry glued to another letter
    or digit is part of a longer value and stays.
    """
    spans = sorted(
        match.span(1)
        for entry in allowlist
        if entry in line
        for match in re.finditer(rf"(?<![^\W_])(?=({re.escape(entry)})(?![^\W_]))", line)
    )
    kept: list[str] = []
    end = 0
    for start, stop in spans:
        if start >= end:
            kept.append(line[end:start])
        end = max(end, stop)
    return " ".join([*kept, line[end:]])


def _kinds_in_line(line: str, allowlist: set[str]) -> list[Kind]:
    kinds: list[Kind] = []
    has_email = _has_real_email(line, allowlist)
    line = _without_allowed(line, {e for e in allowlist if "@" not in e})
    if _CPF.search(line):
        kinds.append("cpf")
    if _CNPJ.search(line):
        kinds.append("cnpj")
    if _has_card(line):
        kinds.append("card")
    if has_email:
        kinds.append("email")
    return kinds


def scan(files: dict[str, str], allowlist: set[str]) -> list[Finding]:
    """Looks for sensitive data; only the allowlist string is ignored, not the rest of the line."""
    findings: list[Finding] = []
    for path, content in files.items():
        for number, line in enumerate(content.splitlines(), start=1):
            findings.extend(Finding(path, number, kind) for kind in _kinds_in_line(line, allowlist))
    return sorted(findings, key=lambda f: (f.path, f.line, f.kind))


def load_allowlist(path: Path) -> set[str]:
    """Lê a allowlist: uma string por linha; vazias e iniciadas por `#` são ignoradas."""
    if not path.is_file():
        return set()
    entries: set[str] = set()
    for raw in path.read_text(encoding="utf-8").splitlines():
        entry = raw.strip()
        if entry and not entry.startswith("#"):
            entries.add(entry)
    return entries


def _read_text(path: Path) -> str | None:
    """Devolve o texto do arquivo ou None se ausente, binário ou não UTF-8."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data[:_BINARY_PROBE_BYTES]:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _tracked_files(cwd: Path) -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],  # noqa: S607
        cwd=cwd,
        check=True,
        capture_output=True,
    )
    return [name for name in result.stdout.decode("utf-8").split("\0") if name]


def run_cli(allowlist_path: Path | None, cwd: Path) -> int:
    """Varre os arquivos versionados em `cwd`; devolve 1 se houver achados, senão 0."""
    allowlist = load_allowlist(allowlist_path or cwd / DEFAULT_ALLOWLIST)
    files: dict[str, str] = {}
    for name in _tracked_files(cwd):
        text = _read_text(cwd / name)
        if text is not None:
            files[name] = text
    findings = scan(files, allowlist)
    for finding in findings:
        print(f"{finding.path}:{finding.line} {finding.kind}")
    if findings:
        print(f"scan-sensitive: {len(findings)} achado(s)", file=sys.stderr)
        return 1
    print("scan-sensitive: nenhum dado sensível encontrado")
    return 0
