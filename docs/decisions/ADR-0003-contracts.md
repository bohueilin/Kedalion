# ADR-0003: Shared contracts are copied by specification, never imported

Status: accepted
Date: 2026-11-04
Decision: design proposal v0.2 section 4.8 and D-12, approved by the owner with all
recommended defaults.

## Decision

Kedalion never imports `hermes.*`, `hephaestus.*` or anything from Origin. Each rule it
shares with them is re-implemented here, recorded in `docs/contracts/CONTRACT_PARITY.md` with
source repository, file and commit, and locked by golden vectors in `tests/contract/`.

Pinned sources: Hermes@5c44823 (commit 5c448232014f289d5f4cd3162c0581c0a2262616,
Apache-2.0) and Hephaestus@73b3111 (commit 73b31110c00bd5f8325dc0f000b2734507401920, no
license file).

## D-12: canonical JSON

Kedalion uses the Hermes variant: `sort_keys`, separators `(",", ":")`, `allow_nan=False`,
`ensure_ascii=False`, UTF-8, `-0.0` normalized to `0.0`, non-string keys rejected. Hephaestus
uses `ensure_ascii=True` and keeps `-0.0`; the two agree byte for byte on ASCII-only,
`-0.0`-free, string-keyed input. Golden vectors from both are vendored with their source
commit. The bundle domain string is `kedalion.bundle.v1`.

## Licensing of copied material

- Hermes is Apache-2.0; copied rules and vectors are attributed in NOTICE.
- Hephaestus has no license file. Its archived fixture bundle enters `tests/fixtures/` only
  after the owner, who owns both repositories, confirms in writing that the fixture may be
  redistributed here under Apache-2.0. The commit that adds the fixture quotes that
  confirmation, with its date, in this ADR.

## Consequences

- Departures from the sources (trust-state scope `HW_LAB_SUPERVISED`, authorization
  `NOT_ISSUED` or `HW_SESSION`, the extra `gate_verdict` and `evidence_integrity`
  dimensions) are listed as non-parity items in `CONTRACT_PARITY.md`.
- The scheduled parity workflow of design section 4.3 (amendment 2) is not part of the
  foundation plan; until it exists, parity is re-checked by hand at every source pin change.

## Owner permission for this fixture copy

Date: 2026-11-05

The owner authorized this copy under the Apache-2.0 redistribution terms recorded above:

> OWNER DECISION, G2 Task 2.9 (Hephaestus fixture): **AUTHORIZED.** The owner owns Hephaestus and permits copying `tests/data/archived_v1_bundle` into Kedalion as a test fixture with its provenance file, as ADR-0003 records. Read Hephaestus only through `git archive`; never modify it.
