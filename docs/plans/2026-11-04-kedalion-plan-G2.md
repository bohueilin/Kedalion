## G2. Evidence core: canonical JSON, bundles, trust state, verifier

This section builds the evidence core that every other group writes into: canonical JSON (the Hermes variant chosen in D-12, locked by Hermes and Hephaestus golden vectors, with the Hephaestus `ensure_ascii` difference documented), hash-chained JSONL (`events.jsonl`, `steps.jsonl`), the bundle manifest with the missing/changed/unexpected vocabulary, a GNU-format `SHA256SUMS` whose own SHA-256 is the bundle digest, seal-then-re-gate sealing, the seven-dimension trust state of design 3.8 / appendix Table 8f, the one-sentence scope boundary, the stdlib-only `tools/verify_bundle.py` (which also verifies a copied Hephaestus fixture bundle at manifest level), `docs/contracts/CONTRACT_PARITY.md`, `docs/trust-boundary.md` and `kedalion verify`. Everything here is pure Python: no hardware, no network, no `lerobot`/`serial`/`cv2` import, and no step moves hardware. All commands run from the repository root (`cd Kedalion`). The section sets no threshold; its only numbers are format constants (schema version 1, 64-hex SHA-256 digests, the all-zero genesis hash) copied from Hermes and Hephaestus and cited in the code. Two things are deliberately left to later sections: the provenance fields that design 3.9 lists for a session bundle (dataset revision, checkpoint digests, register read-back, camera settings, USB map, operator) are payload files written by G7 and bound by the manifest's digests; and recomputing k/n with Wilson intervals, latency percentiles and intervention rates inside the stdlib verifier waits for the tasks that define `rollouts.jsonl` and `steps.jsonl` (G3, G7).

**Preconditions (from G1):** the repository exists with `pyproject.toml` (a `dev` dependency group with pytest and ruff, installed by `uv sync`), `src/kedalion/__init__.py` exists, `NOTICE` exists, and `src/kedalion/cli.py` exposes `REGISTRARS` (entries `"<module>:<function>"`; each function receives the subparsers object, adds one subcommand and sets `func`), `build_parser()` and `main(argv=None) -> int`, which returns `int(args.func(args))`. Task 2.10 registers `verify` by adding one entry to `REGISTRARS`.

**Decisions applied here (no new owner decision):**

| Point | Rule used | Source |
|---|---|---|
| Canonical JSON | Hermes variant: `sort_keys`, `(",", ":")`, `allow_nan=False`, `ensure_ascii=False`, UTF-8, `-0.0` written as `0.0`; every JSON file and JSONL line ends with one LF | D-12; design 3.9; doc-stated Hermes@5c44823 `src/hermes/evidence/canonical.py:1-44`, `artifacts.py:182-183` |
| Manifest | keys `domain` (`kedalion.bundle.v1`), `files` (POSIX path → SHA-256), `integrity_limitation` (Hermes sentence verbatim), `schema_version` (1) | design 3.9, 4.8 item 2 |
| `SHA256SUMS` | lists every file except itself, including `manifest.json`; its SHA-256 is the bundle digest that exit records cite | master prompt v1.1 section 7 item 8 ("SHA256SUMS excludes itself, its digest = bundle digest") |
| Hash chain | Hermes chain rule (genesis `"0" * 64`, link to predecessor, hash of the record without `current_hash`) | doc-stated Hermes@5c44823 `src/hermes/evidence/trace.py:43-93, 370-397` |
| Seal | Hephaestus order: seal → gate → `verdict.json` → re-manifest → verify → re-gate → byte equality | doc-stated Hephaestus@73b3111 `src/hephaestus/bundle.py:90-109` |
| Hephaestus shape | verified only by the stdlib tool (`--format hephaestus`); `kedalion verify` accepts Kedalion bundles only | design 3.9 |

**Interfaces added by this section** (beyond the shared module skeleton):

- `kedalion.evidence.canonical`: `canonical_json_line(obj) -> bytes` (canonical bytes + `b"\n"`); `strict_json_loads(data: str | bytes) -> Any` (rejects `NaN`/`Infinity` tokens, overflowing floats and duplicate keys). Callers convert numpy scalars first: `np.float64` passes (it subclasses `float`), but `np.int64`, `np.float32` and `np.bool_` raise `unsupported canonical JSON value` (computed with numpy 2.2.6); use `.item()`.
- `kedalion.evidence.trace` (new module, listed in design 4.6): `GENESIS_HASH`, `CHAIN_FIELDS`, `CHAINED_FILES = ("events.jsonl", "steps.jsonl")`, `TraceIntegrityError(ValueError)`, `ChainWriter(path)` (exclusive create; `.append(payload) -> dict`, `.root`, `.sequence`, `.close()`, context manager), `write_chain(path, payloads) -> str`, `verify_chain(data: bytes) -> str`.
- `kedalion.evidence.bundle`: constants `SHA256SUMS`, `VERDICT`, `BUNDLE_DOMAIN`, `MANIFEST_SCHEMA_VERSION`, `INTEGRITY_LIMITATION`; `SealError(RuntimeError)`; `seal_bundle`'s `gate` is `Callable[[Path], dict[str, Any]]` and must be read-only and deterministic; `verify_bundle` vocabulary extended with `symlink:<p>`, `unsupported:<p>`, `unreadable:<p>`, `invalid bundle directory:<dir>`, `missing:SHA256SUMS`, `changed:SHA256SUMS`, `chain:<file>:<reason>`.
- `kedalion.evidence.trust`: `NotIssued`, `HwSession(issued_by, operator, supervising_human, issued_at, expires_at, task, ic_set, checkpoint_digest)`, `GateVerdict`, `EvidenceIntegrity`, `TRUST_CATEGORIES`. Stored trust states are loaded with `TrustState.model_validate_json(bytes)` (strict mode rejects a Python list where a tuple is declared).
- `kedalion.evidence.verify_cli`: `register(subparsers) -> None`, `run(args) -> int`.
- `tools/verify_bundle.py`: `verify(bundle_dir, fmt="kedalion") -> list[str]`, `chain_error(data) -> str | None`, `canonical(value) -> bytes`, `main(argv=None) -> int`; CLI `python -I tools/verify_bundle.py [--format kedalion|hephaestus] BUNDLE_DIR`; report keys `bundle`, `evidence_integrity`, `format`, `mismatches`; exit codes 0 = INTERNALLY_CONSISTENT, 1 = INVALID_EVIDENCE, 2 = usage error.

---

### Task 2.1: Canonical JSON with Hermes golden vectors

**Files:**
- Create: `src/kedalion/evidence/__init__.py`
- Create: `src/kedalion/evidence/canonical.py`
- Modify: `NOTICE`
- Test: `tests/contract/test_canonical_vectors.py`
- Test: `tests/unit/test_canonical.py`

**Step 1: Write the failing tests**

Vector provenance: CJ-1 and CJ-11 are asserted literally in Hermes' own tests, CJ-4 and the Hephaestus-variant bytes of CJ-2 in Hephaestus' own tests (source-pinned); the rest were computed by running the unchanged upstream functions on CPython 3.12.12 and 3.13.5 with identical output (computed).

Create `tests/contract/test_canonical_vectors.py`:

```python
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
```

Create `tests/unit/test_canonical.py`:

```python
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
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/contract/test_canonical_vectors.py tests/unit/test_canonical.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'kedalion.evidence'` (2 collection errors).

**Step 3: Write the implementation**

Create `src/kedalion/evidence/__init__.py`:

```python
"""Evidence core: canonical JSON, hash chains, bundles, trust state, scope sentence."""
```

Create `src/kedalion/evidence/canonical.py`:

```python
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
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/contract/test_canonical_vectors.py tests/unit/test_canonical.py -v`
Expected: PASS — `34 passed`

**Step 5: Record the Hermes attribution**

`canonical.py` and `trace.py` adapt Apache-2.0 code from Hermes; G1's NOTICE (Task 1.6) names Hermes only for evidence rules, so this paragraph adds the adapted code and its commit.

Append to the end of `NOTICE` (one blank line before it):

```text
This product includes code adapted from Hermes (https://github.com/bohueilin/Hermes,
commit 5c448232014f289d5f4cd3162c0581c0a2262616), licensed under the Apache License,
Version 2.0: canonical JSON (src/hermes/evidence/canonical.py), the hash-chain rule
(src/hermes/evidence/trace.py) and the integrity limitation sentence
(src/hermes/evidence/artifacts.py).
```

**Step 6: Lint**

Run: `uv run ruff check src/kedalion/evidence tests/contract tests/unit`
Expected: PASS — `All checks passed!`

Run: `uv run ruff format --check src/kedalion/evidence tests/contract tests/unit`

Expected: `8 files already formatted`

**Step 7: Commit**

```bash
git add NOTICE src/kedalion/evidence/__init__.py src/kedalion/evidence/canonical.py tests/contract/test_canonical_vectors.py tests/unit/test_canonical.py
git commit -m "feat(evidence): canonical JSON with Hermes and Hephaestus golden vectors"
```

### Task 2.2: Hash-chained JSONL

**Files:**
- Create: `src/kedalion/evidence/trace.py`
- Test: `tests/unit/test_trace.py`

**Step 1: Write the failing test**

TR-1 is a Kedalion vector (computed): the two hashes were produced by this implementation and recomputed independently with `hashlib` over the literal canonical bytes `{"event":"start","previous_hash":"000…0","sequence":0}` and its successor.

Create `tests/unit/test_trace.py`:

```python
import pytest

from kedalion.evidence.canonical import canonical_json_line, strict_json_loads
from kedalion.evidence.trace import (
    GENESIS_HASH,
    ChainWriter,
    TraceIntegrityError,
    verify_chain,
    write_chain,
)

# TR-1, computed: SHA-256 over the canonical record without current_hash.
TR1_HASHES = (
    "878b868ee21668d3df22a890d6266644d4c5eb4467712506ee0e2ed26545cf19",
    "9911c571e1b438560726957ff5d26ce330f2c412640a666d81a6b8c3864d0047",
)


def _records(path):
    return [strict_json_loads(line) for line in path.read_bytes().splitlines()]


def _rewrite(path, records):
    path.write_bytes(b"".join(canonical_json_line(record) for record in records))


def test_tr1_golden_chain(tmp_path):
    path = tmp_path / "events.jsonl"
    root = write_chain(path, [{"event": "start"}, {"event": "stop"}])
    records = _records(path)
    assert records[0]["previous_hash"] == GENESIS_HASH == "0" * 64
    assert tuple(record["current_hash"] for record in records) == TR1_HASHES
    assert records[1]["previous_hash"] == TR1_HASHES[0]
    assert root == TR1_HASHES[1] == verify_chain(path.read_bytes())


def test_writer_streams_and_refuses_to_overwrite(tmp_path):
    path = tmp_path / "steps.jsonl"
    with ChainWriter(path) as writer:
        first = writer.append({"tick": 0})
        assert path.read_bytes() == canonical_json_line(first)
    with pytest.raises(FileExistsError):
        ChainWriter(path)


def test_reserved_fields_are_refused(tmp_path):
    with ChainWriter(tmp_path / "events.jsonl") as writer, pytest.raises(ValueError):
        writer.append({"sequence": 7})


def _tamper_payload(records):
    records[1]["event"] = "edited"
    return records


def _drop_first(records):
    return records[1:]


def _drop_middle(records):
    return [records[0], records[2]]


def _swap(records):
    return [records[1], records[0], records[2]]


def _relink(records):
    records[1]["previous_hash"] = "f" * 64
    return records


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (_tamper_payload, "current hash mismatch at sequence 1"),
        (_drop_first, "expected sequence 0, observed 1"),
        (_drop_middle, "expected sequence 1, observed 2"),
        (_swap, "expected sequence 0, observed 1"),
        (_relink, "previous hash mismatch at sequence 1"),
    ],
)
def test_tampering_is_named(tmp_path, mutate, message):
    path = tmp_path / "events.jsonl"
    write_chain(path, [{"event": "a"}, {"event": "b"}, {"event": "c"}])
    _rewrite(path, mutate(_records(path)))
    with pytest.raises(TraceIntegrityError, match=message):
        verify_chain(path.read_bytes())


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "trace contains no events"),
        (b'{"sequence":0}', "trace must end with a newline"),
        (b"not json\n", "line 0 is not strict JSON"),
        (b'{ "sequence": 0 }\n', "line 0 is not a canonical JSON object"),
    ],
)
def test_malformed_input_is_named(data, message):
    with pytest.raises(TraceIntegrityError, match=message):
        verify_chain(data)
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_trace.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'kedalion.evidence.trace'`

