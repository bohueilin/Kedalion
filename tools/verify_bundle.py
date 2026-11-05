"""Stdlib-only verifier for Kedalion evidence bundles and Hephaestus v1 manifests.

It imports nothing from kedalion on purpose: canonical JSON, the manifest walk, the
SHA256SUMS mirror and the hash chain are re-implemented from the written contract
(docs/contracts/CONTRACT_PARITY.md), so a writer bug cannot hide behind shared code.
tests/contract/test_verifier_parity.py holds both implementations to the same answers.

Usage: python -I tools/verify_bundle.py [--format kedalion|hephaestus] BUNDLE_DIR
Exit codes: 0 INTERNALLY_CONSISTENT, 1 INVALID_EVIDENCE, 2 usage error.
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any

MANIFEST = "manifest.json"
SHA256SUMS = "SHA256SUMS"
BUNDLE_DOMAIN = "kedalion.bundle.v1"
INTEGRITY_LIMITATION = (
    "Local SHA-256 chaining is tamper-evident, not independently authenticated; "
    "a party able to rewrite the complete bundle can recompute every local digest."
)
CHAINED_FILES = ("events.jsonl", "steps.jsonl")
GENESIS_HASH = "0" * 64
RESERVED = {"kedalion": {MANIFEST, SHA256SUMS}, "hephaestus": {MANIFEST}}
MANIFEST_KEYS = {
    "kedalion": {"domain", "files", "integrity_limitation", "schema_version"},
    "hephaestus": {"files", "schema_version"},
}


def _normalize(value: Any) -> Any:
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("canonical JSON numbers must be finite")
        return 0.0 if value == 0.0 else value
    if isinstance(value, dict):
        if not all(isinstance(key, str) for key in value):
            raise ValueError("canonical JSON object keys must be strings")
        return {key: _normalize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalize(item) for item in value]
    if value is None or isinstance(value, (str, int, bool)):
        return value
    raise ValueError(f"unsupported canonical JSON value: {type(value).__name__}")


def canonical(value: Any) -> bytes:
    text = json.dumps(
        _normalize(value),
        allow_nan=False,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return text.encode("utf-8")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _reject(token: str) -> Any:
    raise ValueError(f"nonfinite JSON token: {token}")


def _finite(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise ValueError(f"nonfinite JSON number: {token}")
    return value


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    if len({key for key, _ in pairs}) != len(pairs):
        raise ValueError("duplicate JSON key")
    return dict(pairs)


def strict_loads(data: bytes) -> Any:
    return json.loads(data, object_pairs_hook=_unique, parse_constant=_reject, parse_float=_finite)
