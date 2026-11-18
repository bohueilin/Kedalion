# Review collection progress when recording spans several sessions

A recording interruption may restart the saved episode IDs at zero in a fresh
session. Before arranging more demonstrations, an analyst can compare each
session's actual placements and latest admissions. This report also works if
every saved episode in a session has been quarantined.

Retain the original per-session cell plan, contemporaneous placement worksheet,
metadata, photometric lock, ledger and saved sidecars. Use the independent plan
and session-source pins. Create one JSON manifest with one entry per distinct
session. Paths below are relative to the manifest's own directory. Replace
every placeholder with the actual retained identifier or digest.

```json
{
  "schema_id": "kedalion.session-cell-progress-inputs.v1",
  "sessions": [
    {
      "session_id": "<saved session ID>",
      "directory": "first-session",
      "cell_plan": "plans/first-session.json",
      "sha256": {
        "plan": "<prospectively retained cell-plan digest>",
        "session_metadata.json": "<completed placement worksheet digest>",
        "photometric_lock.json": "<photometric lock digest>",
        "gate1_ledger.jsonl": "<closed original ledger digest>"
      }
    }
  ]
}
```

Record and independently retain the digest of the manifest. On the original Mac,
from the repository root, use:

```sh
uv run --offline --locked --no-sync python -m kedalion.bringup.session_cell_progress \
    --inputs "$SESSION_INPUTS" --sha256 "$SESSION_INPUTS_SHA"
```

Each output row retains its session identity, input pins, saved and admitted
episode IDs and shortfall by cell against the current Task 1 rule. Later ledger
amendments govern admission. Sidecar hashes are rechecked even for excluded
episodes. Unfinished or discarded attempts and the physical truth of owner
placement labels require other sources. A successfully computed row can have
zero admissions and a positive shortfall.

`saved` and `ledger_saved` both count distinct IDs with ledger entries.
`finalized_sidecars` also counts finalized episode files outside the ledger.
The writer saves a dataset episode and finalizes its sidecar before appending
its Gate 1 verdict. An interruption during that interval can leave a finalized
file with no admission. The report lists each such file under
`unledgered_finalized` by original ID and SHA-256, with verdict `UNKNOWN`
and cell `null`. Its placement, if present in the worksheet, cannot supply the
missing verdict. Only ledger-backed episodes contribute to the per-cell counts
and shortfalls. Temporary attempt journals remain outside both counts.

Inspect `ledger_coverage` for `UNLEDGERED_FINALIZED_SIDECARS` or
`ALL_FINALIZED_IN_LEDGER`. These states describe the closed sidecar directory
at review time. A ledger digest binds its listed sidecars. For an unledgered
file the reported digest is computed during the review. Retain the review
output and its digest separately to compare later inventories. Keep the
session closed during the scan.

Each session keeps its own prospective plan and local numbering. Two identically
spelled cells across sessions may describe different placements. The report
leaves equivalence unverified. It supplies no pooled dataset, training episode
list, timing decision or change to the single-session Stage A eligibility check.
[Single-session Stage A eligibility](stage-a-cell-coverage.md) · [Discarded attempts and reviewer selection](collection-selection.md)
