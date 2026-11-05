import itertools

import pytest

from kedalion.evidence.bundle import (
    MANIFEST,
    SHA256SUMS,
    VERDICT,
    SealError,
    seal_bundle,
    verify_bundle,
)
from kedalion.evidence.canonical import canonical_json_line, strict_json_loads


def integrity_gate(bundle_dir):
    """A pure test gate: its verdict depends only on the bundle's stored bytes."""
    problems = verify_bundle(bundle_dir)
    status = "INVALID_EVIDENCE" if problems else "INTERNALLY_CONSISTENT"
    return {"evidence_integrity": status, "mismatches": problems}


def _raw(root):
    (root / "env.json").write_bytes(b'{"os":"test"}\n')
    return root


def test_seal_stores_a_verdict_that_re_derives(tmp_path):
    bundle = _raw(tmp_path)
    verdict = seal_bundle(bundle, integrity_gate)
    assert verdict == {"evidence_integrity": "INTERNALLY_CONSISTENT", "mismatches": []}
    assert (bundle / VERDICT).read_bytes() == canonical_json_line(verdict)
    manifest = strict_json_loads((bundle / MANIFEST).read_bytes())
    assert sorted(manifest["files"]) == ["env.json", VERDICT]
    listed = [line.split("  ")[1] for line in (bundle / SHA256SUMS).read_text().splitlines()]
    assert listed == ["env.json", MANIFEST, VERDICT]
    assert verify_bundle(bundle) == []


def test_sealing_twice_is_refused(tmp_path):
    bundle = _raw(tmp_path)
    seal_bundle(bundle, integrity_gate)
    with pytest.raises(SealError, match="already holds manifest.json"):
        seal_bundle(bundle, integrity_gate)


def test_gate_that_is_not_a_function_of_stored_bytes_is_refused(tmp_path):
    counter = itertools.count()

    def drifting_gate(bundle_dir):
        return {"run": next(counter)}

    with pytest.raises(SealError, match="stored verdict differs"):
        seal_bundle(_raw(tmp_path), drifting_gate)


def test_gate_that_writes_into_the_bundle_is_refused(tmp_path):
    def writing_gate(bundle_dir):
        (bundle_dir / "cache.txt").write_bytes(b"x")
        return {}

    with pytest.raises(SealError, match="after the provisional gate run"):
        seal_bundle(_raw(tmp_path), writing_gate)


def test_broken_chain_still_seals_with_an_invalid_verdict(tmp_path):
    bundle = _raw(tmp_path)
    (bundle / "events.jsonl").write_bytes(b'{"sequence":0}\n')
    verdict = seal_bundle(bundle, integrity_gate)
    assert verdict["evidence_integrity"] == "INVALID_EVIDENCE"
    assert verdict["mismatches"] == ["chain:events.jsonl:previous hash mismatch at sequence 0"]