**Step 3: Write the implementation**

Create `src/kedalion/evidence/trace.py`:

```python
"""Hash-chained JSONL: one canonical JSON object per line, bound to its predecessor.

Chain rule copied by specification from Hermes@5c44823
src/hermes/evidence/trace.py:43-93 and 370-397: record 0 links to GENESIS_HASH,
record i links to record i-1's current_hash, and current_hash is the SHA-256 of the
canonical JSON of the record without current_hash.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any, Self

from kedalion.evidence.canonical import (
    canonical_digest,
    canonical_json_bytes,
    canonical_json_line,
    strict_json_loads,
)

GENESIS_HASH = "0" * 64  # Hermes@5c44823 src/hermes/evidence/trace.py:43
CHAIN_FIELDS = ("sequence", "previous_hash", "current_hash")
#: Top-level bundle files whose hash chain verify_bundle checks.
CHAINED_FILES = ("events.jsonl", "steps.jsonl")


class TraceIntegrityError(ValueError):
    """A hash-chained JSONL payload does not verify."""


class ChainWriter:
    """Write records to a new hash-chained JSONL file, flushing every line."""

    def __init__(self, path: Path) -> None:
        self._file = path.open("xb")
        self.sequence = 0
        self.root = GENESIS_HASH

    def append(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        clash = sorted(set(CHAIN_FIELDS) & set(payload))
        if clash:
            raise ValueError(f"payload uses reserved chain fields: {clash}")
        record = {**payload, "sequence": self.sequence, "previous_hash": self.root}
        record["current_hash"] = canonical_digest(record)
        self._file.write(canonical_json_line(record))
        self._file.flush()
        self.sequence += 1
        self.root = record["current_hash"]
        return record

    def close(self) -> None:
        self._file.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


def write_chain(path: Path, payloads: Iterable[Mapping[str, Any]]) -> str:
    """Write every payload as one chained line; return the root (last current_hash)."""
    with ChainWriter(path) as writer:
        for payload in payloads:
            writer.append(payload)
    return writer.root


def verify_chain(data: bytes) -> str:
    """Return the chain root, or raise TraceIntegrityError naming the first defect."""
    if not data:
        raise TraceIntegrityError("trace contains no events")
    if not data.endswith(b"\n"):
        raise TraceIntegrityError("trace must end with a newline")
    previous = GENESIS_HASH
    for index, line in enumerate(data[:-1].split(b"\n")):
        try:
            record = strict_json_loads(line)
        except ValueError as error:
            raise TraceIntegrityError(f"line {index} is not strict JSON") from error
        if not isinstance(record, dict) or canonical_json_bytes(record) != line:
            raise TraceIntegrityError(f"line {index} is not a canonical JSON object")
        sequence = record.get("sequence")
        if type(sequence) is not int or sequence != index:
            raise TraceIntegrityError(f"expected sequence {index}, observed {sequence}")
        if record.get("previous_hash") != previous:
            raise TraceIntegrityError(f"previous hash mismatch at sequence {index}")
        claimed = record.pop("current_hash", None)
        if claimed != canonical_digest(record):
            raise TraceIntegrityError(f"current hash mismatch at sequence {index}")
        previous = claimed
    return previous
```

**Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/unit/test_trace.py -v`
Expected: PASS — `12 passed`

**Step 5: Lint**

Run: `uv run ruff check src/kedalion/evidence/trace.py tests/unit/test_trace.py`
Expected: PASS — `All checks passed!`

Run: `uv run ruff format --check src/kedalion/evidence/trace.py tests/unit/test_trace.py`

Expected: `2 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/evidence/trace.py tests/unit/test_trace.py
git commit -m "feat(evidence): hash-chained JSONL writer and verifier"
```

### Task 2.3: Manifest and SHA256SUMS writers

**Files:**
- Create: `src/kedalion/evidence/bundle.py`
- Test: `tests/unit/test_bundle_write.py`

**Step 1: Write the failing test**

SH-1 is source-pinned (Hephaestus@73b3111 `tests/test_bundle.py:46-63`): Kedalion's `files` map must equal Hephaestus' for the same two files. KB-1 is Kedalion's own vector (computed while drafting this plan): the 402-byte `manifest.json` and the three-line `SHA256SUMS`. The checksum-tool test runs `shasum -a 256 -c` and `sha256sum -c` when installed; both accepted the file on macOS 26.5.2 (computed), and the Linux CI run settles GNU coreutils (unverified until CI runs it).

Create `tests/unit/test_bundle_write.py`:

```python
import shutil
import subprocess

import pytest

from kedalion.evidence.bundle import (
    BUNDLE_DOMAIN,
    INTEGRITY_LIMITATION,
    MANIFEST,
    SHA256SUMS,
    write_manifest,
    write_sha256sums,
)
from kedalion.evidence.canonical import canonical_json_line, sha256_hex

# SH-1, source-pinned: Hephaestus@73b3111 tests/test_bundle.py:46-63.
ENV_SHA = "926f616aef61cbc05498abbb584d6ce2b440e95dc9094b5130e568c6d26ad664"
TIMINGS_SHA = "e5293ff8acec8f419d53aa7bcc6790606614c6b0fde10faeef5272330c47a1ea"
SH1_FILES = {"env.json": ENV_SHA, "raw/timings.bin": TIMINGS_SHA}
# KB-1, computed: Kedalion manifest.json bytes for the SH-1 payload.
KB1_MANIFEST_SHA256 = "98c17eae5c581800454888dcc0cf71d518ef027cb88c74e4200c331e584d3ddb"
KB1_SHA256SUMS = (
    f"{ENV_SHA}  env.json\n{KB1_MANIFEST_SHA256}  manifest.json\n{TIMINGS_SHA}  raw/timings.bin\n"
).encode("ascii")


def _sh1_bundle(root):
    (root / "raw").mkdir()
    (root / "env.json").write_bytes(b'{"os":"test"}')
    (root / "raw" / "timings.bin").write_bytes(b"cold\x00warm")
    return root


def test_integrity_limitation_is_the_hermes_sentence_verbatim():
    # Hermes@5c44823 src/hermes/evidence/artifacts.py:65-68
    assert INTEGRITY_LIMITATION == (
        "Local SHA-256 chaining is tamper-evident, not independently authenticated; a "
        "party able to rewrite the complete bundle can recompute every local digest."
    )


def test_sh1_manifest_files_and_kb1_bytes(tmp_path):
    bundle = _sh1_bundle(tmp_path)
    manifest = write_manifest(bundle)
    assert manifest == {
        "domain": BUNDLE_DOMAIN,
        "files": SH1_FILES,
        "integrity_limitation": INTEGRITY_LIMITATION,
        "schema_version": 1,
    }
    stored = (bundle / MANIFEST).read_bytes()
    assert stored == canonical_json_line(manifest)
    assert sha256_hex(stored) == KB1_MANIFEST_SHA256


def test_kb1_sha256sums_mirrors_manifest_and_covers_it(tmp_path):
    bundle = _sh1_bundle(tmp_path)
    write_manifest(bundle)
    assert write_sha256sums(bundle) == bundle / SHA256SUMS
    assert (bundle / SHA256SUMS).read_bytes() == KB1_SHA256SUMS


def test_manifest_skips_reserved_top_level_names_only(tmp_path):
    bundle = _sh1_bundle(tmp_path)
    (bundle / SHA256SUMS).write_bytes(b"stale\n")
    (bundle / "sub").mkdir()
    (bundle / "sub" / MANIFEST).write_bytes(b"{}\n")
    files = write_manifest(bundle)["files"]
    assert sorted(files) == ["env.json", "raw/timings.bin", "sub/manifest.json"]


def test_symlinks_and_unsupported_names_are_refused(tmp_path):
    bundle = _sh1_bundle(tmp_path)
    (bundle / "linked.txt").symlink_to(bundle / "env.json")
    with pytest.raises(ValueError, match="symlink:linked.txt"):
        write_manifest(bundle)
    (bundle / "linked.txt").unlink()
    (bundle / "a\\b.txt").write_bytes(b"x")
    with pytest.raises(ValueError, match="unsupported:"):
        write_manifest(bundle)


