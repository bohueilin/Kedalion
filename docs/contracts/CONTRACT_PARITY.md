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
