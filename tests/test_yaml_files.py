"""Todo YAML versionado precisa ser válido: o GitHub só acusa o erro quando a action roda."""

import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent


def _tracked_yaml() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "-z", "*.yml", "*.yaml"],
        cwd=ROOT,
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    return [ROOT / name for name in out.split("\0") if name]


def test_there_are_yaml_files() -> None:
    assert any(path.name == "action.yml" for path in _tracked_yaml())


@pytest.mark.parametrize("path", _tracked_yaml(), ids=lambda p: p.relative_to(ROOT).as_posix())
def test_yaml_is_a_mapping(path: Path) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)


@pytest.mark.parametrize(
    "path",
    [p for p in _tracked_yaml() if p.name == "action.yml"],
    ids=lambda p: p.parent.name,
)
def test_action_manifest_shape(path: Path) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data["name"], str)
    assert isinstance(data["description"], str)
    assert data["runs"]["using"] == "composite"
    for spec in (data.get("inputs") or {}).values():
        assert isinstance(spec["description"], str)
