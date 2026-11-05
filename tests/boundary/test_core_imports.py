"""The core never imports lerobot, serial or cv2 (plan hard rule 4).

Core is every module under src/kedalion except the adapter packages kedalion.hardware and
kedalion.lerobot_adapters. The AST scan sees function-local imports; the subprocess with an
import blocker sees transitive imports, including what `kedalion --help` loads.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import textwrap
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_DIR = REPO_ROOT / "src" / "kedalion"
FORBIDDEN = ("lerobot", "serial", "cv2")
ADAPTER_PACKAGES = ("hardware", "lerobot_adapters")

BLOCKER = textwrap.dedent(
    """
    import importlib, importlib.abc, json, sys

    forbidden, modules, cli_module, extra_path = json.loads(sys.argv[1])
    if extra_path:
        sys.path.insert(0, extra_path)

    class Blocker(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if any(fullname == f or fullname.startswith(f + ".") for f in forbidden):
                raise RuntimeError("forbidden import: " + fullname)
            return None

    sys.meta_path.insert(0, Blocker())
    for name in modules:
        importlib.import_module(name)
    if cli_module:
        try:
            importlib.import_module(cli_module).main(["--help"])
        except SystemExit as exc:
            assert exc.code == 0, exc.code
    print("imported", len(modules), "modules")
    """
)


def core_files(package_dir: Path) -> list[Path]:
    return sorted(
        path
        for path in package_dir.rglob("*.py")
        if path.relative_to(package_dir).parts[0] not in ADAPTER_PACKAGES
    )


def module_name(package_dir: Path, path: Path) -> str:
    parts = [package_dir.name, *path.relative_to(package_dir).with_suffix("").parts]
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def forbidden_imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.append(node.module)
    return [n for n in names if any(n == f or n.startswith(f + ".") for f in FORBIDDEN)]


def run_blocker(
    modules: list[str], cli_module: str | None, extra_path: str = ""
) -> subprocess.CompletedProcess[str]:
    payload = json.dumps([list(FORBIDDEN), modules, cli_module, extra_path])
    return subprocess.run(
        [sys.executable, "-I", "-c", BLOCKER, payload], capture_output=True, text=True
    )


def test_core_source_has_no_forbidden_import_statement() -> None:
    violations = [
        f"{path.relative_to(REPO_ROOT)} -> {name}"
        for path in core_files(PACKAGE_DIR)
        for name in forbidden_imports(path)
    ]
    assert violations == []


def test_importing_every_core_module_and_cli_help_loads_no_forbidden_module() -> None:
    modules = [module_name(PACKAGE_DIR, path) for path in core_files(PACKAGE_DIR)]
    result = run_blocker(modules, "kedalion.cli")
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-1] == f"imported {len(modules)} modules"


def test_ast_scan_flags_planted_function_local_and_from_imports(tmp_path: Path) -> None:
    planted = tmp_path / "planted.py"
    planted.write_text(
        "import serializer\n"
        "from cv2 import imread\n"
        "def connect():\n"
        "    import serial.tools.list_ports\n"
        "    from lerobot.robots import so_follower\n"
    )
    assert forbidden_imports(planted) == ["cv2", "serial.tools.list_ports", "lerobot.robots"]


def test_blocker_flags_planted_transitive_import(tmp_path: Path) -> None:
    package = tmp_path / "plantedpkg"
    package.mkdir()
    (package / "__init__.py").write_text("from plantedpkg import camera\n")
    (package / "camera.py").write_text("import cv2\n")
    result = run_blocker(["plantedpkg"], None, extra_path=str(tmp_path))
    assert result.returncode != 0
    assert "forbidden import: cv2" in result.stderr
