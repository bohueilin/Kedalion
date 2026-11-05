import enum

import pytest

from kedalion.evidence.canonical import (
    canonical_digest,
    canonical_json_bytes,
    canonical_json_line,
    sha256_hex,
    strict_json_loads,
)


def test_line_framing_appends_exactly_one_lf():
    assert canonical_json_line({"b": [1, 2], "a": None}) == b'{"a":null,"b":[1,2]}\n'


def test_digest_is_sha256_of_canonical_bytes_without_lf():
    value = {"k": "v"}
    assert canonical_digest(value) == sha256_hex(b'{"k":"v"}')


def test_str_enum_members_encode_as_their_value():
    class Verdict(enum.StrEnum):
        PASS = "PASS"

    assert canonical_json_bytes({"verdict": Verdict.PASS}) == b'{"verdict":"PASS"}'


@pytest.mark.parametrize("value", [{"p": object()}, {"s": {1, 2}}, {"b": b"raw"}])
def test_unsupported_types_are_rejected(value):
    with pytest.raises(ValueError, match="unsupported canonical JSON value"):
        canonical_json_bytes(value)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('{"v": NaN}', "nonfinite JSON constant: NaN"),
        ('{"v": Infinity}', "nonfinite JSON constant: Infinity"),
        ('{"v": -Infinity}', "nonfinite JSON constant: -Infinity"),
        ('{"v": 1e400}', "nonfinite JSON number: 1e400"),
        ('{"v": 1, "v": 2}', "duplicate JSON key: v"),
    ],
)
def test_strict_loader_rejects_non_standard_json(text, message):
    with pytest.raises(ValueError, match=message):
        strict_json_loads(text)


def test_strict_loader_round_trips_canonical_bytes():
    value = {"a": [1, 2.5, "café"], "b": {"c": True, "d": None}}
    assert strict_json_loads(canonical_json_bytes(value)) == value