@pytest.mark.parametrize(
    "command",
    [["shasum", "-a", "256", "-c", SHA256SUMS], ["sha256sum", "-c", SHA256SUMS]],
)
def test_system_checksum_tools_accept_sha256sums(tmp_path, command):
    if shutil.which(command[0]) is None:
        pytest.skip(f"{command[0]} is not installed on this runner")
    bundle = _sh1_bundle(tmp_path)
    write_manifest(bundle)
    write_sha256sums(bundle)
    result = subprocess.run(command, check=False, cwd=bundle, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines() == [
        "env.json: OK",
        "manifest.json: OK",
        "raw/timings.bin: OK",
    ]
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_bundle_write.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'kedalion.evidence.bundle'`

**Step 3: Write the implementation**

Create `src/kedalion/evidence/bundle.py`:

```python
"""Evidence bundles: manifest, SHA256SUMS, verification and sealing.

The recursive manifest walk, the mismatch vocabulary and the seal order follow
Hephaestus@73b3111 src/hephaestus/bundle.py:52-153 by specification.
INTEGRITY_LIMITATION is Hermes@5c44823 src/hermes/evidence/artifacts.py:65-68
verbatim. Kedalion departures (domain and limitation keys, LF framing, the SHA256SUMS
mirror, hash chains) are listed in docs/contracts/CONTRACT_PARITY.md.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path, PurePosixPath
from typing import Any

from kedalion.evidence.canonical import (
    canonical_json_line,
    sha256_hex,
    strict_json_loads,
)

MANIFEST = "manifest.json"
SHA256SUMS = "SHA256SUMS"
VERDICT = "verdict.json"
BUNDLE_DOMAIN = "kedalion.bundle.v1"
MANIFEST_SCHEMA_VERSION = 1
INTEGRITY_LIMITATION = (
    "Local SHA-256 chaining is tamper-evident, not independently authenticated; "
    "a party able to rewrite the complete bundle can recompute every local digest."
)
_RESERVED = frozenset({MANIFEST, SHA256SUMS})
_MANIFEST_KEYS = frozenset({"domain", "files", "integrity_limitation", "schema_version"})
_HEX = frozenset("0123456789abcdef")


def _payload_hashes(bundle_dir: Path) -> dict[str, str]:
    """SHA-256 of every regular file except top-level manifest.json and SHA256SUMS."""
    if not bundle_dir.is_dir() or bundle_dir.is_symlink():
        raise ValueError(f"invalid bundle directory:{bundle_dir}")
    files: dict[str, str] = {}
    for path in sorted(bundle_dir.rglob("*"), key=lambda item: item.as_posix()):
        relative = path.relative_to(bundle_dir).as_posix()
        if path.is_symlink():
            raise ValueError(f"symlink:{relative}")
        if path.is_dir() or relative in _RESERVED:
            continue
        if not path.is_file() or "\n" in relative or "\\" in relative:
            raise ValueError(f"unsupported:{relative}")
        try:
            files[relative] = sha256_hex(path.read_bytes())
        except OSError as error:
            raise ValueError(f"unreadable:{relative}") from error
    return files


def _is_payload_path(path: str) -> bool:
    candidate = PurePosixPath(path)
    return (
        candidate.as_posix() == path
        and not candidate.is_absolute()
        and ".." not in candidate.parts
        and path not in _RESERVED
        and path != "."
        and "\n" not in path
        and "\\" not in path
    )


def _parse_manifest(data: bytes) -> dict[str, str]:
    """Return the manifest's file map, or raise ValueError for any schema departure."""
    manifest = strict_json_loads(data)
    if (
        not isinstance(manifest, dict)
        or manifest.keys() != _MANIFEST_KEYS
        or type(manifest["schema_version"]) is not int
        or manifest["schema_version"] != MANIFEST_SCHEMA_VERSION
        or manifest["domain"] != BUNDLE_DOMAIN
        or manifest["integrity_limitation"] != INTEGRITY_LIMITATION
        or not isinstance(manifest["files"], dict)
        or canonical_json_line(manifest) != data
    ):
        raise ValueError("invalid manifest")
    for path, digest in manifest["files"].items():
        valid_digest = isinstance(digest, str) and len(digest) == 64 and set(digest) <= _HEX
        if not (valid_digest and _is_payload_path(path)):
            raise ValueError("invalid manifest entry")
    return manifest["files"]


def write_manifest(bundle_dir: Path) -> dict[str, Any]:
    """Write manifest.json (canonical JSON + LF) over every payload file; return it."""
    manifest = {
        "domain": BUNDLE_DOMAIN,
        "files": _payload_hashes(bundle_dir),
        "integrity_limitation": INTEGRITY_LIMITATION,
        "schema_version": MANIFEST_SCHEMA_VERSION,
    }
    (bundle_dir / MANIFEST).write_bytes(canonical_json_line(manifest))
    return manifest


def _sha256sums_bytes(manifest_bytes: bytes, files: Mapping[str, str]) -> bytes:
    entries = {**files, MANIFEST: sha256_hex(manifest_bytes)}
    lines = (f"{entries[path]}  {path}\n" for path in sorted(entries))
    return "".join(lines).encode("utf-8")


def write_sha256sums(bundle_dir: Path) -> Path:
    """Write GNU-format SHA256SUMS mirroring the manifest plus manifest.json itself."""
    manifest_bytes = (bundle_dir / MANIFEST).read_bytes()
    target = bundle_dir / SHA256SUMS
    target.write_bytes(_sha256sums_bytes(manifest_bytes, _parse_manifest(manifest_bytes)))
    return target
```

**Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/unit/test_bundle_write.py -v`
Expected: PASS — `7 passed` (a runner without `shasum` or without `sha256sum` reports `6 passed, 1 skipped`)

**Step 5: Lint**

Run: `uv run ruff check src/kedalion/evidence/bundle.py tests/unit/test_bundle_write.py`
Expected: PASS — `All checks passed!`

Run: `uv run ruff format --check src/kedalion/evidence/bundle.py tests/unit/test_bundle_write.py`

Expected: `2 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/evidence/bundle.py tests/unit/test_bundle_write.py
git commit -m "feat(evidence): bundle manifest and GNU SHA256SUMS writers"
```

### Task 2.4: verify_bundle with the mismatch vocabulary

**Files:**
- Modify: `src/kedalion/evidence/bundle.py`
- Test: `tests/unit/test_bundle_verify.py`

**Step 1: Write the failing test**

The group order (missing, changed, unexpected) and the one-entry results for a missing or malformed manifest are Hephaestus' (doc-stated, Hephaestus@73b3111 `src/hephaestus/bundle.py:63-87`). The `.DS_Store` case documents a macOS hazard: opening a bundle folder in Finder can add that file, and the bundle then no longer verifies.

Create `tests/unit/test_bundle_verify.py`:

```python
import json

import pytest

from kedalion.evidence.bundle import (
    MANIFEST,
    SHA256SUMS,
    verify_bundle,
    write_manifest,
    write_sha256sums,
)
from kedalion.evidence.canonical import canonical_json_line, strict_json_loads
from kedalion.evidence.trace import write_chain


def _sealed(root):
    (root / "raw").mkdir()
    (root / "env.json").write_bytes(b'{"os":"test"}\n')
    (root / "raw" / "timings.bin").write_bytes(b"cold\x00warm")
    write_chain(root / "events.jsonl", [{"event": "a"}, {"event": "b"}])
    write_manifest(root)
    write_sha256sums(root)
    return root


def test_freshly_written_bundle_has_no_problems(tmp_path):
    assert verify_bundle(_sealed(tmp_path)) == []


def test_payload_mismatch_vocabulary_in_group_order(tmp_path):
    bundle = _sealed(tmp_path)
    (bundle / "env.json").unlink()
    (bundle / "raw" / "timings.bin").write_bytes(b"edited")
    (bundle / "extra.txt").write_bytes(b"x")
    assert verify_bundle(bundle) == [
        "missing:env.json",
        "changed:raw/timings.bin",
        "unexpected:extra.txt",
    ]


def test_finder_metadata_file_is_unexpected(tmp_path):
    bundle = _sealed(tmp_path)
    (bundle / ".DS_Store").write_bytes(b"\x00")
    assert verify_bundle(bundle) == ["unexpected:.DS_Store"]


def test_symlink_inside_bundle_is_named(tmp_path):
    bundle = _sealed(tmp_path)
    (bundle / "linked.txt").symlink_to(bundle / "env.json")
    assert verify_bundle(bundle) == ["symlink:linked.txt"]


def test_missing_manifest_is_the_only_entry(tmp_path):
    bundle = _sealed(tmp_path)
    (bundle / MANIFEST).unlink()
    assert verify_bundle(bundle) == [f"missing:{MANIFEST}"]


def _pretty(manifest):
    return json.dumps(manifest, indent=2, sort_keys=True).encode() + b"\n"


def _no_lf(manifest):
    return canonical_json_line(manifest)[:-1]


def _set(key, value):
    def mutate(manifest):
        return canonical_json_line({**manifest, key: value})

    return mutate


def _add_file(path, digest):
    def mutate(manifest):
        return canonical_json_line({**manifest, "files": {**manifest["files"], path: digest}})

    return mutate


def _nan_token(manifest):
    return canonical_json_line(manifest).replace(b'"schema_version":1', b'"schema_version":NaN')


@pytest.mark.parametrize(
    "mutate",
    [
        _pretty,
        _no_lf,
        _set("schema_version", True),
        _set("schema_version", 1.0),
        _set("domain", "hermes.bundle.v1"),
        _set("integrity_limitation", "Local hashes are fine."),
        _set("extra", 1),
        _add_file("../outside.txt", "0" * 64),
        _add_file("env2.json", "A" * 64),
        _add_file(SHA256SUMS, "0" * 64),
        _nan_token,
    ],
)
def test_malformed_manifest_is_changed_manifest(tmp_path, mutate):
    bundle = _sealed(tmp_path)
    manifest = strict_json_loads((bundle / MANIFEST).read_bytes())
    (bundle / MANIFEST).write_bytes(mutate(manifest))
    assert verify_bundle(bundle) == [f"changed:{MANIFEST}"]


def test_sha256sums_missing_or_edited(tmp_path):
    bundle = _sealed(tmp_path)
    sums = (bundle / SHA256SUMS).read_bytes()
    (bundle / SHA256SUMS).unlink()
    assert verify_bundle(bundle) == [f"missing:{SHA256SUMS}"]
    (bundle / SHA256SUMS).write_bytes(sums.replace(b"  env.json", b" *env.json"))
    assert verify_bundle(bundle) == [f"changed:{SHA256SUMS}"]


def test_payload_edit_is_reported_once_not_twice(tmp_path):
    bundle = _sealed(tmp_path)
    (bundle / "env.json").write_bytes(b"{}\n")
    assert verify_bundle(bundle) == ["changed:env.json"]


def test_remanifest_without_new_sums_is_caught(tmp_path):
    bundle = _sealed(tmp_path)
    (bundle / "env.json").write_bytes(b"{}\n")
    write_manifest(bundle)
    assert verify_bundle(bundle) == [f"changed:{SHA256SUMS}"]


def test_broken_chain_survives_resealing_and_is_named(tmp_path):
    bundle = _sealed(tmp_path)
    lines = (bundle / "events.jsonl").read_bytes().splitlines(keepends=True)
    lines[1] = lines[1].replace(b'"event":"b"', b'"event":"z"')
    (bundle / "events.jsonl").write_bytes(b"".join(lines))
    write_manifest(bundle)
    write_sha256sums(bundle)
    assert verify_bundle(bundle) == ["chain:events.jsonl:current hash mismatch at sequence 1"]
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_bundle_verify.py -v`
Expected: FAIL — `ImportError: cannot import name 'verify_bundle' from 'kedalion.evidence.bundle'`

**Step 3: Write the implementation**

In `src/kedalion/evidence/bundle.py`, replace:

```python
    strict_json_loads,
)
```

with:

```python
    strict_json_loads,
)
from kedalion.evidence.trace import CHAINED_FILES, TraceIntegrityError, verify_chain
```

Append to the end of `src/kedalion/evidence/bundle.py` (two blank lines before it):

```python
def _verify_digests(bundle_dir: Path) -> list[str]:
    manifest_path = bundle_dir / MANIFEST
    if not manifest_path.is_file() or manifest_path.is_symlink():
        return [f"missing:{MANIFEST}"]
    try:
        manifest_bytes = manifest_path.read_bytes()
        expected = _parse_manifest(manifest_bytes)
    except (OSError, ValueError):
        return [f"changed:{MANIFEST}"]
    try:
        actual = _payload_hashes(bundle_dir)
    except ValueError as error:
        return [str(error)]
    problems = [f"missing:{path}" for path in sorted(expected.keys() - actual.keys())]
    problems += [
        f"changed:{path}"
        for path in sorted(expected.keys() & actual.keys())
        if expected[path] != actual[path]
    ]
    problems += [f"unexpected:{path}" for path in sorted(actual.keys() - expected.keys())]
    sums = bundle_dir / SHA256SUMS
    if sums.is_symlink() or not sums.is_file():
        problems.append(f"missing:{SHA256SUMS}")
    elif sums.read_bytes() != _sha256sums_bytes(manifest_bytes, expected):
        problems.append(f"changed:{SHA256SUMS}")
    return problems


def verify_bundle(bundle_dir: Path) -> list[str]:
    """Every integrity problem of a sealed bundle; an empty list means consistent."""
    problems = _verify_digests(bundle_dir)
    for name in CHAINED_FILES:
        path = bundle_dir / name
        if path.is_file() and not path.is_symlink():
            try:
                verify_chain(path.read_bytes())
            except TraceIntegrityError as error:
                problems.append(f"chain:{name}:{error}")
    return problems
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/unit/test_bundle_verify.py tests/unit/test_bundle_write.py -v`
Expected: PASS — `27 passed`

**Step 5: Lint**

Run: `uv run ruff check src/kedalion/evidence/bundle.py tests/unit/test_bundle_verify.py`
Expected: PASS — `All checks passed!`

Run: `uv run ruff format --check src/kedalion/evidence/bundle.py tests/unit/test_bundle_verify.py`

Expected: `2 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/evidence/bundle.py tests/unit/test_bundle_verify.py
git commit -m "feat(evidence): verify_bundle with missing/changed/unexpected vocabulary"
```

### Task 2.5: seal_bundle (seal → verdict → re-manifest → verify → re-gate)

**Files:**
- Modify: `src/kedalion/evidence/bundle.py`
- Test: `tests/unit/test_seal.py`

**Step 1: Write the failing test**

Create `tests/unit/test_seal.py`:

```python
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
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_seal.py -v`
Expected: FAIL — `ImportError: cannot import name 'SealError' from 'kedalion.evidence.bundle'`

**Step 3: Write the implementation**

In `src/kedalion/evidence/bundle.py`, replace:

```python
from collections.abc import Mapping
```

with:

```python
from collections.abc import Callable, Mapping
```

Append to the end of `src/kedalion/evidence/bundle.py` (two blank lines before it):

```python
class SealError(RuntimeError):
    """Sealing could not prove that the stored verdict re-derives from stored bytes."""


def seal_bundle(bundle_dir: Path, gate: Callable[[Path], dict[str, Any]]) -> dict[str, Any]:
    """Seal raw evidence, store the verdict, prove it re-derives byte for byte."""
    for name in (MANIFEST, SHA256SUMS, VERDICT):
        if (bundle_dir / name).exists():
            raise SealError(f"bundle already holds {name}; seal a fresh directory")

    def require_intact(stage: str) -> None:
        problems = _verify_digests(bundle_dir)
        if problems:
            raise SealError(f"bundle failed verification after {stage}: {problems}")

    write_manifest(bundle_dir)
    write_sha256sums(bundle_dir)
    provisional = gate(bundle_dir)
    require_intact("the provisional gate run")
    (bundle_dir / VERDICT).write_bytes(canonical_json_line(provisional))
    write_manifest(bundle_dir)
    write_sha256sums(bundle_dir)
    require_intact("sealing the verdict")
    offline = gate(bundle_dir)
    require_intact("the offline gate run")
    if (bundle_dir / VERDICT).read_bytes() != canonical_json_line(offline):
        raise SealError("stored verdict differs from a fresh offline gate run")
    return offline
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/unit/test_seal.py tests/unit/test_bundle_verify.py tests/unit/test_bundle_write.py -v`
Expected: PASS — `32 passed`

**Step 5: Lint**

Run: `uv run ruff check src/kedalion/evidence/bundle.py tests/unit/test_seal.py`
Expected: PASS — `All checks passed!`

Run: `uv run ruff format --check src/kedalion/evidence/bundle.py tests/unit/test_seal.py`

Expected: `2 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/evidence/bundle.py tests/unit/test_seal.py
git commit -m "feat(evidence): seal_bundle with byte-equal offline re-gate"
```

### Task 2.6: Scope sentence

**Files:**
- Create: `src/kedalion/evidence/scope.py`
- Test: `tests/unit/test_scope.py`

**Step 1: Write the failing test**

Design 4.8 item 6 asks for the boundary sentence to be tested byte for byte. The sentence is new Kedalion text; it carries no number.

Create `tests/unit/test_scope.py`:

```python
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.evidence.scope import EVIDENCE_BOUNDARY, scope_payload


def test_boundary_sentence_is_byte_for_byte_constant():
    assert EVIDENCE_BOUNDARY == (
        "Single-lab evidence from one supervised SO-ARM101 bench or its simulation, "
        "labeled by scope; it is not independently authenticated and grants no "
        "deployment permission."
    )


def test_boundary_is_one_sentence():
    assert EVIDENCE_BOUNDARY.endswith(".")
    assert EVIDENCE_BOUNDARY.count(".") == 1
    assert "\n" not in EVIDENCE_BOUNDARY


def test_scope_payload_has_the_hephaestus_schema_1_shape():
    assert scope_payload() == {"schema_version": 1, "boundary": EVIDENCE_BOUNDARY}
    assert canonical_json_bytes(scope_payload()).startswith(b'{"boundary":"Single-lab')
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_scope.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'kedalion.evidence.scope'`

**Step 3: Write the implementation**

Create `src/kedalion/evidence/scope.py`:

```python
"""The one-sentence evidence boundary carried by every Kedalion output surface.

Payload shape copied by specification from Hephaestus@73b3111 src/hephaestus/scope.py
(scope_json, renamed scope_payload); the sentence itself is Kedalion's own.
"""

from __future__ import annotations

from typing import Any, Final

EVIDENCE_BOUNDARY: Final = (
    "Single-lab evidence from one supervised SO-ARM101 bench or its simulation, "
    "labeled by scope; it is not independently authenticated and grants no "
    "deployment permission."
)


def scope_payload() -> dict[str, Any]:
    """The schema-1 scope payload embedded in env.json and in CLI JSON output."""
    return {"schema_version": 1, "boundary": EVIDENCE_BOUNDARY}
```

**Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/unit/test_scope.py -v`
Expected: PASS — `3 passed`

**Step 5: Lint**

Run: `uv run ruff check src/kedalion/evidence/scope.py tests/unit/test_scope.py`
Expected: PASS — `All checks passed!`

Run: `uv run ruff format --check src/kedalion/evidence/scope.py tests/unit/test_scope.py`

Expected: `2 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/evidence/scope.py tests/unit/test_scope.py
git commit -m "feat(evidence): one-sentence evidence boundary and scope payload"
```

### Task 2.7: Trust state (Table 8f) with Hermes parity

**Files:**
- Create: `src/kedalion/evidence/trust.py`
- Test: `tests/unit/test_trust.py`
- Test: `tests/contract/test_trust_parity.py`

**Step 1: Write the failing tests**

The cross-field rules are this plan's reading of design 3.8: "any digest mismatch → INVALID_EVIDENCE" becomes "only INVALID_EVIDENCE may stand on evidence that is not INTERNALLY_CONSISTENT"; "issued by a human for one session" plus S11 (a supervising human for every powered run, appendix Table 8a) becomes "HW_LAB_SUPERVISED if and only if an HW_SESSION exists". The Hermes (value, category) pairs are doc-stated (Hermes@5c44823 `src/hermes/review/models.py:919-925`).

Create `tests/unit/test_trust.py`:

```python
import pytest
from pydantic import ValidationError

from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.evidence.trust import HwSession, NotIssued, TrustState

SESSION = {
    "kind": "HW_SESSION",
    "issued_by": "owner",
    "operator": "operator-1",
    "supervising_human": "supervisor-1",
    "issued_at": "2026-11-04T10:00:00Z",
    "expires_at": "2026-11-04T12:00:00Z",
    "task": "task1-handover",
    "ic_set": ["ic-01", "ic-02"],
    "checkpoint_digest": "a" * 64,
}


def _state(**fields):
    base = {
        "gate_verdict": "PROVEN",
        "evidence_integrity": "INTERNALLY_CONSISTENT",
        "scope": "SIMULATION_ONLY",
    }
    return TrustState.model_validate_json(canonical_json_bytes({**base, **fields}))


def test_field_order_is_table_8f_order():
    assert list(TrustState.model_fields) == [
        "gate_verdict",
        "evidence_integrity",
        "authenticity",
        "authorization",
        "deployment_permission",
        "scope",
        "authoritative_status",
    ]


def test_a_verdict_never_issues_authorization():
    state = _state()
    assert state.authorization == NotIssued()
    assert state.deployment_permission == "NONE"
    assert state.authenticity == "NOT_AUTHENTICATED"
    assert state.authoritative_status == "NOT_DEFINED"


def test_hardware_scope_requires_a_human_issued_session():
    with pytest.raises(ValidationError, match="requires an HW_SESSION"):
        _state(scope="HW_LAB_SUPERVISED")
    state = _state(scope="HW_LAB_SUPERVISED", authorization=SESSION)
    assert isinstance(state.authorization, HwSession)
    assert state.authorization.ic_set == ("ic-01", "ic-02")


def test_a_session_cannot_label_simulation_evidence():
    with pytest.raises(ValidationError, match="requires an HW_SESSION"):
        _state(authorization=SESSION)


def test_authorization_never_upgrades_unverified_evidence():
    with pytest.raises(ValidationError, match="only INVALID_EVIDENCE"):
        _state(
            evidence_integrity="UNVERIFIED",
            scope="HW_LAB_SUPERVISED",
            authorization=SESSION,
        )
    state = _state(gate_verdict="INVALID_EVIDENCE", evidence_integrity="INVALID_EVIDENCE")
    assert state.gate_verdict == "INVALID_EVIDENCE"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("deployment_permission", "LIMITED"),
        ("authenticity", "AUTHENTICATED"),
        ("authoritative_status", "OFFICIAL"),
        ("scope", "PRODUCTION"),
        ("gate_verdict", "PASS"),
    ],
)
def test_constants_and_vocabularies_are_closed(field, value):
    with pytest.raises(ValidationError):
        _state(**{field: value})


