"""tools/verify_bundle.py imports only the standard library (design 3.9)."""

import ast
import sys
from pathlib import Path

TOOL = Path(__file__).resolve().parents[2] / "tools" / "verify_bundle.py"


def _imported_roots(path):
    roots = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                roots.add("<relative import>")
            elif node.module:
                roots.add(node.module.split(".")[0])
    return roots


def test_verifier_imports_only_the_standard_library():
    allowed = set(sys.stdlib_module_names) | {"__future__"}
    assert sorted(_imported_roots(TOOL) - allowed) == []
