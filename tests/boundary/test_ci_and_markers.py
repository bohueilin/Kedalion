"""CI installs core + dev only and never runs hardware tests (plan hard rule 4, design 4.6)."""

import ast
import re
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
SELECTION = '-m "not hardware and not mps and not slow"'


def jobs() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]


def steps() -> list[dict]:
    return [step for job in jobs().values() for step in job["steps"]]


def test_ci_matrix_covers_ubuntu_and_macos() -> None:
    assert jobs()["test"]["strategy"]["matrix"]["os"] == ["ubuntu-latest", "macos-latest"]


def test_every_action_is_pinned_to_a_full_commit_sha() -> None:
    uses = [step["uses"] for step in steps() if "uses" in step]
    assert uses
    assert all(re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", u) for u in uses)


def test_ci_installs_core_and_dev_only_and_deselects_hardware_tests() -> None:
    runs = [step["run"] for step in steps() if "run" in step]
    assert "uv sync --locked" in runs
    assert {"uv run --locked ruff check", "uv run --locked ruff format --check"} <= set(runs)
    assert not any("--extra" in run or "--all-extras" in run for run in runs)
    assert any(run.startswith("uv run --locked pytest") and SELECTION in run for run in runs)


def test_markers_are_registered(pytestconfig: pytest.Config) -> None:
    names = {line.split(":", 1)[0] for line in pytestconfig.getini("markers")}
    assert {"hardware", "mps", "slow"} <= names


def hardware_marked(path: Path) -> bool:
    """True if the module sets pytestmark to include pytest.mark.hardware, or every test is
    decorated with it."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in tree.body:
        targets = getattr(node, "targets", [])
        if any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in targets):
            if "pytest.mark.hardware" in ast.unparse(node.value):
                return True
    tests = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith("test")
    ]
    return bool(tests) and all(
        "pytest.mark.hardware" in [ast.unparse(d) for d in test.decorator_list] for test in tests
    )


def test_every_module_under_tests_hardware_carries_the_hardware_marker() -> None:
    unmarked = [
        str(path.relative_to(REPO_ROOT))
        for path in sorted((REPO_ROOT / "tests" / "hardware").rglob("test_*.py"))
        if not hardware_marked(path)
    ]
    assert unmarked == []


def test_marker_check_flags_a_planted_unmarked_test(tmp_path: Path) -> None:
    planted = tmp_path / "test_planted.py"
    marked = "@pytest.mark.hardware\ndef test_a():\n    pass\n"
    unmarked = "def test_b():\n    pass\n"
    planted.write_text("import pytest\n" + marked + unmarked)
    assert not hardware_marked(planted)
    planted.write_text("import pytest\npytestmark = pytest.mark.hardware\n" + unmarked)
    assert hardware_marked(planted)