def test_session_must_expire_after_it_is_issued():
    with pytest.raises(ValidationError, match="expires_at must be later"):
        _state(
            scope="HW_LAB_SUPERVISED",
            authorization={**SESSION, "expires_at": SESSION["issued_at"]},
        )


def test_state_is_frozen_and_round_trips_through_canonical_json():
    state = _state(scope="HW_LAB_SUPERVISED", authorization=SESSION)
    with pytest.raises(ValidationError):
        state.scope = "SIMULATION_ONLY"
    stored = canonical_json_bytes(state.model_dump(mode="json"))
    assert TrustState.model_validate_json(stored) == state
```

Create `tests/contract/test_trust_parity.py`:

```python
"""Hermes trust-record parity (docs/contracts/CONTRACT_PARITY.md, rule C5).

Hermes@5c44823 src/hermes/review/models.py:905-944 freezes five (dimension, value,
category) records in this order. Kedalion keeps the order and the categories; only the
three unchanged (value, category) pairs are locked here. authorization and scope are
recorded departures, not parity items.
"""

from kedalion.evidence.trust import TRUST_CATEGORIES, TrustState

HERMES_ORDER = [
    "authenticity",
    "authorization",
    "deployment_permission",
    "scope",
    "authoritative_status",
]
HERMES_UNCHANGED = {
    "authenticity": ("NOT_AUTHENTICATED", "AUTHENTICITY"),
    "deployment_permission": ("NONE", "RESIDUAL_RISK"),
    "authoritative_status": ("NOT_DEFINED", "ASSUMPTION"),
}


def test_hermes_dimensions_keep_hermes_order_and_categories():
    assert list(TrustState.model_fields)[2:] == HERMES_ORDER
    assert list(TRUST_CATEGORIES) == HERMES_ORDER
    assert TRUST_CATEGORIES["authorization"] == "ASSUMPTION"
    assert TRUST_CATEGORIES["scope"] == "ASSUMPTION"


def test_unchanged_value_category_pairs_match_hermes():
    for dimension, (value, category) in HERMES_UNCHANGED.items():
        assert TrustState.model_fields[dimension].default == value
        assert TRUST_CATEGORIES[dimension] == category
```

**Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/unit/test_trust.py tests/contract/test_trust_parity.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'kedalion.evidence.trust'` (2 collection errors)

**Step 3: Write the implementation**

Create `src/kedalion/evidence/trust.py`:

