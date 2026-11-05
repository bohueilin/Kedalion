"""The stdlib verifier and kedalion.evidence.bundle must give identical answers."""

from pathlib import Path

import pytest

from kedalion.evidence.canonical import canonical_json_bytes

TOOL = Path(__file__).resolve().parents[2] / "tools" / "verify_bundle.py"


def test_tool_canonical_json_and_strict_parsing_match_the_contract(verifier):
    value = {"b": [1, 2.5, None], "a": "K\u00e9dalion \u2713"}
    assert verifier.canonical(value) == canonical_json_bytes(value)
    assert verifier.strict_loads(b'{"x": 1.5}') == {"x": 1.5}
    for bad in (b'{"a": 1, "a": 2}', b'{"a": NaN}', b'{"a": 1e999}'):
        with pytest.raises(ValueError):
            verifier.strict_loads(bad)
