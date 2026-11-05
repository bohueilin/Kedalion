import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "tools" / "verify_bundle.py"


@pytest.fixture(scope="session")
def verifier():
    """tools/verify_bundle.py loaded as a module (it is a script, not a package)."""
    spec = importlib.util.spec_from_file_location("verify_bundle_tool", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