```python
"""Trust state carried by every bundle (design 3.8; appendix Table 8f).

Field order is part of the contract. The last five fields are Hermes' five frozen trust
dimensions in Hermes' order (Hermes@5c44823 src/hermes/review/models.py:905-944);
the departures (authorization, scope, two added dimensions) are listed in
docs/contracts/CONTRACT_PARITY.md.
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

_UTC = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"
_SHA256 = r"^[0-9a-f]{64}$"
Name = Annotated[str, Field(min_length=1, max_length=128)]
GateVerdict = Literal["PROVEN", "NOT_PROVEN", "CONDITIONAL", "INVALID_EVIDENCE"]
EvidenceIntegrity = Literal["INTERNALLY_CONSISTENT", "INVALID_EVIDENCE", "UNVERIFIED"]

#: Hermes' (dimension -> category) table, Hermes order (models.py:919-925).
TRUST_CATEGORIES: dict[str, str] = {
    "authenticity": "AUTHENTICITY",
    "authorization": "ASSUMPTION",
    "deployment_permission": "RESIDUAL_RISK",
    "scope": "ASSUMPTION",
    "authoritative_status": "ASSUMPTION",
}


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class NotIssued(_Frozen):
    """No human has authorized a hardware session for this bundle."""

    kind: Literal["NOT_ISSUED"] = "NOT_ISSUED"


class HwSession(_Frozen):
    """A human-issued authorization for exactly one supervised hardware session."""

    kind: Literal["HW_SESSION"] = "HW_SESSION"
    issued_by: Name
    operator: Name
    supervising_human: Name
    issued_at: Annotated[str, Field(pattern=_UTC)]
    expires_at: Annotated[str, Field(pattern=_UTC)]
    task: Name
    ic_set: Annotated[tuple[Name, ...], Field(min_length=1)]
    checkpoint_digest: Annotated[str, Field(pattern=_SHA256)]

    @model_validator(mode="after")
    def _expires_after_issue(self) -> Self:
        # Fixed-width UTC strings compare in time order.
        if self.expires_at <= self.issued_at:
            raise ValueError("expires_at must be later than issued_at")
        return self


class TrustState(_Frozen):
    """Seven trust dimensions, in Table 8f order, each exactly once."""

    gate_verdict: GateVerdict
    evidence_integrity: EvidenceIntegrity
    authenticity: Literal["NOT_AUTHENTICATED"] = "NOT_AUTHENTICATED"
    authorization: Annotated[NotIssued | HwSession, Field(discriminator="kind")] = NotIssued()
    deployment_permission: Literal["NONE"] = "NONE"
    scope: Literal["SIMULATION_ONLY", "HW_LAB_SUPERVISED"]
    authoritative_status: Literal["NOT_DEFINED"] = "NOT_DEFINED"

    @model_validator(mode="after")
    def _no_claim_exceeds_evidence(self) -> Self:
        if (
            self.gate_verdict != "INVALID_EVIDENCE"
            and self.evidence_integrity != "INTERNALLY_CONSISTENT"
        ):
            raise ValueError(
                "only INVALID_EVIDENCE may stand on evidence that is not INTERNALLY_CONSISTENT"
            )
        if (self.scope == "HW_LAB_SUPERVISED") != isinstance(self.authorization, HwSession):
            raise ValueError(
                "scope HW_LAB_SUPERVISED requires an HW_SESSION authorization, "
                "and HW_SESSION requires scope HW_LAB_SUPERVISED"
            )
        return self
```

**Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/unit/test_trust.py tests/contract/test_trust_parity.py -v`
Expected: PASS — `14 passed`

**Step 5: Lint**

Run: `uv run ruff check src/kedalion/evidence/trust.py tests/unit/test_trust.py tests/contract/test_trust_parity.py`
Expected: PASS — `All checks passed!`

Run: `uv run ruff format --check src/kedalion/evidence/trust.py tests/unit/test_trust.py tests/contract/test_trust_parity.py`

Expected: `3 files already formatted`

**Step 6: Commit**

```bash
git add src/kedalion/evidence/trust.py tests/unit/test_trust.py tests/contract/test_trust_parity.py
git commit -m "feat(evidence): seven-dimension trust state with Hermes parity"
```

### Task 2.8: Stdlib-only bundle verifier

**Files:**
- Create: `tools/verify_bundle.py`
- Test: `tests/contract/conftest.py`
- Test: `tests/contract/test_verifier_parity.py`
- Test: `tests/boundary/test_verifier_stdlib_only.py`

**Step 1: Write the failing test for the verifier's canonical JSON and strict parsing**

The tool re-implements the contract instead of importing `kedalion`, so a writer bug cannot hide behind shared code; the parity test holds both implementations to identical answers on nine bundle states, and the boundary test proves the tool imports only the standard library.

This cycle starts with the stdlib-only boundary test and the JSON rules: canonical bytes equal G2's `canonical_json_bytes`, and duplicate keys, NaN and non-finite numbers are rejected.

Create `tests/contract/conftest.py`:

```python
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
```

Create `tests/boundary/test_verifier_stdlib_only.py`:

```python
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
```

Create `tests/contract/test_verifier_parity.py`:

```python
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
```

**Step 2: Run it to verify it fails**

```bash
uv run pytest tests/contract/test_verifier_parity.py tests/boundary/test_verifier_stdlib_only.py -v
```

Expected: FAIL, summary line `1 failed, 1 error`; `FAILED tests/boundary/test_verifier_stdlib_only.py::test_verifier_imports_only_the_standard_library`.

**Step 3: Implement the verifier's canonical JSON and strict parsing**

Create `tools/verify_bundle.py`:

```python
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
```

**Step 4: Run the tests to verify they pass**

```bash
uv run pytest tests/contract/test_verifier_parity.py tests/boundary/test_verifier_stdlib_only.py -v
```

Expected: PASS, summary line `2 passed`.

```bash
uv run ruff check tests/boundary/test_verifier_stdlib_only.py tests/contract/conftest.py tests/contract/test_verifier_parity.py tools/verify_bundle.py
uv run ruff format --check tests/boundary/test_verifier_stdlib_only.py tests/contract/conftest.py tests/contract/test_verifier_parity.py tools/verify_bundle.py
```

Expected: `All checks passed!` and `4 files already formatted`.

**Step 5: Commit**

```bash
git add tests/boundary/test_verifier_stdlib_only.py tests/contract/conftest.py tests/contract/test_verifier_parity.py tools/verify_bundle.py
git commit -m "feat(tools): stdlib verifier canonical JSON and strict parsing"
```

**Step 6: Write the failing test for the manifest walk, the hash chain and the command line**

Nine bundles (clean and eight mutations) get identical answers from the tool and `kedalion.evidence.bundle`; the CLI exit codes, the usage error and the Hephaestus two-key manifest are checked.

In `tests/contract/test_verifier_parity.py`, replace these lines:

```python
from pathlib import Path

import pytest

from kedalion.evidence.canonical import canonical_json_bytes
```

with:

```python
import json
import subprocess
import sys
from pathlib import Path

import pytest

from kedalion.evidence.bundle import (
    MANIFEST,
    SHA256SUMS,
    verify_bundle,
    write_manifest,
    write_sha256sums,
)
from kedalion.evidence.canonical import canonical_json_bytes
from kedalion.evidence.trace import write_chain
```

Append to the end of `tests/contract/test_verifier_parity.py`:

```python
def _sealed(root):
    (root / "videos").mkdir(parents=True)
    (root / "env.json").write_bytes(b'{"os":"test"}\n')
    (root / "videos" / "top.mp4").write_bytes(b"\x00\x01")
    write_chain(root / "steps.jsonl", [{"tick": 0}, {"tick": 1}])
    write_manifest(root)
    write_sha256sums(root)
    return root


def _nothing(bundle):
    pass


def _edit_payload(bundle):
    (bundle / "videos" / "top.mp4").write_bytes(b"\x00")


def _remove_payload(bundle):
    (bundle / "env.json").unlink()


def _add_file(bundle):
    (bundle / "notes.txt").write_bytes(b"x")


def _pretty_manifest(bundle):
    manifest = json.loads((bundle / MANIFEST).read_bytes())
    (bundle / MANIFEST).write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")


def _edit_sums(bundle):
    (bundle / SHA256SUMS).write_bytes(b"")


def _remove_sums(bundle):
    (bundle / SHA256SUMS).unlink()


def _break_chain(bundle):
    data = (bundle / "steps.jsonl").read_bytes().replace(b'"tick":1', b'"tick":9')
    (bundle / "steps.jsonl").write_bytes(data)
    write_manifest(bundle)
    write_sha256sums(bundle)


def _symlink(bundle):
    (bundle / "link.json").symlink_to(bundle / "env.json")


MUTATIONS = [
    _nothing,
    _edit_payload,
    _remove_payload,
    _add_file,
    _pretty_manifest,
    _edit_sums,
    _remove_sums,
    _break_chain,
    _symlink,
]


@pytest.mark.parametrize("mutate", MUTATIONS, ids=[m.__name__ for m in MUTATIONS])
def test_tool_and_package_agree(tmp_path, verifier, mutate):
    bundle = _sealed(tmp_path)
    mutate(bundle)
    assert verifier.verify(bundle) == verify_bundle(bundle)


def test_tool_and_package_agree_on_the_named_broken_chain(tmp_path, verifier):
    bundle = _sealed(tmp_path)
    _break_chain(bundle)
    expected = ["chain:steps.jsonl:current hash mismatch at sequence 1"]
    assert verifier.verify(bundle) == expected == verify_bundle(bundle)


