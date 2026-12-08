# Slot execution custody

The evaluation launcher reserves a scheduled slot once. Its attempt file records a unique custody
ID, the session-local rollout episode index, and any expected artifact paths already occupied.
The scheduled slot number and episode index can differ. The worker binds its post-shutdown
receipt to the slot, session, custody ID and SHA-256 of the armed packet. The launcher records
the verified receipt digest when resolving a returned or interrupted attempt. A returned
launcher record also carries the receipt digest. If rollout or provenance validation fails
after the driver returns, the launcher atomically records `EVIDENCE_INVALID`, the worker exit
code, validation stage, and error type. It prints the attempt path and a standalone export
command. The frozen block pauses at this consumed slot. The attempt supplies neither a retry
nor a gradeable rollout. Export retains every available receipt-bound artifact even if semantic
replay of those bytes later fails.

## Captured roles

| Role | Source in the named session | Evidence required |
| --- | --- | --- |
| rollout | sidecar/rollout_NNNNNN.jsonl | Current wrapper closed the stream; device, inode, size and modification time match the descriptor snapshot taken after the final flush attempt. |
| chunks | sidecar/chunks_NNNNNN.jsonl | This worker successfully published the chunk file and its digest matches the captured bytes. |
| park | sidecar/park_NNNNNN.jsonl | Current wrapper successfully closed the normal cleanup file. |
| shutdown | sidecar/shutdown_NNNNNN.jsonl | Current wrapper successfully closed the fallback cleanup file. |
| transitions | transitions/rollout_NNNNNN.jsonl | The transition chain verifies and its length and final digest match the worker's supervisor. |

For each role, `observed` carries a byte count and SHA-256. `preexisting` records an occupied
path before reservation. `unavailable` records the absence of admissible bytes. A missing
worker receipt yields `receipt_unavailable`. Historical archives without the custody group
report `legacy`. Fenced paths, exact role names and the allocated episode index constrain which
files the exporter can open. It rejects redirected paths and copies the bytes it hashed.

A terminal row can fail at the buffered writer. The receipt binds the final bytes on the
same open file, whether the close flushed the row on retry or the write failed again.
Replay checks the preceding complete ticks and leaves the terminal outcome unknown.
A structurally valid bundle can retain this partial slot; verifying the attempt returns 2.

## Portable verification

New evaluation bundles retain `execution/index.json` and a directory per block and slot.
The bundle manifest covers these files. Each directory retains the available launcher,
attempt, armed packet and worker receipt, plus every source file the worker marked observed.
The offline reader verifies the manifest and chain, both grading schedules, their slot coverage,
metadata pins, receipt identity, file membership and source digests. It replays a matched chunk
and rollout pair, independently checks transition bytes, and counts observed cleanup rows with
phase, episode and tick checks. It rederives launcher timing observations from retained
rollout and transition bytes and compares each bundle timing row with its block and slot's
launcher record. New timing rows explicitly carry the receipt digest or null. The writer runs
this same portable check on the sealed staging directory before publishing it.

Run from an environment with Kedalion installed or with `PYTHONPATH=src` in the source checkout.

```sh
python -m kedalion.bringup.execution_bundle verify-bundle /path/to/sealed-bundle
python -m kedalion.bringup.execution_bundle export-attempt /path/to/block 7 /path/to/sessions /path/to/new-export
python -m kedalion.bringup.execution_bundle verify-attempt /path/to/new-export <index-sha256>
```

The verification commands use three exit codes.

| Exit | Meaning |
| --- | --- |
| 0 | `verified` execution evidence. A returned attempt has receipt-bound rollout, chunk and transition bytes, launcher timing matching those bytes, replay through the recorded end, and at least one observed cleanup row across normal or fallback cleanup. Every recorded torque-off state and HOLD resend has the required source coverage. A bundle requires this status on every scheduled slot. |
| 1 | Inconsistent or unreadable archive. The verifier reports the failed check. Bundle errors identify the affected block and slot when applicable. |
| 2 | Internally readable but partial or historical evidence. Per-slot fields identify custody, attempt outcome, retained roles, cleanup counts and available replay. A historical bundle predating execution custody reports `legacy`. |

A retained zero-row cleanup file has known bytes and reports `observed_rows: 0`. It cannot
satisfy the observed-cleanup requirement. A verified execution report describes the recorded
software evidence and is independent of the grading verdict. When a terminal callback reports
a state outside verified coverage, the portable replay uses `reported_terminal_state` alongside
its evidence label. A missing terminal observation has no reported state.

The standalone attempt export works before grading, including when the launcher was interrupted
and wrote no rollout record. Retain the emitted index digest independently. The verifier exits
with status 1 for a missing declared member, a digest or identity mismatch, malformed cleanup
records or unreplayable matched streams. The exporter retains the observed bytes of interrupted
attempts even when a durable observation has no completed policy selection. A null
`reconstructed_ticks` means a bound pair was unavailable. A numeric value counts reconstructed
recorded ticks. A flushed failed read followed by a failed release can yield an
`interrupted` chunk replay. Its count covers only the strictly reconstructed prefix. The
report separately identifies the interrupted tick, selected terminal state, callback error,
and absence of a goal write on that tick. The reader compares the selected proposal, queue
revision and delivery evidence with the retained archive. It checks the recorded request against
the outstanding request history. A final request without a later response has no independent
confirmation in a v1 chunk archive. Verifying the terminal state requires a bound transition
chain covering the terminal timestamp. Workers with custody capture a
post-shutdown sidecar-clock horizon immediately before matching the stored chain against the
executing state machine. The launcher and portable verifier use that same receipt-bound horizon,
so a final e-stop transition can precede its release callback. With an older observed receipt,
the launcher still requires the transition file to match the receipt digest. A matching callback
state after the final transition, without a worker horizon, yields
`insufficient_transition_coverage`. The reconstructed prefix remains available. A receipt
marking transitions preexisting or unavailable excludes that file even when it exists at the
expected path. Without a chain the report labels the source `no_transition_source`. The strict
chunk reader still refuses that interruption.

After a persisted failed read, a fresh release callback that returns can produce a companion
with `release_confirmed: true` and a null error. This records the callback result. A release
exception records `release_confirmed: false`. Older error companions omit the boolean.
The portable `failed_read_release` summary reports these callback counts even without chunks.
A lone failed read leaves the release disposition unobserved. A missing callback, an earlier
release, or an unavailable companion cannot establish a fresh confirmation.

Python callers can use `verify_execution_bundle(bundle: Path)`,
`export_attempt(evidence: Path, slot: int, sessions: Path, out: Path)` and
`verify_attempt(folder: Path, index_sha256: str)` from `kedalion.bringup.execution_bundle`.
The two readers return dictionaries. The exporter returns the new directory's index digest.

These outputs report software execution evidence. Cleanup counts describe observed records.
A zero-row cleanup after a cut or bus loss provides no evidence of completed PARK motion or
torque release. Digests establish internal byte consistency. Worker identity, device identity
and physical behavior require separate evidence. Grading, release decisions and the one-attempt
launch rule use their existing contracts.
