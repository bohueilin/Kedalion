"""Canonical JSON golden vectors (docs/contracts/CONTRACT_PARITY.md, rule C1).

Source-pinned rows are asserted literally in the source repositories' own tests:
CJ-1 and CJ-11 in Hermes@5c44823 tests/unit/test_canonical_trace.py:538-548, CJ-2 and
CJ-4 in Hephaestus@73b3111 tests/test_bundle.py:14-16 and 58-62. The other rows were
computed by running the unchanged source implementations (CPython 3.12.12 and 3.13.5).
"""

import json
import math

import pytest

from kedalion.evidence.canonical import canonical_digest, canonical_json_bytes

# (vector id, input, Kedalion bytes = Hermes bytes, SHA-256 of those bytes)
VECTORS = [
    (
        "CJ-1",
        {"b": 1, "a": -0.0},
        b'{"a":0.0,"b":1}',
        "df5a6664b5add9d47a7d97a272810dfdfd7f74f483580fe7656a70779bbf21f7",
    ),
    (
        "CJ-2",
        {"z": "café", "a": [2, 1]},
        b'{"a":[2,1],"z":"caf\xc3\xa9"}',
        "a0ac9412584484503b1a79e92798b4c0a143ee606c0fec8734b9e3748a1f5d57",
    ),
    (
        "CJ-3",
        {},
        b"{}",
        "44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a",
    ),
    (
        "CJ-4",
        {"os": "test"},
        b'{"os":"test"}',
        "926f616aef61cbc05498abbb584d6ce2b440e95dc9094b5130e568c6d26ad664",
    ),
    (
        "CJ-5",
        {"name": "Kédalion ✓", "x": 1.5, "n": None, "t": True, "list": [3, 1, 2]},
        (b'{"list":[3,1,2],"n":null,"name":"K\xc3\xa9dalion \xe2\x9c\x93","t":true,"x":1.5}'),
        "5ad0d8aa125c1831bdb40237aabe8509b468f109036b465f7a2e20973a637097",
    ),
    (
        "CJ-7",
        {"t": (1, 2)},
        b'{"t":[1,2]}',
        "ffe123b7f9907d93f3878dc605913bd7b83eed2938122e84abff011238e727d8",
    ),
    (
        "CJ-8",
        {"v": [-0.0, 0.0]},
        b'{"v":[0.0,0.0]}',
        "b93929ebd9982bc909f2ba5d784191ee7f960f1c4f54aa825a3e9dc99f2d6745",
    ),
    (
        "CJ-9",
        {"atol": 1e-05},
        b'{"atol":1e-05}',
        "46aaaa22f7c3c3c79606ecf82faf1604b7a672082fe2cfbd8e012f52c1e9bb02",
    ),
    (
        "CJ-10",
        {"seeds": [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]},
        b'{"seeds":[0,1,2,3,4,5,6,7,8,9]}',
        "89adec210a1a0396bc0408b8580426606ace90459f575114b2a100811c331dec",
    ),
]

# Hephaestus semantics (ensure_ascii=True, -0.0 kept) for the rows where it differs.
HEPHAESTUS_DIFFERS = [
    ("CJ-1", {"b": 1, "a": -0.0}, b'{"a":-0.0,"b":1}'),
    ("CJ-2", {"z": "café", "a": [2, 1]}, b'{"a":[2,1],"z":"caf\\u00e9"}'),
    (
        "CJ-5",
        {"name": "Kédalion ✓", "x": 1.5, "n": None, "t": True, "list": [3, 1, 2]},
        b'{"list":[3,1,2],"n":null,"name":"K\\u00e9dalion \\u2713","t":true,"x":1.5}',
    ),
    ("CJ-8", {"v": [-0.0, 0.0]}, b'{"v":[-0.0,0.0]}'),
]


def _hephaestus_canonical(value: object) -> bytes:
    """Hephaestus@73b3111 src/hephaestus/bundle.py:25-34, the whole function."""
    return json.dumps(
        value, allow_nan=False, ensure_ascii=True, separators=(",", ":"), sort_keys=True
    ).encode("utf-8")


@pytest.mark.parametrize(("vid", "value", "expected", "digest"), VECTORS)
def test_canonical_bytes_and_digest_match_golden_vector(vid, value, expected, digest):
    assert canonical_json_bytes(value) == expected, vid
    assert canonical_digest(value) == digest, vid


@pytest.mark.parametrize(("vid", "value", "heph"), HEPHAESTUS_DIFFERS)
def test_hephaestus_variant_differs_only_in_encoding(vid, value, heph):
    assert _hephaestus_canonical(value) == heph, vid
    assert canonical_json_bytes(value) != heph, vid
    assert json.loads(canonical_json_bytes(value)) == json.loads(heph), vid


@pytest.mark.parametrize("vid", ["CJ-3", "CJ-4", "CJ-7", "CJ-9", "CJ-10"])
def test_ascii_only_vectors_are_identical_under_both_variants(vid):
    value = next(row[1] for row in VECTORS if row[0] == vid)
    assert canonical_json_bytes(value) == _hephaestus_canonical(value)


# CJ-6, computed (Hermes canonical.py:19-20); Hephaestus would coerce the key to "1".
def test_cj6_non_string_keys_are_rejected():
    with pytest.raises(ValueError, match="canonical JSON object keys must be strings"):
        canonical_json_bytes({1: "a"})


# CJ-11, source-pinned (Hermes tests/unit/test_canonical_trace.py:545-548).
@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_cj11_non_finite_numbers_are_rejected(value):
    with pytest.raises(ValueError, match="canonical JSON numbers must be finite"):
        canonical_json_bytes({"value": value})