@pytest.mark.parametrize(("mutate", "code"), [(_nothing, 0), (_edit_payload, 1)])
def test_cli_exit_codes_and_report(tmp_path, mutate, code):
    bundle = _sealed(tmp_path / "run-0001")
    mutate(bundle)
    result = subprocess.run(
        [sys.executable, "-I", str(TOOL), str(bundle)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == code, result.stderr
    report = json.loads(result.stdout)
    assert report["bundle"] == "run-0001"
    assert report["format"] == "kedalion"
    assert report["evidence_integrity"] == (
        "INTERNALLY_CONSISTENT" if code == 0 else "INVALID_EVIDENCE"
    )


def test_cli_usage_error_exits_2():
    result = subprocess.run(
        [sys.executable, "-I", str(TOOL), "--format", "zip"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "invalid choice: 'zip'" in result.stderr


def test_hephaestus_format_accepts_the_sh1_two_key_manifest(tmp_path, verifier):
    (tmp_path / "raw").mkdir()
    (tmp_path / "env.json").write_bytes(b'{"os":"test"}')
    (tmp_path / "raw" / "timings.bin").write_bytes(b"cold\x00warm")
    # SH-1: Hephaestus write_manifest output, canonical bytes with no trailing LF.
    (tmp_path / MANIFEST).write_bytes(
        b'{"files":{"env.json":"926f616aef61cbc05498abbb584d6ce2b440e95dc9094b51'
        b'30e568c6d26ad664","raw/timings.bin":"e5293ff8acec8f419d53aa7bcc6790606'
        b'614c6b0fde10faeef5272330c47a1ea"},"schema_version":1}'
    )
    assert verifier.verify(tmp_path, "hephaestus") == []
    assert verifier.verify(tmp_path) == [f"changed:{MANIFEST}"]
```

**Step 7: Run it to verify it fails**

```bash
uv run pytest tests/contract/test_verifier_parity.py tests/boundary/test_verifier_stdlib_only.py -v
```

Expected: FAIL, summary line `14 failed, 2 passed`; `FAILED tests/contract/test_verifier_parity.py::test_tool_and_package_agree[_nothing]`.

**Step 8: Implement the manifest walk, the hash chain and the command line**

In `tools/verify_bundle.py`, replace these lines:

```python
import hashlib
import json
import math
```

with:

```python
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path, PurePosixPath
```

Append to the end of `tools/verify_bundle.py`:

```python
def _scan(bundle_dir: Path, reserved: set[str]) -> dict[str, str]:
    if not bundle_dir.is_dir() or bundle_dir.is_symlink():
        raise ValueError(f"invalid bundle directory:{bundle_dir}")
    files: dict[str, str] = {}
    for path in sorted(bundle_dir.rglob("*"), key=lambda item: item.as_posix()):
        relative = path.relative_to(bundle_dir).as_posix()
        if path.is_symlink():
            raise ValueError(f"symlink:{relative}")
        if path.is_dir() or relative in reserved:
            continue
        if not path.is_file() or "\n" in relative or "\\" in relative:
            raise ValueError(f"unsupported:{relative}")
        try:
            files[relative] = _sha256(path.read_bytes())
        except OSError as error:
            raise ValueError(f"unreadable:{relative}") from error
    return files


def _valid_entry(path: Any, digest: Any, reserved: set[str]) -> bool:
    if not (isinstance(path, str) and isinstance(digest, str)):
        return False
    pure = PurePosixPath(path)
    return (
        pure.as_posix() == path
        and not pure.is_absolute()
        and ".." not in pure.parts
        and path not in reserved
        and path != "."
        and "\n" not in path
        and "\\" not in path
        and len(digest) == 64
        and set(digest) <= set("0123456789abcdef")
    )


def _manifest_files(data: bytes, fmt: str) -> dict[str, str]:
    manifest = strict_loads(data)
    if not isinstance(manifest, dict) or manifest.keys() != MANIFEST_KEYS[fmt]:
        raise ValueError("invalid manifest schema")
    version = manifest["schema_version"]
    if type(version) is not int or version != 1 or not isinstance(manifest["files"], dict):
        raise ValueError("invalid manifest schema")
    if fmt == "kedalion" and (
        manifest["domain"] != BUNDLE_DOMAIN
        or manifest["integrity_limitation"] != INTEGRITY_LIMITATION
        or canonical(manifest) + b"\n" != data
    ):
        raise ValueError("invalid manifest schema")
    files = manifest["files"]
    if not all(_valid_entry(p, d, RESERVED[fmt]) for p, d in files.items()):
        raise ValueError("invalid manifest entry")
    return files


def chain_error(data: bytes) -> str | None:
    """The first defect of a hash-chained JSONL payload, or None when it verifies."""
    if not data:
        return "trace contains no events"
    if not data.endswith(b"\n"):
        return "trace must end with a newline"
    previous = GENESIS_HASH
    for index, line in enumerate(data[:-1].split(b"\n")):
        try:
            record = strict_loads(line)
        except ValueError:
            return f"line {index} is not strict JSON"
        if not isinstance(record, dict) or canonical(record) != line:
            return f"line {index} is not a canonical JSON object"
        sequence = record.get("sequence")
        if type(sequence) is not int or sequence != index:
            return f"expected sequence {index}, observed {sequence}"
        if record.get("previous_hash") != previous:
            return f"previous hash mismatch at sequence {index}"
        claimed = record.pop("current_hash", None)
        if claimed != _sha256(canonical(record)):
            return f"current hash mismatch at sequence {index}"
        previous = claimed
    return None


def verify(bundle_dir: Path, fmt: str = "kedalion") -> list[str]:
    """Every integrity problem, in the vocabulary of kedalion.evidence.bundle."""
    manifest_path = bundle_dir / MANIFEST
    if not manifest_path.is_file() or manifest_path.is_symlink():
        return [f"missing:{MANIFEST}"]
    try:
        manifest_bytes = manifest_path.read_bytes()
        expected = _manifest_files(manifest_bytes, fmt)
    except (OSError, ValueError):
        return [f"changed:{MANIFEST}"]
    try:
        actual = _scan(bundle_dir, RESERVED[fmt])
    except ValueError as error:
        return [str(error)]
    problems = [f"missing:{p}" for p in sorted(expected.keys() - actual.keys())]
    problems += [
        f"changed:{p}" for p in sorted(expected.keys() & actual.keys()) if expected[p] != actual[p]
    ]
    problems += [f"unexpected:{p}" for p in sorted(actual.keys() - expected.keys())]
    if fmt == "hephaestus":
        return problems
    entries = {**expected, MANIFEST: _sha256(manifest_bytes)}
    mirror = "".join(f"{entries[p]}  {p}\n" for p in sorted(entries)).encode("utf-8")
    sums = bundle_dir / SHA256SUMS
    if sums.is_symlink() or not sums.is_file():
        problems.append(f"missing:{SHA256SUMS}")
    elif sums.read_bytes() != mirror:
        problems.append(f"changed:{SHA256SUMS}")
    for name in CHAINED_FILES:
        path = bundle_dir / name
        if path.is_file() and not path.is_symlink():
            error = chain_error(path.read_bytes())
            if error is not None:
                problems.append(f"chain:{name}:{error}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify an evidence bundle.")
    parser.add_argument("--format", choices=sorted(RESERVED), default="kedalion")
    parser.add_argument("bundle_dir", type=Path)
    args = parser.parse_args(argv)
    problems = verify(args.bundle_dir, args.format)
    report = {
        "bundle": args.bundle_dir.name,
        "evidence_integrity": "INVALID_EVIDENCE" if problems else "INTERNALLY_CONSISTENT",
        "format": args.format,
        "mismatches": problems,
    }
    sys.stdout.write(canonical(report).decode("utf-8") + "\n")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
```

**Step 9: Run the tests to verify they pass**

```bash
uv run pytest tests/contract/test_verifier_parity.py tests/boundary/test_verifier_stdlib_only.py -v
```

Expected: PASS, summary line `16 passed`.

```bash
uv run ruff check tests/contract/test_verifier_parity.py tools/verify_bundle.py
uv run ruff format --check tests/contract/test_verifier_parity.py tools/verify_bundle.py
```

Expected: `All checks passed!` and `2 files already formatted`.

**Step 10: Commit**

```bash
git add tests/contract/test_verifier_parity.py tools/verify_bundle.py
git commit -m "feat(tools): stdlib-only bundle verifier with package parity tests"
```


### Task 2.9: Hephaestus fixture bundle, verified at manifest level

**Files:**
- Create: `tests/fixtures/hephaestus/archived_v1_bundle/` (12 files copied byte for byte)
- Create: `tests/fixtures/hephaestus/PROVENANCE.md`
- Test: `tests/contract/test_hephaestus_fixture.py`

Hephaestus is read, never modified: `git archive` only reads objects. **Before the D-03 visibility flip (G1), ADR-0003 must record the owner's statement that this copy may be published**: Hephaestus has no license file at `73b3111` (computed: no LICENSE at the repository root and no `license` key in its pyproject.toml); until then the fixture exists only in the private repository.

**Step 1: Write the failing test**

SH-4 is source-pinned (Hephaestus@73b3111 `tests/test_methodology_archive.py:26-33`); SH-5 was computed on a copy of the fixture while drafting this plan.

Create `tests/contract/test_hephaestus_fixture.py`:

```python
"""Hephaestus archived_v1_bundle verifies unchanged at manifest level (design 3.9).

Copied from Hephaestus@73b3111 tests/data/archived_v1_bundle; provenance and digests
in tests/fixtures/hephaestus/PROVENANCE.md. Hephaestus' own gate verdict for this
bundle (INVALID_EVIDENCE / methodology.noise_floor) is not re-derived here: that needs
the Hephaestus gate, which Kedalion never imports.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import (
    canonical_json_bytes,
    sha256_hex,
    strict_json_loads,
)

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "tests" / "fixtures" / "hephaestus" / "archived_v1_bundle"
TOOL = REPO / "tools" / "verify_bundle.py"
# SH-4, source-pinned: Hephaestus@73b3111 tests/test_methodology_archive.py:26-33.
SH4_MANIFEST_SHA256 = "b04f7026eaa57656e2db5e586c73cb1b54efcb34bec7a726c8016fb37c5a6811"


def test_fixture_bytes_are_the_pinned_archive():
    manifest_bytes = (FIXTURE / "manifest.json").read_bytes()
    assert sha256_hex(manifest_bytes) == SH4_MANIFEST_SHA256
    assert len(sorted(FIXTURE.iterdir())) == 12


def test_hermes_semantics_reproduce_the_hephaestus_manifest_bytes():
    manifest_bytes = (FIXTURE / "manifest.json").read_bytes()
    assert canonical_json_bytes(strict_json_loads(manifest_bytes)) == manifest_bytes


def test_stdlib_verifier_accepts_the_fixture_shape(verifier):
    assert verifier.verify(FIXTURE, "hephaestus") == []
    result = subprocess.run(
        [sys.executable, "-I", str(TOOL), "--format", "hephaestus", str(FIXTURE)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout)["evidence_integrity"] == "INTERNALLY_CONSISTENT"


# SH-5, computed on a copy of the fixture: one missing, one changed, one added file.
def test_sh5_tampered_copy_names_every_change_in_group_order(tmp_path, verifier):
    copy = tmp_path / "archived_v1_bundle"
    shutil.copytree(FIXTURE, copy)
    (copy / "env.json").unlink()
    (copy / "verdict.json").write_bytes(b"{}")
    (copy / "extra.txt").write_bytes(b"x")
    assert verifier.verify(copy, "hephaestus") == [
        "missing:env.json",
        "changed:verdict.json",
        "unexpected:extra.txt",
    ]


def test_kedalion_verifiers_reject_the_hephaestus_shape(verifier):
    assert verify_bundle(FIXTURE) == ["changed:manifest.json"]
    assert verifier.verify(FIXTURE) == ["changed:manifest.json"]
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/contract/test_hephaestus_fixture.py -v`
Expected: FAIL — `FileNotFoundError` for `tests/fixtures/hephaestus/archived_v1_bundle/manifest.json` (`5 failed`)

**Step 3: Copy the fixture**

Uses the sibling checkout in the umbrella folder when present, otherwise a throwaway clone of the public repository. The copy is pinned by the git tree of `tests/data/archived_v1_bundle` at `73b3111` (`1c4f99d7255971033ac60bd0b725962795b31721`), not by the commit: the public `main` does not contain commit `73b3111` (its history starts at `e36f137`, "Initial public release", 2026-09-04), but it holds the identical tree from that first commit on (computed 2026-11-04 with `git rev-parse <commit>:tests/data/archived_v1_bundle` in both histories):

```bash
HEPH_TREE=1c4f99d7255971033ac60bd0b725962795b31721
if [ -d ../Hephaestus/.git ]; then
  HEPH_SRC=../Hephaestus
else
  HEPH_SRC="$(mktemp -d)"
  git clone --quiet https://github.com/bohueilin/Hephaestus "$HEPH_SRC"
fi
git -C "$HEPH_SRC" cat-file -e "$HEPH_TREE"
mkdir -p tests/fixtures/hephaestus/archived_v1_bundle
git -C "$HEPH_SRC" archive --format=tar "$HEPH_TREE" \
  | tar -x -f - -C tests/fixtures/hephaestus/archived_v1_bundle
if [ "$HEPH_SRC" != ../Hephaestus ]; then rm -rf "$HEPH_SRC"; fi
ls tests/fixtures/hephaestus/archived_v1_bundle | wc -l
```

Expected: PASS — `12`

Create `tests/fixtures/hephaestus/PROVENANCE.md`:

```markdown
# Provenance: Hephaestus `archived_v1_bundle`

- Source: https://github.com/bohueilin/Hephaestus at commit
  `73b31110c00bd5f8325dc0f000b2734507401920`, path `tests/data/archived_v1_bundle/`
  (last changed upstream in `0555684797c8f1071c75251e1cccc981e61e6a3c`, 2026-08-30).
- The same files are git tree `1c4f99d7255971033ac60bd0b725962795b31721`, which the public
  `main` holds from its first commit `e36f137fd39be1eedfed122f8ade2d2b6f814949` (2026-09-04)
  on; commit `73b3111` itself is not on the public `main`.
- Copied with `git archive` of that tree from a read-only checkout; Hephaestus was not
  modified.
  Upstream marks `tests/data/**` as `-text -diff`, so no line-ending conversion applies.
- Purpose: shape-compatibility fixture for `tools/verify_bundle.py --format hephaestus`
  (design 3.9). Kedalion does not re-derive the upstream verdict
  (`INVALID_EVIDENCE / methodology.noise_floor`, Hephaestus README.md lines 15 and 39);
  that needs the Hephaestus gate, which Kedalion never imports.
- License: Hephaestus carries no license file at this commit. This copy rests on the
  owner being the author of both repositories; ADR-0003 records the owner's statement
  before the repository becomes public (D-03).
- Never edit these files. `tests/contract/test_hephaestus_fixture.py` pins the
  manifest digest, and the verifier pins every other file through the manifest.
- Paths inside `dynamo_report.json` were tokenized upstream (`<PYTHON_ENV>`,
  `<TORCH_PACKAGE>`, `<HEPHAESTUS_PACKAGE>`, `<PROJECT_ROOT>`).

| File | Bytes | SHA-256 |
|---|---:|---|
| accuracy.json | 231 | 07138650e595b9669b397243aa25f5ff05b0deddb21ebe8d884f6871ad89ee19 |
| config.json | 473 | f0946b9c24f20eee32535e9dad507e9aa88fddb91da41aabce9d438b6dee6496 |
| dynamo_report.json | 141705 | 380d6500592c500c648d7b3e3648165b00505b55d82dce184842eba313ac2511 |
| env.json | 318 | f7dffe6e153a7eb7a5e85d30e96e5f9bff5de6c7e2ac29426ebf48ad62b27e87 |
| gate_criteria.yaml | 393 | e1566b35b5727cd2dcb8507800f45ee5bcb2c0ed7a96a511224d9b1bc962bd56 |
| input_plan.json | 238 | 383cf3c29474168af9b13f394cf26246e67459192e2e9f89d16f620f7809dd52 |
| manifest.json | 957 | b04f7026eaa57656e2db5e586c73cb1b54efcb34bec7a726c8016fb37c5a6811 |
| methodology.json | 789 | 6efe25d838e3f7f0373c453b62fa19b023e46aa4daeb70c750c2a3afe71b4ab2 |
| run_provenance.json | 378 | bd2f06b04359dedfaaf778233ef551a85fdd8788f90ab619142772a2ea689525 |
| timings.json | 49526 | ec8157c20ac412295016c8b2b24cc9f52e2d779110eaf7ac9ca89e18f5d3174d |
| verdict.json | 136 | 296beb85764ff279b588bfa89ffe10497c0f63e32945854330322f715e8d65b2 |
| workload.digest | 188 | 2b3aac1c5d7fff7fb96ef402c414a64d8533f322de9ddad22e7eabba01000bb1 |
```

**Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/contract/test_hephaestus_fixture.py -v`
Expected: PASS — `5 passed`

**Step 5: Check the command a reviewer will run**

Run: `uv run python -I tools/verify_bundle.py --format hephaestus tests/fixtures/hephaestus/archived_v1_bundle`
Expected: PASS — `{"bundle":"archived_v1_bundle","evidence_integrity":"INTERNALLY_CONSISTENT","format":"hephaestus","mismatches":[]}`

**Step 6: Commit**

```bash
git add tests/fixtures/hephaestus/archived_v1_bundle tests/fixtures/hephaestus/PROVENANCE.md tests/contract/test_hephaestus_fixture.py
git commit -m "test(contract): Hephaestus archived_v1_bundle verifies at manifest level"
```

### Task 2.10: `kedalion verify` CLI

**Files:**
- Create: `src/kedalion/evidence/verify_cli.py`
- Modify: `src/kedalion/cli.py`
- Test: `tests/unit/test_verify_cli.py`

**Step 1: Write the failing test**

Create `tests/unit/test_verify_cli.py`:

```python
import json

import pytest

from kedalion.cli import main
from kedalion.evidence.bundle import write_manifest, write_sha256sums


def _sealed(root):
    root.mkdir()
    (root / "env.json").write_bytes(b'{"os":"test"}\n')
    write_manifest(root)
    write_sha256sums(root)
    return root


def test_consistent_bundle_exits_0(tmp_path, capsys):
    bundle = _sealed(tmp_path / "run-0001")
    assert main(["verify", str(bundle)]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "bundle": "run-0001",
        "evidence_integrity": "INTERNALLY_CONSISTENT",
        "mismatches": [],
    }


def test_tampered_bundle_exits_1_and_names_the_file(tmp_path, capsys):
    bundle = _sealed(tmp_path / "run-0002")
    (bundle / "env.json").write_bytes(b"{}\n")
    assert main(["verify", str(bundle)]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["evidence_integrity"] == "INVALID_EVIDENCE"
    assert report["mismatches"] == ["changed:env.json"]


def test_missing_argument_is_a_usage_error(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["verify"])
    assert exit_info.value.code == 2
    assert "bundle_dir" in capsys.readouterr().err
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/unit/test_verify_cli.py -v`
Expected: FAIL — `invalid choice: 'verify'` (argparse exits with `SystemExit: 2`; `3 failed`)

**Step 3: Write the implementation**

Create `src/kedalion/evidence/verify_cli.py`:

```python
"""`kedalion verify BUNDLE_DIR`: integrity report for one sealed bundle.

Exit codes match tools/verify_bundle.py: 0 INTERNALLY_CONSISTENT, 1 INVALID_EVIDENCE,
2 usage error (argparse).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from kedalion.evidence.bundle import verify_bundle
from kedalion.evidence.canonical import canonical_json_line


def register(subparsers: Any) -> None:
    parser = subparsers.add_parser(
        "verify", help="check a sealed bundle's digests, SHA256SUMS and hash chains"
    )
    parser.add_argument("bundle_dir", type=Path)
    parser.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    problems = verify_bundle(args.bundle_dir)
    report = {
        "bundle": args.bundle_dir.name,
        "evidence_integrity": "INVALID_EVIDENCE" if problems else "INTERNALLY_CONSISTENT",
        "mismatches": problems,
    }
    sys.stdout.write(canonical_json_line(report).decode("utf-8"))
    return 1 if problems else 0
```

In `src/kedalion/cli.py`, replace:

```python
REGISTRARS: tuple[str, ...] = ()
```

with:

```python
REGISTRARS: tuple[str, ...] = ("kedalion.evidence.verify_cli:register",)
```

Run: `uv run ruff check src/kedalion/cli.py src/kedalion/evidence/verify_cli.py`
Expected: `All checks passed!`

Run: `uv run ruff format --check src/kedalion/cli.py src/kedalion/evidence/verify_cli.py`

Expected: `2 files already formatted`

**Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/unit/test_verify_cli.py -v`
Expected: PASS — `3 passed`

**Step 5: Check the installed entry point**

Run: `uv run kedalion verify tests/fixtures/hephaestus/archived_v1_bundle`
Expected: FAIL — exit 1 with `{"bundle":"archived_v1_bundle","evidence_integrity":"INVALID_EVIDENCE","mismatches":["changed:manifest.json"]}` (a Hephaestus manifest is not a Kedalion manifest; this is the intended answer)

**Step 6: Commit**

```bash
git add src/kedalion/evidence/verify_cli.py src/kedalion/cli.py tests/unit/test_verify_cli.py
git commit -m "feat(cli): kedalion verify reports bundle integrity"
```

### Task 2.11: CONTRACT_PARITY.md and trust-boundary.md, bound by tests

**Files:**
- Create: `docs/contracts/CONTRACT_PARITY.md`
- Create: `docs/trust-boundary.md`
- Test: `tests/contract/test_parity_doc.py`

**Step 1: Write the failing test**

The test reads every golden-vector id used in the five vector-bearing test files and requires each to be documented, and it imports (never retypes) the two constants the documents quote.

Create `tests/contract/test_parity_doc.py`:

```python
"""CONTRACT_PARITY.md and trust-boundary.md stay bound to the code and the vectors."""

import re
from pathlib import Path

from kedalion.evidence.bundle import BUNDLE_DOMAIN, INTEGRITY_LIMITATION
from kedalion.evidence.scope import EVIDENCE_BOUNDARY

REPO = Path(__file__).resolve().parents[2]
PARITY = (REPO / "docs" / "contracts" / "CONTRACT_PARITY.md").read_text(encoding="utf-8")
BOUNDARY = (REPO / "docs" / "trust-boundary.md").read_text(encoding="utf-8")
VECTOR_ID = re.compile(r"\b(?:CJ|TR|SH|KB)-\d+\b")
VECTOR_FILES = [
    "tests/contract/test_canonical_vectors.py",
    "tests/contract/test_hephaestus_fixture.py",
    "tests/contract/test_verifier_parity.py",
    "tests/unit/test_bundle_write.py",
    "tests/unit/test_trace.py",
]


def test_every_vector_used_in_the_vector_files_is_documented():
    used = set()
    for name in VECTOR_FILES:
        used |= set(VECTOR_ID.findall((REPO / name).read_text(encoding="utf-8")))
    assert len(used) >= 16, sorted(used)
    assert sorted(used - set(VECTOR_ID.findall(PARITY))) == []


def test_parity_file_names_both_source_commits_and_the_domain():
    assert "5c448232014f289d5f4cd3162c0581c0a2262616" in PARITY
    assert "73b31110c00bd5f8325dc0f000b2734507401920" in PARITY
    assert BUNDLE_DOMAIN in PARITY


def test_docs_quote_the_constants_verbatim():
    assert INTEGRITY_LIMITATION in PARITY
    assert INTEGRITY_LIMITATION in BOUNDARY
    assert EVIDENCE_BOUNDARY in BOUNDARY
```

**Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/contract/test_parity_doc.py -v`
Expected: FAIL — `FileNotFoundError` for `docs/contracts/CONTRACT_PARITY.md` (collection error)

**Step 3: Write the documents**

Create `docs/contracts/CONTRACT_PARITY.md`:

```markdown
# Contract parity

Kedalion copies evidence rules from two sibling repositories by specification and
golden vectors, never by import (design 4.8). Each rule below names its source file
and commit, the Kedalion module that implements it, the tests that lock it, and every
departure. A departure is a deliberate Kedalion choice, not a parity failure.

| Source | Repository | Commit | License |
|---|---|---|---|
| Hermes | https://github.com/bohueilin/Hermes | `5c448232014f289d5f4cd3162c0581c0a2262616` | Apache-2.0 (attribution in NOTICE) |
| Hephaestus | https://github.com/bohueilin/Hephaestus | `73b31110c00bd5f8325dc0f000b2734507401920` | no license file at this commit; copy rests on the owner authoring both (ADR-0003) |

Upstream file digests at those commits (re-check with `git show <commit>:<path> | shasum -a 256`):
Hermes `src/hermes/evidence/canonical.py` `aa592c4f09e1fd80ad629cf5f8e44648a2bc5488a403178e3347ef3c46e492de`;
Hermes `src/hermes/evidence/artifacts.py` `c52c75f918f034ae9608b0b507da64f7f6ef6f9f5b12598fd76a73693e02c97f`;
Hephaestus `src/hephaestus/bundle.py` `b3bc9ac0f51f6b214e057e721a03b762f1f51fdc5f49c26cc6d7664636cae583`;
Hephaestus `src/hephaestus/scope.py` `67faa6e20debd3e79af44d3210974ce8e01f31a816cc077b7023321ea7506fc6`.

## Golden vectors

| ID | Source | Locked in | What it pins |
|---|---|---|---|
| CJ-1 | Hermes `tests/unit/test_canonical_trace.py:538-542` (source-pinned) | `tests/contract/test_canonical_vectors.py` | `-0.0` becomes `0.0`; bytes and SHA-256 |
| CJ-2 | Hephaestus `tests/test_bundle.py:14-16` (source-pinned Hephaestus-variant bytes) | same | raw UTF-8 under Kedalion, `é` escape under Hephaestus |
| CJ-3, CJ-4, CJ-7, CJ-9, CJ-10 | computed; CJ-4 source-pinned in Hephaestus `tests/test_bundle.py:58-62` | same | ASCII inputs encode identically under both variants |
| CJ-5, CJ-8 | computed | same | non-ASCII text and nested `-0.0` differ between variants |
| CJ-6 | computed (Hermes `canonical.py:19-20`) | same | non-string keys rejected |
| CJ-11 | Hermes `tests/unit/test_canonical_trace.py:545-548` (source-pinned) | same | NaN and infinities rejected |
| TR-1 | computed with the Hermes chain rule | `tests/unit/test_trace.py` | two-record chain hashes |
| SH-1 | Hephaestus `tests/test_bundle.py:46-63` (source-pinned) | `tests/unit/test_bundle_write.py` | manifest file map of a two-file bundle |
| KB-1 | computed (Kedalion's own format) | same | Kedalion `manifest.json` digest and `SHA256SUMS` bytes for the SH-1 payload |
| SH-4 | Hephaestus `tests/test_methodology_archive.py:26-33` (source-pinned) | `tests/contract/test_hephaestus_fixture.py` | archived fixture manifest SHA-256 |
| SH-5 | computed on a copy of the fixture | same | mismatch group order on the fixture |

## C1. Canonical JSON (Hermes `src/hermes/evidence/canonical.py:1-44`; decision D-12)

Kedalion module: `src/kedalion/evidence/canonical.py`. Parity: `sort_keys`, separators
`(",", ":")`, `allow_nan=False`, `ensure_ascii=False`, UTF-8, `-0.0` written as `0.0`,
non-string keys and unsupported types rejected with Hermes' messages. Kedalion adds
`canonical_digest(obj)`, the composition Hermes writes inline.

Differences from Hephaestus `src/hephaestus/bundle.py:25-34`, recorded with vectors:
(a) `ensure_ascii` False vs True, visible only for non-ASCII text (CJ-2, CJ-5);
(b) `-0.0` normalized only by Kedalion and Hermes (CJ-1, CJ-8);
(c) non-string keys rejected only by Kedalion and Hermes (CJ-6);
(d) non-finite numbers fail with different messages (CJ-11);
(e) framing: Kedalion and Hermes JSON files end with one LF, Hephaestus files have none.
For ASCII-only, `-0.0`-free, string-keyed input the variants are byte-identical
(CJ-3, CJ-4, CJ-7, CJ-9, CJ-10, and the whole archived fixture).

Kedalion-only tightening: `strict_json_loads` also rejects duplicate object keys.

## C2. Hash-chained JSONL (Hermes `src/hermes/evidence/trace.py:43-93, 370-397`)

Kedalion module: `src/kedalion/evidence/trace.py`. Parity: genesis `"0" * 64`;
record 0 links to genesis; record i links to record i-1; `current_hash` is the SHA-256
of the canonical record without `current_hash`; one canonical object per line, each
LF-terminated; error texts "expected sequence", "previous hash mismatch at sequence",
"current hash mismatch at sequence", "trace contains no events". Departures: payload
fields are free-form (Hermes' run-context, schema-version and simulation-time checks are
not applied); lines must be canonical; the chained files a bundle verifier checks are
`events.jsonl` and `steps.jsonl` at the bundle root.

## C3. Bundle manifest and mismatch vocabulary (Hephaestus `src/hephaestus/bundle.py:52-153`)

Kedalion module: `src/kedalion/evidence/bundle.py`. Parity: recursive walk over every
regular file, POSIX relative paths, symlinks refused, a nested `sub/manifest.json`
hashed; vocabulary `missing:<p>`, `changed:<p>`, `unexpected:<p>`, `symlink:<p>`,
`unsupported:<p>`, `unreadable:<p>`, `invalid bundle directory:<dir>`; group order
missing, changed, unexpected, each sorted; a malformed manifest yields only
`changed:manifest.json`, an absent one only `missing:manifest.json`.

Departures:
1. The manifest has four keys: `domain` = `kedalion.bundle.v1`, `files`,
   `integrity_limitation` (C8) and `schema_version` = 1. Hephaestus has two.
2. `manifest.json` is canonical JSON plus LF, and the verifier rejects any other byte form.
3. `SHA256SUMS` is reserved at the bundle root, like `manifest.json`. It lists every file
   except itself, including `manifest.json`, in GNU format (`<hex>  <path>`, sorted by
   path). It mirrors the manifest: an edited payload reports `changed:<p>` once, while an
   edited or stale `SHA256SUMS` reports `changed:SHA256SUMS`. Its SHA-256 is the bundle
   digest recorded by exit records.
4. Path names containing LF or a backslash are `unsupported:` (GNU escaping is never needed).
5. Chain defects append `chain:<file>:<reason>` after the digest entries.
6. Hermes' `bundle.sha256` domain-separated root is not adopted; the SHA256SUMS digest
   takes its place.

## C4. Sealing (Hephaestus `finalize_bundle`, `src/hephaestus/bundle.py:90-109`)

Kedalion function: `seal_bundle(bundle_dir, gate)`. Parity: seal raw evidence, run the
gate, store `verdict.json`, re-manifest, verify, re-run the gate, require byte equality
of the stored verdict with the fresh one. Departures: a directory that already holds
`manifest.json`, `SHA256SUMS` or `verdict.json` is refused; `SHA256SUMS` is rewritten
with every manifest; digests are re-verified after each gate run, so a gate that writes
into the bundle fails sealing; failures raise `SealError` (a `RuntimeError`). Chain
defects do not stop sealing: the gate sees them through `verify_bundle` and records
an `INVALID_EVIDENCE` verdict, so the defect stays in the evidence.

## C5. Trust state (Hermes `src/hermes/review/models.py:905-944`; appendix Table 8f)

Kedalion module: `src/kedalion/evidence/trust.py`, test `tests/contract/test_trust_parity.py`.

| Dimension | Hermes value / category | Kedalion | Parity |
|---|---|---|---|
| gate_verdict | absent | PROVEN, NOT_PROVEN, CONDITIONAL, INVALID_EVIDENCE | added (Table 8f) |
| evidence_integrity | absent (Hermes `VerificationInfo.integrity` is separate) | INTERNALLY_CONSISTENT, INVALID_EVIDENCE, UNVERIFIED | added (Table 8f) |
| authenticity | NOT_AUTHENTICATED / AUTHENTICITY | NOT_AUTHENTICATED / AUTHENTICITY | locked |
| authorization | NOT_EVALUATED / ASSUMPTION | NOT_ISSUED or HW_SESSION{issued_by, operator, supervising_human, issued_at, expires_at, task, ic_set, checkpoint_digest} / ASSUMPTION | departure |
| deployment_permission | NONE / RESIDUAL_RISK | NONE / RESIDUAL_RISK | locked |
| scope | SIMULATION_ONLY / ASSUMPTION | SIMULATION_ONLY or HW_LAB_SUPERVISED / ASSUMPTION | departure |
| authoritative_status | NOT_DEFINED / ASSUMPTION | NOT_DEFINED / ASSUMPTION | locked |

The last five fields keep Hermes' order. Kedalion stores one object with seven fields,
not five records, and does not carry Hermes' explanation strings (they name Hermes
phases). Kedalion-only rules: any verdict other than INVALID_EVIDENCE needs
`evidence_integrity = INTERNALLY_CONSISTENT`; `scope = HW_LAB_SUPERVISED` holds if and
only if `authorization` is an `HW_SESSION`; a session expires after it is issued.

## C6. Scope sentence (Hephaestus `src/hephaestus/scope.py:1-26`)

Kedalion module: `src/kedalion/evidence/scope.py`. Parity: payload shape
`{"schema_version": 1, "boundary": <sentence>}` (`scope_json` renamed `scope_payload`).
Departure: the sentence is Kedalion's own; the Hephaestus sentence describes CPU timing.

## C7. Verdict vocabulary

Gate 1 uses Hermes `Verdict` (`src/hermes/domain/enums.py:6-12`): PASS, CONDITIONAL,
HOLD, INVALID_EVIDENCE. Gate 2 and `TrustState.gate_verdict` use Hephaestus' PROVEN,
NOT_PROVEN, CONDITIONAL, INVALID_EVIDENCE (Hephaestus `DESIGN.md:104-107`).

## C8. Integrity limitation (Hermes `src/hermes/evidence/artifacts.py:65-68`, verbatim)

> Local SHA-256 chaining is tamper-evident, not independently authenticated; a party able to rewrite the complete bundle can recompute every local digest.

## Not covered by this file yet

- Verifier recomputation of k/n with Wilson intervals, latency percentiles and
  intervention rates from `rollouts.jsonl` and `steps.jsonl` (design 3.9): added by the
  tasks that define those files.
- The scheduled parity workflow of design 4.6.
```

Create `docs/trust-boundary.md`:

```markdown
# Trust boundary

What a Kedalion evidence bundle can show, and what it cannot.

## Integrity, not authenticity

A sealed bundle carries a manifest, a `SHA256SUMS` file and hash-chained JSONL logs.
`kedalion verify` and the independent stdlib `tools/verify_bundle.py` recompute every
digest from stored bytes. A clean report means the bundle is internally consistent.
The limitation, in the words copied from Hermes:

> Local SHA-256 chaining is tamper-evident, not independently authenticated; a party able to rewrite the complete bundle can recompute every local digest.

These digests are unsigned tool-layer provenance. They catch accidental corruption,
partial edits and mixed-up files. They are not cryptographic identity, attestation, or
protection against a local party able to rewrite the evidence and recompute every
manifest. Authenticity therefore stays `NOT_AUTHENTICATED` until signing exists.

Two verifier implementations that agree are a check against writer bugs, not against
an adversary.

## Authority

- A gate verdict never issues authorization, and authorization never upgrades a verdict.
- `authorization` is `NOT_ISSUED` unless a named human issued an `HW_SESSION` for one
  supervised session; hardware-scope evidence (`HW_LAB_SUPERVISED`) requires one.
- `deployment_permission` is the literal `NONE` in every record the lab can emit; a
  supervised lab trial is not a deployment.
- `authoritative_status` is `NOT_DEFINED`: the lab defines no authoritative status.

## Scope sentence

Every output surface carries this boundary sentence verbatim:

> Single-lab evidence from one supervised SO-ARM101 bench or its simulation, labeled by scope; it is not independently authenticated and grants no deployment permission.
```

**Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/contract/test_parity_doc.py -v`
Expected: PASS — `3 passed`

**Step 5: Run the whole evidence core and lint**

Run: `uv run pytest tests/unit/test_canonical.py tests/unit/test_trace.py tests/unit/test_bundle_write.py tests/unit/test_bundle_verify.py tests/unit/test_seal.py tests/unit/test_scope.py tests/unit/test_trust.py tests/unit/test_verify_cli.py tests/contract tests/boundary/test_verifier_stdlib_only.py -v`
Expected: PASS — `122 passed`

Run: `uv run ruff check src/kedalion/evidence tools tests/unit tests/contract tests/boundary`
Expected: PASS — `All checks passed!`

Run: `uv run ruff format --check src/kedalion/evidence tools tests/unit tests/contract tests/boundary`

Expected: `33 files already formatted`

**Step 6: Commit**

```bash
git add docs/contracts/CONTRACT_PARITY.md docs/trust-boundary.md tests/contract/test_parity_doc.py
git commit -m "docs(contracts): contract parity and trust boundary, bound by tests"
```
