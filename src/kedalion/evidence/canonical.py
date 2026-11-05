"""Canonical JSON primitives shared by bundle writing and verification.

Semantics copied by specification from Hermes@5c44823 src/hermes/evidence/canonical.py
(Apache-2.0; attribution in NOTICE): sorted keys, separators (",", ":"),
allow_nan=False, ensure_ascii=False (decision D-12), UTF-8, -0.0 written as 0.0.
Files are framed with one trailing LF (canonical_json_line). The strict loader follows
Hephaestus@73b3111 src/hephaestus/bundle.py:37-43 and also rejects duplicate keys.
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any


def _normalize(value: Any) -> Any:
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("canonical JSON numbers must be finite")
        return 0.0 if value == 0.0 else value
    if isinstance(value, dict):
        normalized: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                # ValueError, not TypeError: Hermes parity (callers catch ValueError).
                message = "canonical JSON object keys must be strings"
                raise ValueError(message)  # noqa: TRY004
            normalized[key] = _normalize(item)
        return normalized
    if isinstance(value, (list, tuple)):
        return [_normalize(item) for item in value]
    if value is None or isinstance(value, (str, int, bool)):
        return value
    raise ValueError(f"unsupported canonical JSON value: {type(value).__name__}")


def canonical_json_bytes(obj: Any) -> bytes:
    """Serialize with sorted keys, compact separators, UTF-8 and finite numbers."""
    return json.dumps(
        _normalize(obj),
        allow_nan=False,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def canonical_json_line(obj: Any) -> bytes:
    """Canonical bytes plus one LF: the framing of every Kedalion JSON file and line."""
    return canonical_json_bytes(obj) + b"\n"


def sha256_hex(data: bytes) -> str:
    """Return the lowercase SHA-256 hex digest of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def canonical_digest(obj: Any) -> str:
    """SHA-256 of the canonical bytes (no trailing LF)."""
    return sha256_hex(canonical_json_bytes(obj))


def _reject_constant(token: str) -> Any:
    raise ValueError(f"nonfinite JSON constant: {token}")


def _finite_float(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise ValueError(f"nonfinite JSON number: {token}")
    return value


def _unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def strict_json_loads(data: str | bytes) -> Any:
    """Parse standard JSON only: no NaN/Infinity, no overflow, no duplicate keys."""
    return json.loads(
        data,
        object_pairs_hook=_unique_keys,
        parse_constant=_reject_constant,
        parse_float=_finite_float,
    )
